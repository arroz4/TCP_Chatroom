from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
import socket
import threading
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tcp_chatroom_web_secret'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

TCP_HOST = "127.0.0.1"
TCP_PORT = 9996

# {username: socket}
tcp_connections = {}
tcp_lock = threading.Lock()

# {username: [{"from", "to", "content", "time"}]}
message_history = {}

# [{time, message}]
server_logs = []
logs_lock = threading.Lock()


def add_server_log(message):
    timestamp = time.strftime("%H:%M:%S")
    entry = {"time": timestamp, "message": message}
    with logs_lock:
        server_logs.append(entry)
        if len(server_logs) > 300:
            server_logs.pop(0)
    socketio.emit("server_log", entry)


def receive_messages(username, tcp_socket):
    """Background thread: forwards incoming TCP messages to the browser via SocketIO."""
    while True:
        try:
            raw = tcp_socket.recv(4096).decode()
            if not raw:
                break

            timestamp = time.strftime("%H:%M:%S")

            # Determine message type
            if ": " in raw and not raw.startswith("[") and not raw.startswith("ERROR"):
                sender, content = raw.split(": ", 1)
                msg_type = "received"
                msg = {
                    "type": msg_type,
                    "sender": sender.strip(),
                    "content": content.strip(),
                    "time": timestamp,
                }
                history_entry = {
                    "from": sender.strip(),
                    "to": username,
                    "content": content.strip(),
                    "time": timestamp,
                }
                add_server_log(f"Message to {username} from {sender.strip()}: {content.strip()}")
            else:
                msg_type = "system"
                msg = {
                    "type": msg_type,
                    "sender": "Server",
                    "content": raw,
                    "time": timestamp,
                }
                history_entry = {
                    "from": "Server",
                    "to": username,
                    "content": raw,
                    "time": timestamp,
                }

            with tcp_lock:
                message_history.setdefault(username, []).append(history_entry)

            socketio.emit("new_message", {"username": username, "message": msg})

        except Exception:
            break

    # Clean up on disconnect
    with tcp_lock:
        tcp_connections.pop(username, None)

    add_server_log(f"User {username} disconnected")
    socketio.emit("user_disconnected", {"username": username})


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/users", methods=["GET"])
def get_users():
    with tcp_lock:
        users = list(tcp_connections.keys())
    return jsonify({"users": users})


@app.route("/api/connect", methods=["POST"])
def connect_user():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()

    if not username:
        return jsonify({"error": "Username cannot be empty"}), 400
    if len(username) > 30:
        return jsonify({"error": "Username too long"}), 400

    with tcp_lock:
        if username in tcp_connections:
            return jsonify({"error": "Username already connected"}), 400

    try:
        tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_socket.connect((TCP_HOST, TCP_PORT))
        tcp_socket.send(username.encode())

        response = tcp_socket.recv(4096).decode()

        if "ERROR" in response:
            tcp_socket.close()
            return jsonify({"error": response}), 400

        with tcp_lock:
            tcp_connections[username] = tcp_socket
            message_history.setdefault(username, [])

        thread = threading.Thread(
            target=receive_messages, args=(username, tcp_socket), daemon=True
        )
        thread.start()

        add_server_log(f"User {username} connected from web UI")
        socketio.emit("user_connected", {"username": username})

        return jsonify({"success": True, "message": response})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/send", methods=["POST"])
def send_message():
    data = request.get_json(silent=True) or {}
    sender = str(data.get("sender", "")).strip()
    recipient = str(data.get("recipient", "")).strip()
    content = str(data.get("content", "")).strip()

    if not sender or not recipient or not content:
        return jsonify({"error": "Missing required fields"}), 400

    with tcp_lock:
        if sender not in tcp_connections:
            return jsonify({"error": "Sender not connected"}), 400
        tcp_socket = tcp_connections[sender]

    try:
        tcp_socket.send(f"{recipient}:{content}".encode())

        timestamp = time.strftime("%H:%M:%S")
        history_entry = {
            "from": sender,
            "to": recipient,
            "content": content,
            "time": timestamp,
        }

        with tcp_lock:
            message_history.setdefault(sender, []).append(history_entry)

        add_server_log(f"Message from {sender} → {recipient}: {content}")

        # Echo the sent message back to the UI immediately
        socketio.emit(
            "new_message",
            {
                "username": sender,
                "message": {
                    "type": "sent",
                    "sender": sender,
                    "recipient": recipient,
                    "content": content,
                    "time": timestamp,
                },
            },
        )

        return jsonify({"success": True})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/history/<username>", methods=["GET"])
def get_history(username):
    with tcp_lock:
        history = list(message_history.get(username, []))
    return jsonify({"history": history})


@app.route("/api/logs", methods=["GET"])
def get_logs():
    with logs_lock:
        logs = list(server_logs[-100:])
    return jsonify({"logs": logs})


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=False)
