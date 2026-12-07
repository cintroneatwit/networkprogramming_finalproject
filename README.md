# LeopardDrop

LeopardDrop is a Python image-transfer program for a local network. Users find each other by username through a server (LeopardHub), then send images or folders of images directly to each other over TCP.

Group 12: Eduardo Cintron, Ben Puglia. COMP 2100-03B, 05C Network Programming, Professor Othman.

## Files

- LeopardHub.py: Directory server. Stores each user's username, IP address and port on TCP port 50506.
- LeopardDrop.py: The client. It sends and receives images on TCP port 50505.

## Requirements

- Python 3
- matplotlib for image previews
- Every computer on the same local network

## Setup

1. In LeopardDrop.py on every computer, set SERVER_IP to the IP address of the computer running the hub.
2. Received images are saved to C:\LeopardDrop. Create that folder before receiving if it doesn't exist.

## Running

1. Start the hub first: python LeopardHub.py. It prints LeopardHub running on port 50506.
2. On each computer, run python LeopardDrop.py.
3. Type your own IP address, then choose a username. The hub rejects blank names, names with spaces, names over 20 characters, and names already in use.

## Commands

- send: Add image files or folders (type send again when done), add an optional message, then type the receiver's username.
- users: Lists everyone currently connected to the hub.
- check: Shows waiting notifications, such as a request to accept images.
- quit: Removes your name from the hub and closes LeopardDrop.

When someone sends you images, you'll see "New notification in inbox, type check to see." Type check, then answer yes or no. A request you don't answer within 60 seconds counts as declined.

Only .jpg, .jpeg and .png files are sent. Duplicate filenames are saved as name (2).jpg, name (3).jpg, and so on.

## Running two users on one computer (testing)

Make a copy of LeopardDrop.py for the second user and change PORT (for example to 50507) and SAVE_FOLDER to a different folder, so the two copies don't clash.

## How it works

- The hub uses short text commands: JOIN name ip port, FIND name, LIST and LEAVE name.
- Transfers use a binary protocol built with Python's struct module: a username exchange, an image count with a YES/NO reply, a 12-byte header for each image (filename length, message length, file size), then the image bytes in 4 KB chunks. An all-zero header ends the transfer, and the receiver replies with how many images it saved.
- A background listener thread receives images and puts notices, previews and requests into queues. The main thread prints them, so output never interrupts typing.

## Limitations

- No encryption or authentication. Only use it on a trusted network.
- A name stays on the hub if LeopardDrop is closed without typing quit.

## External libraries

Python standard library (socket, struct, threading, queue, os, time) and matplotlib for previews.
