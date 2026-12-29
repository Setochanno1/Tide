"""Opt-in second layer for the wired Kone II."""
from contextlib import closing
from pathlib import Path
import hashlib
import os

SIGNATURE = '5383e8f5d85c2055557453c5df00ee452cbebb3cdc4139f2a50acbd1c05bd2e0'


def interface(node):
    return next(p for p in (node/'device').resolve().parents if (p/'bInterfaceNumber').exists())


def open_thumb(stack, mouse, Device, root=Path('/sys/class/input')):
    source = root/Path(mouse.path).name
    port = interface(source)
    if (port/'bInterfaceNumber').read_text().strip() != '00':
        raise ValueError('Mausanschluss nicht eindeutig')
    candidates = []
    matched = 0
    for node in root.glob('event*'):
        try:
            usb = interface(node)
            if usb.parent != port.parent or (usb/'bInterfaceNumber').read_text().strip() != '02':
                continue
            # HID/input/inputN is the evdev parent chain. Stay within this USB interface.
            hid = next(p for p in (node/'device').resolve().parents if p.parent == usb)
            desc = hid/'report_descriptor'
            if hashlib.sha256(desc.read_bytes()).hexdigest() != SIGNATURE:
                continue
            matched += 1
            device = stack.enter_context(closing(Device('/dev/input/'+node.name)))
            info = device.info
            if (info.bustype,info.vendor,info.product) == (3,0x10f5,0x5008) and 18 in device.capabilities().get(1,[]):
                candidates.append(device)
        except (FileNotFoundError, StopIteration):
            continue
    if len(candidates) != 1:
        raise ValueError(f'Kone II · Schnittstelle 02 · {matched} passende Eingänge, {len(candidates)} mit KEY_E. Test gestoppt.')
    thumb = candidates[0]
    for device in (mouse,thumb):
        number = os.fstat(device.fd).st_rdev
        if (root/Path(device.path).name/'dev').read_text().strip() != f'{os.major(number)}:{os.minor(number)}':
            raise ValueError('Gerät gewechselt')
    return thumb


class Layer:
    def __init__(self):
        self.down = False
        self.pressed = {}

    def route(self, code, value):
        if code == 18:
            self.down = bool(value)
            return code
        if value == 1:
            self.pressed[code] = code + (1000 if self.down else 0)
        return self.pressed.pop(code, code) if value == 0 else self.pressed.get(code, code)
