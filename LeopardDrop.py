import os
import socket
import struct
import time
import threading
import queue
import matplotlib.pyplot as plt

PORT=50505  
SERVER_IP="127.0.0.1"
SERVER_PORT=50506 
HEADER_SIZE=12 
CHUNK_SIZE=4096#bytes sent/received at a time
SMALL_IMAGE=100000#images too small for statistics
SAVE_FOLDER=r"C:\LeopardDrop"
IMAGE_TYPES=(".jpg", ".jpeg", ".png")

#queues so messages come in order
notices=queue.Queue() #message queue
previews=queue.Queue() #file name/path queue
requests=queue.Queue()  #request queue
running=True

def show_updates():
    while True:
        try:
            line=notices.get_nowait()#pull from queue until empty
        except queue.Empty:
            break
        print(line)#print message
    while True:
        try:
            path, filename=previews.get_nowait()#pull from queue until empty
        except queue.Empty:
            break
        plot(path, filename)#preview the image
    while True:
        try:
            sender, count, answer=requests.get_nowait()#pulls requests until empty
        except queue.Empty:
            break
        #put the request in words
        reply=input(sender+" wants to send you "+str(count)+" images. Accept?(Yes/No): ").lower()
        answer.put(reply=="yes")#send the other user the response


#sends commands to the server and returns the reply
def ask_server(command):
    s=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((SERVER_IP, SERVER_PORT))#connect
    s.sendall(command.encode())#send
    reply=s.recv(1024).decode()#get reply
    s.close()
    return reply


def receive_name(connection):
    length_bytes=receive_txt(connection, 2)#recieve 2 bytes
    length=struct.unpack(">H", length_bytes)[0]#decode them into length
    name_bytes=receive_txt(connection, length)#recieve the length specified
    return name_bytes.decode()#return the name

def receive_txt(connection, length):
    data=b""
    while len(data)<length:#recieve until u hit the target length
        piece=connection.recv(length-len(data))
        if piece==b"":#if empty
            return False#close the connection
        data+=piece
    return data

def get_path(filename):
    name, extension=os.path.splitext(filename)
    path=os.path.join(SAVE_FOLDER, filename)
    number=2
    while os.path.exists(path):
        #make file name example(n).jpg until u find a name that hasnt been taken
        path=os.path.join(SAVE_FOLDER, name+" ("+str(number)+")"+extension)#save name
        number=number+1
    return path

def receive_image(connection, filename, size):
    path=get_path(filename)
    received=0#(bytes)
    start=time.time()#(timer)

    file=open(path, "wb")#open a new file on your computer
    while received<size:
        amount=min(CHUNK_SIZE, size-received)#read image in chunks
        piece=connection.recv(amount)
        if piece==b"":#recieved empty piece
            file.close()
            notices.put("The sender disconnected while sending "+filename)
            return False
        file.write(piece)#copy image into your file
        received=received+len(piece)
    file.close()

    #calculate stats
    seconds=time.time()-start
    speed=0
    if seconds>0 and size>SMALL_IMAGE:
        speed=size/1024/1024/seconds#MB/s
    num="-"
    if speed>0:
        num=f"{speed:.2f} MB/s"
    notices.put(f"  Saved {os.path.basename(path)}, {size:,} bytes, "
                f"{seconds:.2f} s, {num}")
    return path

def plot(path,filename):#plot image for preview, help from Claude
    try:
        plt.imshow(plt.imread(path))
        plt.axis("off")
        plt.show()
    except Exception:
        print("Can't show a preview of "+filename)

