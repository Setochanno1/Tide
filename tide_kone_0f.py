"""Experimental Kone II GET_FEATURE test for Linux x86_64. No SET requests."""
import json
import errno
import fcntl
import hashlib
import os
from pathlib import Path
import platform
from contextlib import ExitStack

SIGNATURE = '895afdee3e56bfde6ac3d7bf9376398d78503d29c700a2cb48735eb2cb500697'
# From the interface 03 descriptor, including the report ID.
LENGTH = {15: 6}


SIGNALS = {'02':'5383e8f5d85c2055557453c5df00ee452cbebb3cdc4139f2a50acbd1c05bd2e0','03':SIGNATURE}

def find_device(interface,root=Path('/sys/class/hidraw')):
    matches = []
    for node in root.glob('hidraw*'):
        dev = node/'device'
        try:
            if 'HID_ID=0003:000010F5:00005008' not in (dev/'uevent').read_text().upper().splitlines():
                continue
            if (dev.resolve().parent/'bInterfaceNumber').read_text().strip() != interface:
                continue
            if hashlib.sha256((dev/'report_descriptor').read_bytes()).hexdigest() != SIGNALS[interface]:
                continue
            matches.append((Path('/dev')/node.name, (node/'dev').read_text().strip(), dev.resolve().parent.parent))
        except OSError:
            continue
    if len(matches) != 1:
        raise ValueError(f'{len(matches)} passende Schnittstellen gefunden. Genau eine Kone II mit bekannter Schnittstelle {interface} erforderlich.')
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


def verified(stack, interface):
    path, number, parent = find_device(interface)
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    stack.callback(os.close, fd)
    dev = os.fstat(fd).st_rdev
    if number != f'{os.major(dev)}:{os.minor(dev)}' or find_device(interface) != (path, number, parent):
        raise ValueError('Gerät gewechselt')
    return fd, parent


def main():
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('Linux x86_64 erforderlich')
    with ExitStack() as stack:
        fd, _ = verified(stack,'03')
        print('Kone II · nur GET_FEATURE · keine Änderungen')
        print(describe(get_feature(fd,15)))


def describe(answer):
    if 'error' in answer:
        return '0F · nicht auswertbar · '+answer['error']
    data=bytes.fromhex(answer['hex'])
    if len(data)!=6 or data[:2]!=bytes([15,6]):
        return '0F · unerwartetes Format'
    return f'0F · Byte 3 = {data[3]:02X} · FF-Vergleich ' + ('trifft zu' if data[3]==255 else 'trifft nicht zu')


if __name__ == '__main__':
    try:
        main()
    except (ValueError,OSError) as exc:
        raise SystemExit(str(exc))
