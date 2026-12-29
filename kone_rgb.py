"""Kone II wired (10f5:5008), feature report encoder. No device I/O."""
import re

REPORT_ID = 0x0D
SIZE = 11


def encode(colors):
    """Three final sRGB values, already adjusted for brightness by the caller."""
    if len(colors) != 3 or not all(isinstance(s,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',s) for s in colors):
        raise ValueError('Drei Farben im Format #RRGGBB erforderlich')
    return bytes([REPORT_ID, SIZE]) + b''.join(bytes.fromhex(c[1:]) for c in colors)


def from_panel(panel):
    return encode([panel.preview(i).name() for i in range(3)])
