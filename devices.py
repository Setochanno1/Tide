"""Read-only hardware inventory and relative motion. No HID writes."""
from pathlib import Path
import math
import struct
import subprocess

from models import MODELS, KONE
EVENT = struct.Struct('@llHHi')


def inventory(root=Path('/sys/class/hidraw')):
    result = {key: {} for key in MODELS}
    for path in sorted(root.glob('hidraw*')):
        try:
            dev = path/'device'
            fields = dict(line.split('=',1) for line in (dev/'uevent').read_text().splitlines() if '=' in line)
            bus, vid, pid = (int(x,16) for x in fields['HID_ID'].split(':'))
            key = f'{vid:04x}:{pid:04x}'
            if bus == 3 and key in MODELS:
                result[key][path.name] = None
                result[key][path.name] = (dev/'report_descriptor').read_bytes().hex(' ')
        except (OSError, KeyError, ValueError):
            continue
    return result


def mouse_node(root=Path('/sys/class/input')):
    for path in root.glob('event*'):
        dev = path/'device'
        try:
            if [(dev/'id'/k).read_text().strip().lower() for k in ('vendor','product')] != KONE.usb_id.split(':'):
                continue
            if int((dev/'capabilities/rel').read_text().split()[-1],16) & 3 == 3:
                return Path('/dev/input')/path.name
        except (OSError, ValueError, IndexError):
            continue


def movement(data):
    x = y = 0
    for _, _, kind, code, value in EVENT.iter_unpack(data):
        if kind == 2:
            if code == 0:
                x += value
            elif code == 1:
                y += value
    return x,y


def dpi(x,y,cm):
    return round(math.hypot(x,y)*2.54/cm)


def kwin_speed(value=None):
    """Match the current KWin object to the verified relative pointer node."""
    node = mouse_node()
    if not node:
        raise RuntimeError('Keine Kone II mit X/Y-Achsen erkannt.')
    args = ['busctl','--user','--timeout=2s']
    obj = ['org.kde.KWin','/org/kde/KWin/InputDevice/'+node.name,'org.kde.KWin.InputDevice']
    def run(op,*tail):
        p = subprocess.run(args+[op]+obj+list(tail),capture_output=True,text=True,timeout=3)
        if p.returncode:
            raise RuntimeError(p.stderr.strip()[:170])
        return p.stdout.split()
    for prop, expected in [('vendor',KONE.vendor),('product',KONE.product)]:
        if int(run('get-property',prop)[-1]) != expected:
            raise RuntimeError('KWin meldet ein anderes Gerät.')
    name = 'pointerAcceleration'
    if value is not None:
        if not -1 <= value <= 1:
            raise ValueError('Ungültiger Wert')
        run('set-property',name,'d',str(value))
    return float(run('get-property',name)[-1])


class MotionRate:
    """Median spacing of Linux movement reports, not a sensor setting."""
    def __init__(self):
        self.last=None
        self.intervals=[]
        self.moved=False

    def feed(self,data):
        for sec,us,kind,code,value in EVENT.iter_unpack(data):
            if kind==2 and code in (0,1) and value:
                self.moved=True
            if kind==0 and code==3:
                self.last=None
                self.moved=False
            if kind==0 and code==0 and self.moved:
                now=sec*1000000+us
                if self.last is not None and 0<now-self.last<=20000 and len(self.intervals)<50000:
                    self.intervals.append(now-self.last)
                self.last=now
                self.moved=False

    def hz(self):
        from statistics import median
        return round(1000000/median(self.intervals)) if len(self.intervals)>=40 else None
