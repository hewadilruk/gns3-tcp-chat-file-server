import socket
import struct
import threading

HOST = "0.0.0.0"
PORT = 5000
MAX_FRAME_SIZE = 50 * 1024 * 1024  # 50 MB limit

clients = {}  # socket -> username
clients_lock = threading.Lock()


def send_frame(sock: socket.socket, payload: bytes) -> None:
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_exact(sock: socket.socket, num_bytes: int) -> bytes:
    buf = bytearray()
    while len(buf) < num_bytes:
        chunk = sock.recv(num_bytes - len(buf))
        if not chunk:
            raise ConnectionError("Peer closed connection")
        buf.extend(chunk)
    return bytes(buf)


def recv_frame(sock: socket.socket) -> bytes:
    raw_len = recv_exact(sock, 4)
    (frame_len,) = struct.unpack("!I", raw_len)
    if frame_len > MAX_FRAME_SIZE:
        raise ValueError(f"Frame size {frame_len} exceeds limit")
    return recv_exact(sock, frame_len)


def broadcast(payload: bytes, exclude: socket.socket | None = None) -> None:
    with clients_lock:
        targets = [c for c in clients if c is not exclude]
    for conn in targets:
        try:
            send_frame(conn, payload)
        except OSError:
            remove_client(conn)


def remove_client(conn: socket.socket) -> None:
    with clients_lock:
        username = clients.pop(conn, None)
    try:
        conn.close()
    except OSError:
        pass
    if username:
        print(f"[-] {username} disconnected")
        broadcast(f"MSG:*** {username} left the chat ***".encode("utf-8"))


def handle_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    try:
        first_frame = recv_frame(conn).decode("utf-8")
        if not first_frame.startswith("HELLO:"):
            conn.close()
            return
        username = first_frame[6:].strip() or f"{addr[0]}:{addr[1]}"

        with clients_lock:
            clients[conn] = username

        print(f"[+] {username} connected from {addr[0]}:{addr[1]}")
        send_frame(conn, f"MSG:*** Welcome, {username}! Commands: /list, /send <file>, /quit ***".encode("utf-8"))
        broadcast(f"MSG:*** {username} joined the chat ***".encode("utf-8"), exclude=conn)

        while True:
            frame = recv_frame(conn)
            if frame.startswith(b"MSG:"):
                text = frame[4:].decode("utf-8", errors="replace")
                print(f"[{username}] {text}")
                broadcast(f"MSG:[{username}] {text}".encode("utf-8"), exclude=conn)

            elif frame.startswith(b"LIST:"):
                with clients_lock:
                    user_list = ", ".join(clients.values())
                send_frame(conn, f"MSG:[Server] Online users: {user_list}".encode("utf-8"))

            elif frame.startswith(b"FILE:"):
                header, file_data = frame[5:].split(b"\n", 1)
                filename = header.decode("utf-8", errors="replace")
                print(f"[FILE] {username} sent '{filename}' ({len(file_data)} bytes)")
                relay_payload = b"FILE:" + f"{username}:{filename}\n".encode("utf-8") + file_data
                broadcast(relay_payload, exclude=conn)
                send_frame(conn, f"MSG:[Server] Broadcasted '{filename}' ({len(file_data)} bytes)".encode("utf-8"))

    except (ConnectionError, ValueError, OSError):
        pass
    finally:
        remove_client(conn)


def main() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(16)
    print(f"[*] TCP Chat & File Server listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = srv.accept()
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\n[*] Shutting down server...")
    finally:
        srv.close()


if __name__ == "__main__":
    main()