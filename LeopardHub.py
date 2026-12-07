import socket
users={}
MAX_NAME=20  # longest allowed username

# listen for clients on port 50506
s=socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind(("", 50506))
s.listen()
print("LeopardHub running on port 50506")

while True:
    cs, addr=s.accept()
    try:
        words=cs.recv(1024).decode().split()
        if len(words)>=3 and words[0]=="JOIN":  #JOIN,name,ip,port(join the server)
            name=" ".join(words[1:-2])  # everything between JOIN and the ip
            address=words[-2]+" "+words[-1]
            if name=="":
                cs.sendall(b"Your username cannot be blank.")
            elif " " in name:
                cs.sendall(b"Your username cannot have spaces.")
            elif len(name)>MAX_NAME:
                cs.sendall(("Your username must be "+str(MAX_NAME)+" characters or less.").encode())
            elif name in users and users[name]!=address:  # someone else has it
                cs.sendall(b"That username is taken.")
            else:
                users[name]=address  # save their IP and port
                cs.sendall(b"OK")
        elif len(words)==2 and words[0]=="FIND":  #FIND,name(get IP of a user)
            cs.sendall(users.get(words[1], "NO").encode())  #IP assciated with name or NO
        elif len(words)==2 and words[0]=="LEAVE":
            users.pop(words[1], None)#remove name if it's there
            cs.sendall(b"OK")
        elif len(words)==1 and words[0]=="LIST":  #LIST(list of names of users)
            if len(users)==0:
                cs.sendall(b"nobody")
            else:
                cs.sendall(" ".join(users).encode())
        else:
            cs.sendall(b"ERROR")#not in command list
    except Exception as error:
        print("Bad request from "+addr[0]+": "+str(error))#prevents crashing
    finally:
        cs.close()
