import subprocess
import time
import sys
import socket
import webbrowser


def get_lan_ip():
    """Best-effort LAN IP discovery for easy browser access."""
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        ip = probe.getsockname()[0]
        probe.close()
        return ip
    except Exception:
        return "127.0.0.1"


def is_port_open(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0

def start_server():
    """Start the TCP server"""
    print("[+] Starting TCP Server...")
    return subprocess.Popen([sys.executable, "tcp_server.py"])

def start_web_app():
    """Start Flask web application"""
    print("[+] Starting Web UI on http://127.0.0.1:5000 ...")
    return subprocess.Popen([sys.executable, "web_app.py"])


def stop_process(proc, name):
    """Terminate a child process gracefully, then force kill if needed."""
    if proc is None:
        return

    if proc.poll() is not None:
        return

    print(f"[+] Stopping {name}...")
    proc.terminate()

    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        print(f"[!] {name} did not stop in time, forcing shutdown...")
        proc.kill()
        proc.wait(timeout=2)

def start_clients():
    """Start 3 client instances"""
    users = ["User1", "User2", "User3"]
    clients = []
    
    time.sleep(2)  # Wait for server to start
    
    for user in users:
        print(f"[+] Starting {user}...")
        # For Windows: use 'start' command to open in new window
        proc = subprocess.Popen(
            f'start cmd /k python tcp_client.py {user}',
            shell=True
        )
        clients.append(proc)
        time.sleep(0.5)  # Stagger the connections
    
    return clients

def main():
    print("========================================")
    print("  TCP Chat System Launcher (Web UI)")
    print("========================================")
    
    existing_server = is_port_open("127.0.0.1", 9996)
    server_proc = None

    if existing_server:
        print("[i] TCP server already running on port 9996, reusing it.")
    else:
        server_proc = start_server()
        time.sleep(1.0)

        if server_proc.poll() is not None:
            print("[-] TCP server failed to start. Please check tcp_server.py errors.")
            return

        if not is_port_open("127.0.0.1", 9996):
            print("[-] TCP server is not listening on port 9996.")
            return

    web_proc = start_web_app()
    time.sleep(0.8)

    if web_proc.poll() is not None:
        print("[-] Web UI failed to start. Please check web_app.py errors.")
        return

    lan_ip = get_lan_ip()
    
    print("\n[+] Web UI and server started!")
    print("[+] Open local: http://127.0.0.1:5000")
    print(f"[+] Open LAN:   http://{lan_ip}:5000")
    print("[+] Add users from the left panel and chat live")
    print("[+] Right panel shows server events/messages")

    lan_url = f"http://{lan_ip}:5000/"
    print(f"[+] Opening default browser: {lan_url}")
    try:
        webbrowser.open(lan_url)
    except Exception as e:
        print(f"[!] Could not auto-open browser: {e}")

    print("\n[+] Press Ctrl+C to stop everything\n")
    
    try:
        # Keep launcher alive until Ctrl+C or one of the managed children exits.
        while True:
            if web_proc.poll() is not None:
                print("[-] Web UI process exited.")
                break

            if server_proc is not None and server_proc.poll() is not None:
                print("[-] TCP server process exited.")
                break

            time.sleep(0.3)

    except KeyboardInterrupt:
        print("\n[+] Ctrl+C received. Shutting down...")

    finally:
        stop_process(web_proc, "Web UI")
        if server_proc is not None:
            stop_process(server_proc, "TCP server")
        print("[+] Shutdown complete.")

if __name__ == "__main__":
    main()
