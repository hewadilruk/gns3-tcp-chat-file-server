import os
import socket
import struct
import sys
import threading

SERVER_IP = "192.168.1.10"
SERVER_PORT = 5000


def send_frame(sock: socket.socket, payload: bytes) -> None:
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_exact(sock: socket.socket, num_bytes: int) -> bytes:
    buf = bytearray()
    while len(buf) < num_bytes:
        chunk = sock.recv(num_bytes - len(buf))
        if not chunk:
            raise ConnectionError("Disconnected from server")
        buf.extend(chunk)
    return bytes(buf)


def recv_frame(sock: socket.socket) -> bytes:
    raw_len = recv_exact(sock, 4)
    (frame_len,) = struct.unpack("!I", raw_len)
    return recv_exact(sock, frame_len)


def receive_loop(sock: socket.socket) -> None:
    try:
        while True:
            frame = recv_frame(sock)
            if frame.startswith(b"MSG:"):
                text = frame[4:].decode("utf-8", errors="replace")
                print(f"\r{text}\n> ", end="", flush=True)

            elif frame.startswith(b"FILE:"):
                meta, file_data = frame[5:].split(b"\n", 1)
                sender, filename = meta.decode("utf-8", errors="replace").split(":", 1)
                safe_name = f"recv_{os.path.basename(filename)}"
                with open(safe_name, "wb") as f:
                    f.write(file_data)
                print(
                    f"\r[File from {sender}] Saved '{safe_name}' ({len(file_data)} bytes)\n> ",
                    end="",
                    flush=True,
                )
    except (ConnectionError, OSError):
        print("\n[!] Lost connection to server.")
        os._exit(0)


def main() -> None:
    username = input("Enter username: ").strip() or "Anonymous"
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_IP, SERVER_PORT))
    send_frame(sock, f"HELLO:{username}".encode("utf-8"))

    listener = threading.Thread(target=receive_loop, args=(sock,), daemon=True)
    listener.start()

    try:
        while True:
            line = input("> ").strip()
            if not line:
                continue
            if line == "/quit":
                break
            elif line == "/list":
                send_frame(sock, b"LIST:")
            elif line.startswith("/send "):
                filepath = line[6:].strip()
                if not os.path.isfile(filepath):
                    print(f"[!] File not found: {filepath}")
                    continue
                with open(filepath, "rb") as f:
                    data = f.read()
                filename = os.path.basename(filepath)
                payload = b"FILE:" + f"{filename}\n".encode("utf-8") + data
                send_frame(sock, payload)
            else:
                send_frame(sock, f"MSG:{line}".encode("utf-8"))
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        sock.close()
        print("\nDisconnected.")


if __name__ == "__main__":
    main()