import os
import socket
import struct
import time
import threading
import queue
import matplotlib.pyplot as plt

PORT = 50505
SERVER_IP = "127.0.0.1"  # IP of the computer running LeopardHub.py
SERVER_PORT = 50506
FIXED_HEADER = 12
CHUNK_SIZE = 4096
SMALL_IMAGE = 100000
SAVE_FOLDER = r"C:\LeopardDropA"
IMAGE_TYPES = (".jpg", ".jpeg", ".png")
MAX_NAME = 20

notices = queue.Queue() #message queue
previews = queue.Queue() #file name/path queue
running = True


def show_updates():
    while True:
        try:
            line = notices.get_nowait()#pull from queue
        except queue.Empty:
            break
        print(line)
    while True:
        try:
            path, filename = previews.get_nowait()#pull from queue
        except queue.Empty:
            break
        plot(path, filename)


def username():#from lab 6
    while True:
        username = input("Choose a username: ").strip()
        if username == "":
            print("Your username cannot be blank.")
        elif " " in username:
            print("Your username cannot have spaces.")
        elif len(username) > MAX_NAME:
            print("Your username must be " + str(MAX_NAME) + " characters or less.")
        else:
            return username

# send one command to the directory server and return its reply
def ask_server(command):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((SERVER_IP, SERVER_PORT))
    s.sendall(command.encode())
    reply = s.recv(1024).decode()
    s.close()
    return reply

def send_name(connection, username):
    name_bytes = username.encode()
    connection.sendall(struct.pack(">H", len(name_bytes)) + name_bytes)

def receive_name(connection):
    length_bytes = receive_txt(connection, 2)
    length = struct.unpack(">H", length_bytes)[0]
    name_bytes = receive_txt(connection, length)
    return name_bytes.decode()


def receive_txt(connection, length):
    data=b""
    while len(data)<length:#recieve under the limit
        piece=connection.recv(length-len(data))
        if piece==b"":
            return False  # The receiver closed the connection
        data+=piece
    return data

# saves images received to the SAVE_FOLDER folder
def get_path(filename):
    name, extension=os.path.splitext(filename)
    path=os.path.join(SAVE_FOLDER, filename)
    number=2
    while os.path.exists(path):
        path=os.path.join(SAVE_FOLDER, name+" ("+str(number)+")"+extension)
        number=number+1
    return path


def receive_image(connection, filename, size):
    path=get_path(filename)
    received=0
    start=time.time()

    file=open(path, "wb")
    while received<size:
        amount=min(CHUNK_SIZE, size-received)#read in chunks
        piece=connection.recv(amount)
        if piece==b"":
            file.close()
            notices.put("  The sender disconnected in the middle of "+filename)
            return False
        file.write(piece)#copy image into your file
        received=received+len(piece)
    file.close()
    
    #timing the recieving
    seconds=time.time()-start 
    speed = 0
    if seconds > 0 and size > SMALL_IMAGE:
        speed=size/1024/1024/seconds
    speed_text="-"
    if speed>0:
        speed_text=f"{speed:.2f} MB/s"
    notices.put(f"  Saved {os.path.basename(path)}, {size:,} bytes, "
                f"{seconds:.2f} s, {speed_text}")
    return path

#shows a preview of received images in Spyder plot
def plot(path,filename):
    try:
        plt.imshow(plt.imread(path))
        plt.axis("off")
        plt.show()
    except Exception:
        print("Can't show a preview of " + filename)


def handler(connection, address, username):
    sender = receive_name(connection)
    send_name(connection, username)
    notices.put("\n" + sender + " connected from " + address[0])

    count = 0
    total = 0
    start = time.time()
    while True:
        fixed = receive_txt(connection, FIXED_HEADER)
        if fixed is False:
            break
        name_length, message_length, size=struct.unpack(">HHQ", fixed)
        if name_length == 0:
            connection.sendall(struct.pack(">I", count))
            break

        name_bytes = receive_txt(connection, name_length)
        message_bytes = receive_txt(connection, message_length)
        if name_bytes is False or message_bytes is False:
            break
        filename=name_bytes.decode()
        message = message_bytes.decode()
        if message != "":
            notices.put("Message from " + sender + ": " + message)

        path=receive_image(connection, filename, size)
        if path is False:
            break
        count=count+1
        total=total+size
        previews.put((path, filename))

    seconds=time.time()-start
    megabytes=total/1024/1024
    notices.put(f"Finished: {count} images from {sender}, {megabytes:.2f} MB in {seconds:.2f} s")


