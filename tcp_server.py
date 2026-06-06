import socket 
import threading 

bind_ip = "0.0.0.0" 
bind_port = 9996

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM) 
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((bind_ip, bind_port)) 
server.listen(5) 

print(f"[+] Listening on port {bind_ip} : {bind_port}")

# Dictionary to store connected clients: {username: client_socket}
connected_clients = {}
clients_lock = threading.Lock()

def handle_client(client_socket, addr):
    """Handle a connected client"""
    username = None
    try:
        # First message should be username registration
        username_msg = client_socket.recv(4096).decode()
        username = username_msg.strip()

        if not username:
            # Ignore probe/empty connections gracefully.
            client_socket.close()
            return
        
        with clients_lock:
            if username in connected_clients:
                client_socket.send("ERROR: Username already taken".encode())
                client_socket.close()
                return
            
            connected_clients[username] = client_socket
        
        print(f"[+] {username} connected from {addr[0]}:{addr[1]}")
        client_socket.send(f"SUCCESS: Welcome {username}!".encode())
        
        # Keep the connection open and listen for messages
        while True:
            message = client_socket.recv(4096).decode()
            
            if not message:
                break
            
            # Parse message format: "recipient:message_content"
            if ":" in message:
                recipient, msg_content = message.split(":", 1)
                recipient = recipient.strip()
                msg_content = msg_content.strip()
                
                with clients_lock:
                    # Check if broadcasting to all users
                    if recipient.lower() == "all":
                        # Send message to all clients except the sender
                        sent_count = 0
                        for other_user, other_socket in connected_clients.items():
                            if other_user != username:  # Don't send to self
                                try:
                                    other_socket.send(f"{username}: {msg_content}".encode())
                                    sent_count += 1
                                except:
                                    pass
                        
                        if sent_count > 0:
                            client_socket.send(f"[Message sent to {sent_count} users]".encode())
                            print(f"[+] Broadcast from {username}: {msg_content}")
                        else:
                            client_socket.send("ERROR: No other users connected".encode())
                    
                    elif recipient in connected_clients:
                        # Send message to specific recipient
                        recipient_socket = connected_clients[recipient]
                        try:
                            recipient_socket.send(f"{username}: {msg_content}".encode())
                            client_socket.send(f"[Message sent to {recipient}]".encode())
                            print(f"[+] Message from {username} to {recipient}: {msg_content}")
                        except:
                            client_socket.send(f"ERROR: Could not send to {recipient}".encode())
                    else:
                        client_socket.send(f"ERROR: User {recipient} not found".encode())
            else:
                client_socket.send("ERROR: Use format 'recipient:message'".encode())
    
    except Exception as e:
        print(f"[-] Error with client {username}: {e}")
    
    finally:
        # Remove client from connected list
        if username:
            with clients_lock:
                if username in connected_clients:
                    del connected_clients[username]
            print(f"[-] {username} disconnected")
        
        client_socket.close()

# Main server loop
try:
    while True:
        client, addr = server.accept() 
        print(f"[+] Accepted connection from: {addr[0]}:{addr[1]}")
        client_handler = threading.Thread(target=handle_client, args=(client, addr))
        client_handler.daemon = True
        client_handler.start()
except KeyboardInterrupt:
    print("\n[+] Server shutdown requested (Ctrl+C)")
finally:
    with clients_lock:
        for _, client_socket in connected_clients.items():
            try:
                client_socket.close()
            except Exception:
                pass
        connected_clients.clear()

    try:
        server.close()
    except Exception:
        pass

    print("[+] TCP server stopped")