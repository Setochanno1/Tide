"""Passive Linux test for the wired Kone II. No output or feature requests."""
from pathlib import Path
from models import KONE
import os, hashlib


SIGNATURES = {
    '00': '5a65c39f0c570e6d91ccc420889e69182d58af3403bf869dcdf8b112159de46f',
    '02': '5383e8f5d85c2055557453c5df00ee452cbebb3cdc4139f2a50acbd1c05bd2e0',
}


def discover():
    found = {}
    for path in Path('/sys/class/hidraw').glob('hidraw*'):
        dev = path/'device'
        try:
            if 'HID_ID=0003:000010F5:00005008' not in (dev/'uevent').read_text().upper().splitlines():
                continue
            iface = (dev.resolve().parent/'bInterfaceNumber').read_text().strip()
            if hashlib.sha256((dev/'report_descriptor').read_bytes()).hexdigest() != SIGNATURES.get(iface):
                continue
            if iface in found:
                raise ValueError("Bitte nur eine Kone II anschließen.")
            found[iface] = Path('/dev')/path.name
        except OSError:
            continue
    return found


def vendor_data(iface, data):
    if iface == '00' and len(data) == 12:
        return data[7:]
    if iface == '02' and len(data) == 8 and data[0] == 3:
        return data[1:]



def status_code(packet):
    data = vendor_data('02',packet)
    if data and data[:2] == b'\x00\xb0' and data[3:] == bytes(4):
        return data[2]


def open_status():
    path = discover().get('02')
    if not path:
        raise ValueError('Keine passende Kone II erkannt.')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        if discover().get('02') != path:
            raise ValueError('Gerät gewechselt.')
        return fd
    except Exception:
        os.close(fd)
        raise
