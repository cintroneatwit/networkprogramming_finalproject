import socket

users = {}  # username -> "IP port"

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind(("", 50506))
s.listen()
print("LeopardHub running on port 50506")

while True:
    cs, addr = s.accept()
    words = cs.recv(1024).decode().split()
    if words[0] == "JOIN":  # JOIN name port
        users[words[1]] = addr[0] + " " + words[2]  # save their IP and port
        cs.sendall(b"OK")
    elif words[0] == "FIND":  # FIND name
        cs.sendall(users.get(words[1], "NOTFOUND").encode())
    cs.close()