def handler(connection, address, username):
    sender=receive_name(connection)  #recieve name
    name_bytes=username.encode()#send name
    connection.sendall(struct.pack(">H", len(name_bytes))+name_bytes)
    incoming=struct.unpack(">I", receive_txt(connection, 4))[0]  # how many images they want to send

    #ask for confirmation
    answer=queue.Queue()
    requests.put((sender, incoming, answer))#empty request queue
    print("\nNew notification in inbox, type check to see.")#tell the user a request is waiting
    try:
        accepted=answer.get(timeout=60)#60 seconds to respond
    except queue.Empty:
        accepted=False
    if not accepted:
        connection.sendall(b"NO")#tell the sender no
        notices.put("Declined images from "+sender)
        return
    connection.sendall(b"YES")#tell the sender yes
    notices.put("\n"+sender+" connected from "+address[0])

    count=0
    total=0
    start=time.time()
    while True:
        rec=receive_txt(connection, HEADER_SIZE)
        if rec is False:#images failed to send
            break
        name_length, message_length, size=struct.unpack(">HHQ", rec)
        if name_length==0:#end of data
            connection.sendall(struct.pack(">I", count))
            break

        name_bytes=receive_txt(connection, name_length)
        message_bytes=receive_txt(connection, message_length)
        if name_bytes is False or message_bytes is False:#in case sender disconnects
            break
        filename=name_bytes.decode()
        message=message_bytes.decode()
        if message!="":
            notices.put("Message from "+sender+": "+message)#add message to queue
        path=receive_image(connection, filename, size)
        if path is False:
            break
        count=count+1#count amount of images
        total=total+size#total size of all images sent
        previews.put((path, filename))#add file name/ppath to preview queue

    seconds=time.time()-start#time it took for transfer
    megabytes=total/1024/1024
    notices.put(f"Finished: {count} images from {sender}, {megabytes:.2f} MB in {seconds:.2f} s")

def listen(server, username):#constantly called
    server.settimeout(1.0)#1 second until the client stops listening after 'quit'
    while running:
        try:
            connection, address=server.accept()#connect if possible
        except socket.timeout:
            continue
        try:
            handler(connection, address, username)#exchange names, confirmation, recieve
        except Exception as error:
            notices.put("Transfer stopped: "+str(error))
        finally:
            connection.close()
    server.close()

def find(path):
    images=[]
    if os.path.isfile(path):#is there a file here(or folder)
        if path.lower().endswith(IMAGE_TYPES):
            images.append(path)
    else:
        for name in os.listdir(path):#go through files in folder
            if name.lower().endswith(IMAGE_TYPES):
                images.append(os.path.join(path, name))#add unique paths to list
    return images


def header(filename, size, message):#make each image header like DNS header lab
    name_bytes=filename.encode()
    message_bytes=message.encode()#turn everything into bytes
    #include lengths to sort through header
    header=struct.pack(">HHQ", len(name_bytes), len(message_bytes), size)
    return header+name_bytes+message_bytes#put it all together

