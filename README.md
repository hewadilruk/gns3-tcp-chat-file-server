# Multi-Client LAN Chat & File Transfer Server (Python Sockets + GNS3)

A multi-threaded TCP client-server application built using Python's standard socket library and deployed across a routed multi-vendor network topology in **GNS3**. The system supports concurrent client registration, real-time cross-subnet group messaging, active user discovery, and binary file transfers using custom length-prefixed framing.

---

## 1. Network Architecture & Topology

The lab spans two IPv4 subnets (`192.168.1.0/24` and `192.168.2.0/24`) interconnected by a **VyOS** Layer-3 gateway router, a **MikroTik CHR** Layer-2 bridge switch, and lightweight **Docker (`python:3.12-slim`)** end hosts.

![Network Topology](docs/topology.png)

### Addressing & Device Plan

| Node Name | Platform / Image | Interface(s) | IP Address / Mask | Network Role |
| :--- | :--- | :--- | :--- | :--- |
| **Chat-Server** | Docker (`python:3.12-slim`) | `eth0` | `192.168.1.10/24` | Multi-threaded TCP server (`0.0.0.0:5000`) |
| **R1** | VyOS Router | `eth0`<br>`eth1` | `192.168.1.1/24`<br>`192.168.2.1/24` | Inter-subnet Layer-3 gateway router |
| **Switch1** | MikroTik CHR | `ether2`, `ether3`, `ether4` | Layer-2 `bridge1` | Ethernet switching across `192.168.2.0/24` |
| **Client-1** | Docker (`python:3.12-slim`) | `eth0` | `192.168.2.10/24` | Interactive TCP client (`Alice`) |
| **Client-2** | Docker (`python:3.12-slim`) | `eth0` | `192.168.2.20/24` | Interactive TCP client (`Bob`) |

---

## 2. Application Protocol & Socket Design

Because TCP is a byte-stream protocol without native message boundaries, both `server.py` and `client.py` implement a custom framing layer on top of `SOCK_STREAM`:

* **Length-Prefixed Framing (`!I`):** Every transmission is prefixed with a 4-byte unsigned big-endian integer (`struct.pack("!I", len(payload))`) specifying the exact payload length, paired with a `recv_exact()` loop to prevent partial reads or message coalescing.
* **Control & Data Headers:**
  * `HELLO:<username>` — Registers a client session upon TCP handshake completion.
  * `MSG:<text>` — Broadcasts UTF-8 chat messages to all other connected peers.
  * `LIST:` — Queries the server for currently active usernames.
  * `FILE:<filename>\n<raw_bytes>` — Streams arbitrary binary files (up to 50 MB) across subnets and saves them locally as `recv_<filename>`.
* **Thread-Safe Concurrency:** `server.py` spawns a daemon `threading.Thread` per accepted connection and synchronizes shared client state using `threading.Lock()` so abrupt client disconnects (`ConnectionError` / `OSError`) clean up cleanly without disrupting active peers.

---

## 3. Setup & Execution

### A. Build the Lightweight Docker Host Image
```bash
docker build -t py-host - << 'EOF'
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2 iputils-ping \
    && rm -rf /var/lib/apt/lists/*
EOF
```

### B. Configure Network Infrastructure
1. **VyOS (`R1`):** Assign `192.168.1.1/24` to `eth0` and `192.168.2.1/24` to `eth1`, then `commit` and `save`.
2. **MikroTik CHR (`Switch1`):** Create `bridge1` and attach `ether2`, `ether3`, and `ether4` to bridge `R1`, `Client-1`, and `Client-2`.
3. **Docker Hosts:** Configure static IPv4 addresses on `eth0` and set the default route to `192.168.1.1` (server) or `192.168.2.1` (clients).

### C. Run the Socket Services
1. **Start the server on `Chat-Server` (`192.168.1.10`):**
   ```bash
   python3 server.py
   ```
2. **Start clients on `Client-1` and `Client-2`:**
   ```bash
   python3 client.py
   ```
3. **Supported Client Commands:**
   * Type any text and press **Enter** to broadcast a message.
   * `/list` — Display currently connected users.
   * `/send <filepath>` — Transfer a text or binary file to connected peers.
   * `/quit` — Close the TCP session gracefully.

---

## 4. Validation & Test Report

End-to-end testing was conducted in GNS3 covering multi-client registration, cross-subnet broadcast messaging, multi-segment binary file transfers, and abrupt session termination handling.

* **Full Test Execution & Screenshot Report:** [View Test Report (PDF)](docs/test_report.pdf)