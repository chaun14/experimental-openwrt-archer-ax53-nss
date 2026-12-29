#!/usr/bin/env python3
"""Check an AX53 EU v1 stock backup locally. Emit one device-specific digest."""
import argparse
from functools import reduce
from hashlib import sha256
from operator import xor
from pathlib import Path
import struct
import zlib

PEB = 131072


def require(ok, message):
    if not ok:
        raise ValueError(message)


def crc(data):
    return zlib.crc32(data) ^ 0xffffffff


def number(data, pos):
    return int.from_bytes(data[pos:pos+4], 'big')


def check_slot(data):
    tables = {}
    kernel = {}
    root = False
    for start in range(0, len(data), PEB):
        block = data[start:start+PEB]
        if block == b'\xff' * PEB:
            continue
        ec, vid, payload = block[:64], block[2048:2112], block[4096:]
        require(ec[:5] == b'UBI#\x01' and crc(ec[:60]) == number(ec, 60), 'Bad UBI EC header')
        require((number(ec, 16), number(ec, 20)) == (2048, 4096), 'Wrong UBI offsets')
        if vid == b'\xff' * 64:
            continue
        require(vid[:5] == b'UBI!\x01' and crc(vid[:60]) == number(vid, 60), 'Bad UBI VID header')
        volume, leb = number(vid, 8), number(vid, 12)
        if volume == 0x7fffefff:
            require(leb in (0, 1) and leb not in tables, 'Ambiguous layout volume')
            tables[leb] = payload[:128*172]
        elif volume == 0:
            length = number(vid, 20)
            require(vid[5] == 2, 'Expected a static TP-Link kernel. Check for an existing OpenWrt installation.')
            require(leb not in kernel and 0 < length <= len(payload)
                    and crc(payload[:length]) == number(vid, 32), 'Bad static OEM kernel')
            kernel[leb] = payload[:length]
        elif volume == 1:
            require(vid[5] == 1, 'Expected dynamic OEM filesystem')
            if leb == 0:
                require(not root and payload.startswith(b'\x31\x18\x10\x06'), 'Expected OEM UBIFS')
                root = True
        else:
            raise ValueError('Unexpected volume in stock slot')
    require(len(tables) == 2 and tables[0] == tables[1], 'UBI tables differ')
    volumes = {}
    for i in range(128):
        r = tables[0][172*i:172*(i+1)]
        require(crc(r[:168]) == number(r, 168) and not r[13], 'Bad or updating volume table')
        if number(r, 0):
            volumes[i] = (r[12], r[16:16+int.from_bytes(r[14:16], 'big')])
    require(volumes == {0: (2, b'kernel'), 1: (1, b'ubi_rootfs')} and root,
            'Expected the original two TP-Link volumes')
    require(sorted(kernel) == list(range(len(kernel))), 'Incomplete OEM kernel')
    fit = b''.join(kernel[i] for i in sorted(kernel))
    require(fit[:4] == b'\xd0\x0d\xfe\xed' and number(fit, 4) == len(fit)
            and b'config@mp02.1\0' in fit and b'ARM OpenWrt Linux-4.4.' in fit,
            'Unsupported stock FIT')


def receipt(data):
    require(len(data) == 128 << 20, 'Expected 128 MiB of data pages without OOB')
    env = data[0x300000:0x340000]
    require(zlib.crc32(env[4:]) == int.from_bytes(env[:4], 'little'), 'Bad U-Boot environment CRC')
    entries = env[4:].split(b'\0\0')[0].split(b'\0')
    require(b'baudrate=115200' in entries and not any(
        item.startswith((b'tp_boot_idx=', b'bootcmd=', b'bootargs=', b'fsbootargs='))
        for item in entries), 'Verify boot selection. Only the tested default environment is supported.')
    for start in [0x640000, 0x3040000]:
        check_slot(data[start:start+0x2a00000])
    for offset in [0x1000, 0x26800]:
        radio = data[0x4c0000+offset:0x4c0000+offset+0x20000]
        require(radio[:4] == bytes.fromhex('01000404') and
                reduce(xor, struct.unpack('<65536H', radio)) == 0xffff, 'Invalid radio calibration')
    lines = ''.join(f'{sha256(data[a:b]).hexdigest()}  /dev/mtd{i}\n' for i, a, b in
                    [(7, 0x300000, 0x380000), (9, 0x4c0000, 0x5c0000), (11, 0x640000, 0x3040000)])
    return sha256(lines.encode()).hexdigest() + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup_directory', type=Path)
    parser.add_argument('output', type=Path, help='New private path for ax53-stock.sha256')
    args = parser.parse_args()
    file = args.backup_directory / 'AX53-NAND-128MiB.bin'
    data = file.read_bytes()
    checksums = (file.parent/'SHA256SUMS').read_text().splitlines()
    require(f'{sha256(data).hexdigest()}  {file.name}' in checksums, 'Backup checksum mismatch')
    result = receipt(data)
    with args.output.open('xb') as f:
        f.write(result.encode())
    print('Both OEM slots, environment and ART verified offline. Keep the receipt private.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit('Stop: ' + str(exc))
