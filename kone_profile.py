"""Experimental Kone II GET_FEATURE test for Linux x86_64. No SET requests."""
import json
import errno
import fcntl
import hashlib
import os
from pathlib import Path
import platform

SIGNATURE = '895afdee3e56bfde6ac3d7bf9376398d78503d29c700a2cb48735eb2cb500697'
# From the interface 03 descriptor, including the report ID.
LENGTH = {5: 4, 6: 69}


def find_device(root=Path('/sys/class/hidraw')):
    matches = []
    for node in root.glob('hidraw*'):
        dev = node/'device'
        try:
            if 'HID_ID=0003:000010F5:00005008' not in (dev/'uevent').read_text().upper().splitlines():
                continue
            if (dev.resolve().parent/'bInterfaceNumber').read_text().strip() != '03':
                continue
            if hashlib.sha256((dev/'report_descriptor').read_bytes()).hexdigest() != SIGNATURE:
                continue
            matches.append((Path('/dev')/node.name, (node/'dev').read_text().strip()))
        except OSError:
            continue
    if len(matches) != 1:
        raise ValueError(f'{len(matches)} passende Schnittstellen gefunden. Genau eine Kone II mit bekannter Schnittstelle 03 erforderlich.')
    return matches[0]


def get_feature(fd, rid):
    size = LENGTH[rid]
    buf = bytearray(size)
    buf[0] = rid
    # Linux x86-64 HIDIOCGFEATURE(size), linux/hidraw.h
    request = 0xc0004807 | (size << 16)
    try:
        n = fcntl.ioctl(fd, request, buf, True)
    except OSError as exc:
        if exc.errno not in (errno.EPIPE, errno.EIO, errno.EINVAL, errno.ENOTTY):
            raise
        return {'error': errno.errorcode[exc.errno]}
    if n != size or buf[0] != rid:
        return {'error': 'unexpected_response', 'length': n}
    return {'hex': buf.hex(' '), 'empty_payload': not any(buf[1:])}


def decode(data):
    if len(data) != 69 or data[:2] != bytes([6,69]):
        raise ValueError('Unerwartetes Reportformat')
    if sum(data[:-2]) != int.from_bytes(data[-2:], 'little'):
        raise ValueError('Prüfsumme weicht ab')
    if data[6] >= 5:
        raise ValueError('Unbekannter Stufenindex')
    tables = [[int.from_bytes(data[i:i+2], 'little') for i in range(base,base+10,2)]
              for base in (7,17)]
    return data[6]+1, tables


def inspect_report(data):
    stage, tables = decode(data)
    # Three repeating five-byte blocks. RGB order is a hypothesis.
    colors = ['#'+data[i:i+3].hex() for i in (38,43,48)]
    return dict(stage=stage,tables=tables,colors=colors,report=data.hex())


def snapshot():
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('Linux x86_64 erforderlich')
    path, number = find_device()
    with path.open('rb', buffering=0) as device:
        fd = device.fileno()
        devnum = os.fstat(fd).st_rdev
        if number != f'{os.major(devnum)}:{os.minor(devnum)}' or find_device() != (path, number):
            raise ValueError('Gerät gewechselt')
        result = get_feature(fd,6)
    if 'error' in result:
        raise ValueError(result['error'])
    return inspect_report(bytes.fromhex(result['hex']))


if __name__ == '__main__':
    try:
        print(json.dumps(snapshot()))
    except (ValueError,OSError) as exc:
        print(json.dumps({'error':str(exc)}))