def listen(server, username):
    server.settimeout(1.0)
    while running:
        try:
            connection, address=server.accept()
        except socket.timeout:
            continue
        try:
            handler(connection, address, username)
        except Exception as error:
            notices.put("Transfer stopped: " + str(error))
        finally:
            connection.close()
    server.close()


# follow the system path and save images in a list
def find(path):
    images=[]
    if os.path.isfile(path):#is there a file here(or folder)
        if path.lower().endswith(IMAGE_TYPES):
            images.append(path)
    else:
        for name in os.listdir(path):#go through files in folder
            if name.lower().endswith(IMAGE_TYPES):
                images.append(os.path.join(path, name))
    return images

# make each image header like DNS header lab
def header(filename, size, message):
    name_bytes=filename.encode()
    message_bytes=message.encode()
    header=struct.pack(">HHQ", len(name_bytes), len(message_bytes), size)
    return header+name_bytes+message_bytes#include lengths to sort through header

# send image in chunks
def send_image(connection, path, message):
    filename=os.path.basename(path)
    size=os.path.getsize(path)
    connection.sendall(header(filename, size, message))

    amount=0
    start=time.time()
    file=open(path, "rb")
    while True:
        chunk=file.read(CHUNK_SIZE)
        if chunk==b"": # empty chunk, end loop
            break
        connection.sendall(chunk)
        amount+=len(chunk)
        print("  "+str(amount*100//size)+"%", end="\r") # percent done
    file.close()

    seconds=time.time()-start
    speed=0
    if seconds>0 and size>SMALL_IMAGE:
        speed=size/1024/1024/seconds
    speed_text="-"
    if speed>0:
        speed_text=f"{speed:.2f} MB/s"
    print(f"  Sent {filename}, {size:,} bytes, {seconds:.2f} s, {speed_text}")
    return size, speed


def summary(results):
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

    timed=[]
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

#send multiple images with connection
def send_images(ip, port, images, message, username):
    count=0
    total=0
    receiver="Receiver"
    results=[]  # Stats of images
    start=time.time()
    connection=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.settimeout(10)

    try:
        connection.connect((ip, port))
        send_name(connection, username)
        receiver=receive_name(connection)
        print("Connected to "+receiver+" ("+ip+")")
        for path in images:
            print("Sending "+os.path.basename(path))
            size, speed=send_image(connection, path, message)
            message=""  # Only send the message with first image
            results.append({"name": os.path.basename(path), "size": size, "speed": speed})

        connection.sendall(struct.pack(">HHQ", 0, 0, 0))  # End header
        connection.settimeout(60)  #Extra time to save big files
        reply=receive_txt(connection, 4)  #amount of images
        if reply is False:
            print("No confirmation from receiver")
        else:
            count=struct.unpack(">I", reply)[0]
            print(f"{receiver} confirmed {count} images")
    except OSError as error:
        print("Transfer stopped: "+str(error))
    connection.close()

    results=results[:count]  # Only keep stats for confirmed images
    for image in results:
        total+=image["size"]

    seconds=time.time()-start
    megabytes=total/1024/1024
    speed=0
    if seconds>0:
        speed=megabytes/seconds
    print(f"\n{count}/{len(images)} images confirmed")
    if count<len(images):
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
    print("Welcome to the LeopardDrop program!")
    print("You can send and receive images at the same time.")
    name=username()
    ask_server("JOIN "+name+" "+str(PORT))  # tell the server our name and port

    server=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("0.0.0.0", PORT))
    server.listen()
    listener=threading.Thread(target=listen, args=(server, name))
    listener.start()

    print("Your IP: " + socket.gethostbyname(socket.gethostname()))
    print(name + " is listening on port " + str(PORT))
    print("Saving images to " + SAVE_FOLDER)
    print("Commands: send, check (or just Enter), quit")

    while True:
        show_updates()
        command=input("> ").strip().lower()
        if command=="send":
            images=[]
            while True:
                show_updates()
                path=input("Image name or folder path (type send when done): ")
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
            reply=ask_server("FIND "+receiver)  # ask the server for their IP and port
            if reply=="NOTFOUND":
                print(receiver+" isn't online.")
                continue
            ip, port=reply.split()
            port=int(port)

            send_images(ip, port, images, message, name)
        elif command=="check" or command=="":
            pass
        elif command=="quit":
            break
        else:
            print("Unknown command. Commands: send, check, quit")

    print("Shutting down...")
    running=False
    listener.join()
    show_updates()
    print("Goodbye!")


if __name__ == "__main__":
    main()