def send_image(connection, path, message):
    #collect image data
    filename=os.path.basename(path)
    size=os.path.getsize(path)
    connection.sendall(header(filename, size, message))#send the header

    amount=0
    start=time.time()
    file=open(path, "rb")#open the file
    while True:
        chunk=file.read(CHUNK_SIZE)#read in chunks
        if chunk==b"":#until recieving an empty chunk
            break
        connection.sendall(chunk)#send the chunks
        amount+=len(chunk)#track the amount sent
        print("  "+str(amount*100//size)+"%", end="\r")#percent done
    file.close()
    
    #calculate stats
    seconds=time.time()-start
    speed=0
    if seconds>0 and size>SMALL_IMAGE:
        speed=size/1024/1024/seconds#MB/s
    speed_text="-"
    if speed>0:
        speed_text=f"{speed:.2f} MB/s"
    print(f"  Sent {filename}, {size:,} bytes, {seconds:.2f} s, {speed_text}")
    return size, speed



def summary(results):#more statistics(biggest/smallest+fastest/slowest)
    if len(results)==0:
        return
    largest=results[0]
    smallest=results[0]
    for image in results:
        if image["size"]>largest["size"]:
            largest=image
        if image["size"]<smallest["size"]:
            smallest=image
    print(f"Largest:  {largest['name']} ({largest['size']/1024/1024:.2f} MB)")
    print(f"Smallest: {smallest['name']} ({smallest['size']/1024/1024:.2f} MB)")

    timed=[]  #doesn't work with images too small
    for image in results:
        if image["speed"]>0:
            timed.append(image)
    if len(timed)==0:
        return
    fastest=timed[0]
    slowest=timed[0]
    for image in timed:
        if image["speed"]>fastest["speed"]:
            fastest=image
        if image["speed"]<slowest["speed"]:
            slowest=image
    print(f"Fastest:  {fastest['name']} ({fastest['speed']:.2f} MB/s)")
    print(f"Slowest:  {slowest['name']} ({slowest['speed']:.2f} MB/s)")

def send_images(ip, port, images, message, username):#for more than one image
    count=0
    total=0
    results=[]# Stats of images
    start=time.time()
    connection=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.settimeout(10)

    try:
        connection.connect((ip, port))#connect
        name_bytes=username.encode()#send name
        connection.sendall(struct.pack(">H", len(name_bytes))+name_bytes)
        receiver=receive_name(connection)#recieve name
        print("Connected to "+receiver+" ("+ip+")")
        #send amount of images and trigger the confirmation from the recievers handler
        connection.sendall(struct.pack(">I", len(images)))
        print("Waiting for "+receiver+" to accept")
        connection.settimeout(70)#wait for answer
        decision=receive_txt(connection, 3)#b"YES" or b"NO"
        connection.settimeout(10)#return timeout speed to normal
        if decision!=b"YES":
            print(receiver+" declined the images.")
            connection.close()
            return
        for path in images:#send the image and record stats in results
            print("Sending "+os.path.basename(path))
            size, speed=send_image(connection, path, message)
            message=""#Only send the message with first image
            results.append({"name": os.path.basename(path), "size": size, "speed": speed})

        connection.sendall(struct.pack(">HHQ", 0, 0, 0))#End header
        connection.settimeout(60)#Extra time for big files
        reply=receive_txt(connection, 4)#amount of images confirmed
        if reply is False:#no confirmations
            print("No confirmation from receiver")
        else:#some confirmations
            count=struct.unpack(">I", reply)[0]
            print(f"{receiver} confirmed {count} images")
    except OSError as error:
        print("Transfer stopped: "+str(error))
    connection.close()

    results=results[:count]#Only keep stats for confirmed image
    for image in results:
        total+=image["size"]
    #overall stats
    seconds=time.time()-start
    megabytes=total/1024/1024
    speed=0
    if seconds>0:
        speed=megabytes/seconds
    print(f"\n{count}/{len(images)} images confirmed")
    if count<len(images):#which images didnt send
        not_sent=[]
        for path in images[count:]:
            not_sent.append(os.path.basename(path))
        print("Not confirmed: "+", ".join(not_sent))
    print(f"Total: {megabytes:.2f} MB in {seconds:.2f} s, average {speed:.2f} MB/s")
    if count>0:
        print(f"Average image size: {megabytes/count:.2f} MB")
    summary(results)

def main():
    global running
    print("Welcome to the LeopardDrop!")
    print("You can send and receive images to other users.")
    my_ip=input("Your IP address: ").strip()
    while True:
        name=input("Choose a username: ").strip()
        #the server checks the username and records port+IP
        reply=ask_server("JOIN "+name+" "+my_ip+" "+str(PORT))
        if reply=="OK":#if username is approved
            break
        print(reply)

    #prepping for listening
    server=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("0.0.0.0", PORT))
    server.listen()
    listener=threading.Thread(target=listen, args=(server, name))  # receive in the background
    listener.start()

    print("Your IP: "+my_ip)
    print(name+" is listening on port "+str(PORT))
    print("Saving images to "+SAVE_FOLDER)
    print("Commands: send, users, check, quit")

    # menu loop
    while True:
        show_updates()
        command=input("Command: ").split("\n")[-1].strip().lower()#Spyder can add printed notifications to the input, keep only the last line
        if command=="send":
            #collect images until user types send again
            images=[]
            while True:
                show_updates()
                path=input("Image name or folder path(type send when done): ")
                path=path.strip()
                path=path.strip('"')
                if path.lower()=="send":
                    break
                if not os.path.exists(path):
                    print("Not Found")
                    continue
                found=find(path)
                images=images+found
                print(f"Added {len(found)} image(s), {len(images)} in total")
            if len(images)==0:
                print("No images to send.")
                continue

            show_updates()
            message=input("Send a message with images(press Enter to skip): ")
            show_updates()
            receiver=input("Receiver's username: ").strip()
            reply=ask_server("FIND "+receiver) #ask the server for users IP and port
            if reply=="NO":
                print(receiver+" isn't online.")
                continue
            ip, port=reply.split()
            port=int(port)
            send_images(ip, port, images, message, name)
        elif command=="users":
            print("Online: "+ask_server("LIST"))#everyone connected to the server
        elif command=="check":
            continue#the top of the loop shows the notifications
        elif command=="quit":
            break
        else:
            print("Unknown command. Commands: send, users, check, quit")
    #quit
    ask_server("LEAVE "+name)#remove name from the server
    print("Shutting down")
    running=False#listener stops after 1 second
    print("Goodbye!")
    
main()
