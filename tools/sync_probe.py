# -*- coding: utf-8 -*-
"""探针：连上手机监听端，发 Hello，然后逐次 recv 打印收到的字节数，看数据是怎么断的。"""

import socket
import struct
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 28090

sock = socket.create_connection((host, port), timeout=5)
print("connected")

name = b"Probe"
sock.sendall(struct.pack("<i", 3 + len(name)) + bytes([0x01]) + struct.pack("<H", len(name)) + name)
print("hello sent")

sock.settimeout(5)
total = 0
start = time.time()
while time.time() - start < 20:
    try:
        chunk = sock.recv(65536)
    except socket.timeout:
        print("%.1fs timeout, total=%d" % (time.time() - start, total))
        break
    if not chunk:
        print("%.1fs EOF, total=%d" % (time.time() - start, total))
        break
    total += len(chunk)
    print("%.1fs recv %d bytes, total=%d, head=%s" % (
        time.time() - start, len(chunk), total, chunk[:16].hex()))
sock.close()
