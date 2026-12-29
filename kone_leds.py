"""Read-only inventory of Linux multicolor LED class devices on a wired Kone II."""
from pathlib import Path
import os


def inspect_leds(root=Path('/sys')):
    devices = set()
    errors = 0
    bus = root/'bus/usb/devices'
    if not bus.is_dir():
        return 'USB-Gerätebaum nicht verfügbar'
    for port in bus.iterdir():
        try:
            if (port/'idVendor').read_text().strip().lower() == '10f5' and (port/'idProduct').read_text().strip().lower() == '5008':
                devices.add(port.resolve(strict=True))
        except FileNotFoundError:
            continue
        except OSError:
            errors += 1
    if not devices:
        return 'Keine Kone II (10f5:5008) gefunden' + (' · Zugriff eingeschränkt' if errors else '')
    if len(devices) != 1:
        return 'Mehrere Kone II angeschlossen · Zuordnung unklar'
    port = devices.pop()
    found = []
    leds = root/'class/leds'
    if not leds.is_dir():
        return 'Kone II erkannt · Linux-LED-Klasse nicht verfügbar'
    for led in sorted(leds.iterdir()):
        try:
            if port not in led.resolve(strict=True).parents or not (led/'multi_index').exists():
                continue
            channels = (led/'multi_index').read_text().split()
            if not {'red','green','blue'} <= set(channels):
                continue
            path = led/'multi_intensity'
            values = list(map(int,path.read_text().split()))
            maximum = int((led/'max_brightness').read_text())
            if len(values) != len(channels) or maximum <= 0 or not all(0 <= v <= maximum for v in values):
                raise ValueError()
            access = 'Schreibrecht vorhanden' if os.access(path,os.W_OK) else 'nur lesbar'
            rgb = '/'.join(str(values[channels.index(c)]) for c in ('red','green','blue'))
            found.append(f'RGB {rgb} (max. {maximum}) · {access}')
        except (ValueError,OSError):
            errors += 1
    result = ' · '.join(found) or 'Kone II erkannt · kein Linux-RGB-Regler gefunden'
    return result + (' · Prüfung unvollständig' if errors else '')
