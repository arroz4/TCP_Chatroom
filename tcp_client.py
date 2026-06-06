import socket
import threading
import sys

target_host = "127.0.0.1"
target_port = 9996


def receive_messages(client_socket):
    """Receive messages from server in a separate thread"""
    while True:
        try:
            message = client_socket.recv(4096).decode()
            if message:
                print(f"\n{message}")
                print("You: ", end="", flush=True)
            else:
                break
        except:
            break


def send_messages(client_socket, username):
    """Send messages to server"""
    print(f"\n[+] Connected as {username}")
    print("Format: recipient:message")
    print("Examples:")
    print("  User2:Hello there!")
    print("  All:Hello everyone!")
    print("Type 'quit' to exit\n")
    
    while True:
        try:
            message = input(f"{username}: ").strip()
            
            if message.lower() == "quit":
                print("[+] Disconnecting...")
                break
            
            if message:
                client_socket.send(message.encode())
        except KeyboardInterrupt:
            print("\n[+] Disconnecting...")
            break
        except Exception as e:
            print(f"[-] Error: {e}")
            break


def connect_chat_client(username):
    """Connect to the chat server"""
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect((target_host, target_port))
        
        # Send username for registration
        client.send(username.encode())
        
        # Receive welcome message
        response = client.recv(4096).decode()
        print(f"[Server] {response}")
        
        if "ERROR" in response:
            client.close()
            return
        
        # Start receiving thread
        receive_thread = threading.Thread(target=receive_messages, args=(client,), daemon=True)
        receive_thread.start()
        
        # Start sending thread
        send_messages(client, username)
        
        client.close()
    
    except Exception as e:
        print(f"[-] Connection error: {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        username = sys.argv[1]
    else:
        username = input("Enter your username: ").strip()
    
    if not username:
        print("[-] Username cannot be empty")
        sys.exit(1)
    
    connect_chat_client(username)