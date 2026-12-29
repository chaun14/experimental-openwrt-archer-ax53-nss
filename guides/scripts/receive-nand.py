#!/usr/bin/env python3
"""Receive a data-only AX53 EU v1 NAND backup from U-Boot on an isolated LAN."""

import argparse
import hashlib
import ipaddress
import os
from pathlib import Path
import socket
import struct
import sys
import time
import zlib

SIZE = 16 * 1024 * 1024
NAMES = tuple(f"nand{i}.bin" for i in range(8))
FULL = "AX53-NAND-128MiB.bin"
ART = slice(0x4C0000, 0x5C0000)
REPO = Path(__file__).resolve().parents[2]


def request(packet, name):
    """Accept only a binary TFTP write for the next expected chunk."""
    if not packet.startswith(b"\0\2") or not packet.endswith(b"\0"):
        return None
    fields = packet[2:-1].lower().split(b"\0")
    if fields[:2] != [name.encode(), b"octet"] or len(fields) % 2:
        return None
    options = dict(zip(fields[2::2], fields[3::2]))
    value = options.get(b"blksize", b"")
    if value.isdigit() and len(value) <= 5 and 512 <= int(value) <= 65464:
        size = min(1468, int(value))
        return size, b"\0\6blksize\0" + str(size).encode() + b"\0"
    return 512, struct.pack("!HH", 4, 0)


def receive(listener, router, name):
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        listener.settimeout(max(0.1, deadline - time.monotonic()))
        packet, peer = listener.recvfrom(65535)
        if peer[0] == router:
            params = request(packet, name)
            if params:
                break
    else:
        raise TimeoutError(f"No valid upload for {name}")

    size, reply = params
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as data:
        data.bind((listener.getsockname()[0], 0))
        data.connect(peer)
        data.settimeout(1)
        buf = bytearray()
        block = 1
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            data.send(reply)
            try:
                packet = data.recv(65535)
            except socket.timeout:
                continue
            if packet.startswith(b"\0\5"):
                raise ValueError(f"TFTP client aborted {name}")
            if packet[:4] != struct.pack("!HH", 3, block):
                continue
            chunk = packet[4:]
            if len(chunk) > size or len(buf) + len(chunk) > SIZE:
                raise ValueError(f"Oversized transfer for {name}")
            buf.extend(chunk)
            reply = struct.pack("!HH", 4, block)
            block += 1
            if len(chunk) == size:
                continue
            if len(buf) != SIZE:
                raise ValueError(f"Incomplete transfer for {name}")
            data.send(reply)
            # Re-acknowledge a repeated last block if the final ACK was lost.
            end = time.monotonic() + 2
            while time.monotonic() < end:
                try:
                    if data.recv(65535) == packet:
                        data.send(reply)
                except socket.timeout:
                    pass
            return buf
        raise TimeoutError(f"Transfer timed out for {name}")


def save_chunk(folder, name, buf, expected):
    if len(buf) != SIZE or f"{zlib.crc32(buf):08x}" != expected.strip().lower():
        raise ValueError(f"Size or CRC32 mismatch for {name}")
    with (folder / name).open("xb") as out:
        out.write(buf)
    return hashlib.sha256(buf).hexdigest()


def assemble(folder, hashes):
    """Verify saved chunks in address order before publishing the local dump."""
    partial = folder / (FULL + ".partial")
    digest = hashlib.sha256()
    with partial.open("xb") as out:
        for name in NAMES:
            part = (folder / name).read_bytes()
            if len(part) != SIZE or hashlib.sha256(part).hexdigest() != hashes[name]:
                raise ValueError(f"Chunk changed on disk: {name}")
            if name == NAMES[0]:
                art = part[ART]
            digest.update(part)
            out.write(part)
    with partial.open("rb") as src:
        check = hashlib.sha256()
        for block in iter(lambda: src.read(1024 * 1024), b""):
            check.update(block)
    if check.digest() != digest.digest():
        raise ValueError("Assembled image failed readback")
    # The directory is private and created exclusively for this run.
    full = folder / FULL
    if full.exists() or full.is_symlink():
        raise FileExistsError(full)
    partial.rename(full)
    with (folder / "ART.bin").open("xb") as out:
        out.write(art)
    sums = {**hashes, FULL: digest.hexdigest(), "ART.bin": hashlib.sha256(art).hexdigest()}
    with (folder / "SHA256SUMS").open("x", encoding="ascii", newline="\n") as out:
        for name, value in sums.items():
            out.write(f"{value}  {name}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, type=ipaddress.IPv4Address,
                        help="IPv4 address of the wired PC")
    parser.add_argument("--router", required=True, type=ipaddress.IPv4Address,
                        help="IPv4 address configured in U-Boot")
    parser.add_argument("--output", required=True, type=Path,
                        help="New private directory outside the repository")
    args = parser.parse_args()
    if args.host == args.router or any(ip.is_unspecified or ip.is_multicast
                                      for ip in (args.host, args.router)):
        parser.error("Choose two distinct unicast IPv4 addresses")
    folder = args.output.resolve()
    if folder == REPO or REPO in folder.parents:
        parser.error("Keep backups outside the source tree")
    os.umask(0o077)
    hashes = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
        listener.bind((str(args.host), 69))
        folder.mkdir(mode=0o700, exist_ok=False)
        print("AX53 EU v1 only. Stop on any bad block, skipped block or read error.")
        print("Run each line separately. Confirm 16777216 bytes read before tftpput.")
        for i, name in enumerate(NAMES):
            print(f"\nnand read 0x44000000 {i * SIZE:#x} {SIZE:#x}")
            print(f"crc32 0x44000000 {SIZE:#x}")
            print(f"tftpput 0x44000000 {SIZE:#x} {args.host}:{name}", flush=True)
            buf = receive(listener, str(args.router), name)
            expected = input(f"{name} - enter U-Boot CRC32 (8 hex digits): ")
            hashes[name] = save_chunk(folder, name, buf, expected)
            print(f"{name} verified")
    assemble(folder, hashes)
    print(f"Backup complete. Keep {folder} private and verify SHA256SUMS.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, KeyboardInterrupt) as exc:
        sys.exit(f"Backup stopped: {exc}. Do not use partial output.")
