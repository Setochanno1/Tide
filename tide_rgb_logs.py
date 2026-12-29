"""Offline Linux analysis of local Swarm II logs. No device or network access."""
from pathlib import Path
import re
import sys
import gzip, zlib
from collections import Counter

HEX = re.compile(r'(?<!\w)(?:0x)?(0[de](?:[ ,:\t-]*(?:0x)?[a-f0-9]{2}){5,10})(?!\w)', re.I)
MODES = {'0e06010000ff':'M1','0e06010100ff':'M2','0e06000000ff':'M0','0e0600000000':'Ruhe'}
MODEL = re.compile(r'\b(?:kone[ _-]*(?:ii|2)(?![ _-]*air)\b|10f5.{0,20}5008\b)',re.I)

def packets(line):
    for match in HEX.finditer(line):
        data = re.sub(r'0x|[ ,:\t-]', '', match[1].lower())
        if data in MODES:
            yield MODES[data]
        elif data.startswith('0d0b') and len(data)==22:
            yield 'RGB'

def scan(paths):
    stats = Counter()
    for path in paths:
        if path.is_symlink() or not path.is_file():
            continue
        stats['Dateien'] += 1
        seq = []
        size = 0
        try:
            with path.open('rb') as raw:
                compressed = raw.read(2)==b'\x1f\x8b'
                raw.seek(0)
                with (gzip.GzipFile(fileobj=raw) if compressed else raw) as f:
                    while True:
                        block = f.readline(65536)
                        if not block:
                            break
                        size += len(block)
                        if size > 64*1024*1024:
                            stats['Gekürzt'] += 1
                            break
                        line = block.replace(b'\0',b'').decode('latin1')
                        model = MODEL.search(line)
                        if model:
                            stats['Modellzeilen'] += 1
                        for kind in packets(line):
                            stats[kind] += 1
                            if model:
                                stats['Modell + '+kind] += 1
                            if seq[-1:] != [kind]:
                                seq.append(kind)
                                seq = seq[-4:]
                                if seq == ['M1','M2','RGB','M0']:
                                    stats['Folge M1 M2 RGB M0'] += 1
        except (OSError, EOFError, zlib.error):
            stats['Lesefehler'] += 1
    return stats

def main():
    roots = ([Path(sys.argv[1])] if len(sys.argv)==2 else
             Path('/run/media').glob('*/*/Users/*/AppData/Roaming/Turtle Beach/Swarm II/Log'))
    paths = (p for root in roots for p in root.rglob('*') if p.is_relative_to(root)
             and not any(q.is_symlink() for q in p.parents))
    counts = scan(paths)
    print('Tide · lokale Logsuche · nur Muster, kein Hardwarebeleg')
    for key in sorted(set(counts)|{'Dateien','Modellzeilen','RGB','M1','M2','M0'}):
        print(key, counts[key])
    if not counts['Dateien']:
        print('Keine Dateien gefunden. Ist das Laufwerk eingehängt?')

if __name__ == '__main__':
    main()
