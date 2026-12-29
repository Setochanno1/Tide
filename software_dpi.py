"""Optional Linux pointer scaling. Never opens hidraw or modifies hardware."""
import os
from thumb import Layer, open_thumb
import json
from actions import Playback
import select
import sys
import time
from contextlib import closing, ExitStack
from devices import mouse_node


def wait_release(thumb, timeout=6):
    deadline = time.monotonic() + timeout
    previous = None
    while True:
        active = set(thumb.active_keys())
        if not active:
            return True
        state = 'wait-e' if 18 in active else 'wait-other'
        if state != previous:
            print(state, flush=True)
            previous = state
        if time.monotonic() >= deadline:
            key = 'Maus-E' if 18 in active else 'Andere Taste der Kone II (kein E)'
            raise ValueError(f'Start abgebrochen · {key} weiterhin aktiv')
        if select.select([0],[],[],.05)[0]:
            data = os.read(0,128)
            if not data or b'x' in data:
                return False


class Scale:
    def __init__(self, base, target):
        if not (1 <= base <= 50000 and 50 <= target <= 26000):
            raise ValueError('Ungültiger DPI-Wert')
        self.base, self.target = base, target
        self.rest = [0, 0]

    def move(self, axis, delta):
        total = self.rest[axis] + delta*self.target
        amount = (total+self.base//2)//self.base
        self.rest[axis] = total - amount*self.base
        return amount


def forward(evt, ui, scale):
    if evt.type == 0:
        if evt.code == 3:
            raise OSError('Eingabeverlust')
        if evt.code == 0:
            ui.syn()
    elif evt.type == 2:
        n = scale.move(evt.code, evt.value) if evt.code in (0,1) else evt.value
        if n:
            ui.write(2, evt.code, n)
    elif evt.type == 1 and 272 <= evt.code <= 276:
        ui.write(1, evt.code, evt.value)


def run(base, seconds, index, *targets, actions=None, bases=(), mask=63):
    from evdev import InputDevice, UInput
    playback = Playback(actions or {})
    scales = [Scale(base,n) for n in targets]
    scale = scales[index]
    def action(msg, button):
        nonlocal index, scale
        if msg in ('next','prev'):
            from stages import next_slot
            index = next_slot(index,1 if msg == "next" else -1,mask)
            scale = scales[index]
            print(f'level {index} {button}',flush=True)
        else:
            print(msg,flush=True)

    path = mouse_node()
    if not path:
        raise ValueError('Kone II nicht gefunden')
    with closing(InputDevice(str(path))) as dev:
        caps = dev.capabilities()
        buttons = caps.get(1,[])
        axes = caps.get(2,[])
        if ((dev.info.bustype,dev.info.vendor,dev.info.product) != (3,0x10f5,0x5008)
                or set(buttons) != set(range(272,277)) or not {0,1} <= set(axes)
                or not set(axes) <= {0,1,6,8,11,12}):
            raise ValueError('Unerwartete Maus-Schnittstelle')
        with ExitStack() as stack:
            thumb = open_thumb(stack,dev,InputDevice) if 18 in playback.actions else None
            layer = Layer()
            ui = stack.enter_context(closing(UInput({1:buttons,2:axes},name='Tide Kone II Software DPI')))
            keys = {k for a in playback.actions.values() if isinstance(a,list) for seq,_ in a for k in seq}
            keyboard = None
            if keys:
                # Include letter capabilities so desktop input stacks recognise a keyboard.
                keyboard = stack.enter_context(closing(UInput({1:sorted(keys | set(range(1,59)))},name='Tide Makros')))
            passthrough = None
            if thumb:
                passthrough = stack.enter_context(closing(UInput({1:thumb.capabilities()[1]},name='Tide Kone II Zusatz')))
            time.sleep(.5)
            if thumb:
                # Let the desktop receive any outstanding releases before EVIOCGRAB.
                if not wait_release(thumb):
                    return
                while thumb.read_one() is not None:
                    pass
                thumb.grab()
                stack.callback(thumb.ungrab)
                if set(thumb.active_keys()):
                    raise ValueError('Tastendruck beim Umschalten · Start abgebrochen')
            if set(dev.active_keys()):
                raise ValueError('Maustasten loslassen und erneut starten')
            while dev.read_one() is not None:
                pass
            dev.grab()
            try:
                print('ready',flush=True)
                start = pulse = time.monotonic()
                held = set()
                while True:
                    now = time.monotonic()
                    if now-pulse > 3:
                        return
                    if seconds and now-start >= seconds:
                        print('tested',flush=True)
                        return
                    wait = max(0,min(.1,playback.due-now)) if playback.pending else .1
                    ready = select.select([dev.fd,0]+([thumb.fd] if thumb else []),[],[],wait)[0]
                    if 0 in ready:
                        msg = os.read(0,128)
                        if not msg or b'x' in msg:
                            return
                        for value in msg:
                            if 128 <= value <= 131:
                                slot = value - 128
                                if slot >= len(bases):
                                    raise ValueError('Hardwarestufe ohne Messwert')
                                scales = [Scale(bases[slot], target) for target in targets]
                                scale = scales[index]
                            elif 49 <= value <= 54:
                                index = value-49
                                scale = scales[index]
                        pulse = time.monotonic()
                    events = [(False,e) for e in dev.read()] if dev.fd in ready else []
                    if thumb and thumb.fd in ready:
                        events.extend((True,e) for e in thumb.read())
                        events.sort(key=lambda pair: (pair[1].sec,pair[1].usec))
                    for auxiliary,evt in events:
                        if auxiliary:
                            e = evt
                            if e.type == 0 and e.code == 3:
                                raise OSError('Eingabeverlust')
                            if e.type != 1 or e.value == 2:
                                continue
                            if e.code != 18:
                                passthrough.write(1,e.code,e.value)
                                passthrough.syn()
                            elif playback.actions[18] == 'toggle':
                                if e.value == 1:
                                    layer.down = not layer.down
                                    print('toggle-on' if layer.down else 'toggle-off',flush=True)
                            elif playback.actions[18] == 'layer':
                                layer.route(18,e.value)
                                print('shift-on' if layer.down else 'shift-off',flush=True)
                            elif playback.actions[18] != 'off':
                                playback.button(18,e.value,time.monotonic(),lambda msg:action(msg,18))
                        else:
                            if evt.type == 1:
                                (held.add if evt.value else held.discard)(evt.code)
                                if {273,274,275} <= held:
                                    return
                                routed = layer.route(evt.code,evt.value)
                                if evt.value == 0 and routed in (1274,1275,1276):
                                    print('shift-click',flush=True)
                                if playback.button(routed,evt.value,time.monotonic(),lambda msg:action(msg,evt.code)):
                                    continue
                            forward(evt,ui,scale)
                    playback.tick(time.monotonic(),keyboard)
            finally:
                dev.ungrab()


if __name__ == '__main__':
    try:
        config = json.loads(sys.stdin.buffer.raw.readline(32768))
        run(*map(int,sys.argv[3:]),mask=int(sys.argv[2]),actions=config,bases=json.loads(sys.argv[1]))
    except ImportError:
        sys.exit('Python-Modul evdev fehlt. Unter CachyOS Paket python-evdev installieren.')
    except (ValueError,OSError) as exc:
        sys.exit(str(exc))
