"""Linux x86_64 ABI test over anonymous pipes. Never opens a device."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from rgb_sequence import OPEN, AFTER_READ, EXIT
from kone_rgb import encode

ROOT = Path(__file__).resolve().parent


def request(data, read=False):
    return struct.pack('=I',(0xc0004807 if read else 0xc0004806) | len(data)<<16)+data


def verify(peer, frames):
    stream = bytearray()
    expected = bytearray()
    for data in (OPEN, AFTER_READ, *frames, EXIT):
        stream.extend(request(data))
        expected.extend(data)
        if data != EXIT:
            stream.extend(request(bytes([4,0,0,0]),True))
            expected.extend(bytes([4,1,0,0]))
    result = subprocess.run([peer],input=stream,capture_output=True,timeout=5)
    if result.returncode or result.stdout != expected:
        raise ValueError(f'Prüfprogramm lehnt die Anfrage ab ({result.returncode})')


def check():
    profiles = json.loads((ROOT/'colors.example.json').read_text())
    with tempfile.TemporaryDirectory() as tmp:
        peer = Path(tmp)/'peer'
        subprocess.run(['cc','-std=c11','-Wall','-Werror',str(ROOT/'rgb_fixture.c'),'-o',str(peer)],check=True)
        for colors in profiles:
            verify(peer,[encode(colors)])
        verify(peer,[encode(colors) for colors in profiles])
        for bad in (bytes(11),bytes([13,11])+bytes(8),bytes(69),bytes([4,0,0,0]),bytes(101)):
            try:
                verify(peer,[bad])
            except ValueError:
                continue
            raise AssertionError('Ungültiger Report akzeptiert')
    print(f'{len(profiles)} Profile einzeln und zusammen geprüft, 5 ungültige Pakete abgelehnt. Kein USB-Zugriff.')


if __name__=='__main__':
    check()
