"""Offline inspection of Linux usbmon 1u text. Never opens a USB device."""
import argparse
from pathlib import Path
from collections import Counter
from rgb_sequence import OPEN, AFTER_READ, EXIT

def inspect(lines, bus, address):
    pending = {}
    counts = Counter()
    verified = False
    state = 0
    for line in lines:
        fields = line.split()
        if len(fields)<5 or fields[2] not in ('S','C','E'):
            continue
        tag, _, event, endpoint = fields[:4]
        if endpoint not in (f'Ci:{bus}:{address:03}:0',f'Co:{bus}:{address:03}:0'):
            continue
        try:
            if event=='S':
                if fields[4]!='s':
                    raise ValueError()
                setup = tuple(int(v,16) for v in fields[5:10])
                if len(setup)!=5:
                    raise ValueError()
                if setup[:4]==(128,6,256,0) and endpoint.startswith('Ci'):
                    verified=False
                    state=0
                    pending.clear()
                    if setup[4]>=18:
                        pending[tag]=('descriptor',18)
                elif verified and endpoint.startswith('Co') and setup[:2]==(33,9) and setup[3]==3 and setup[2]>>8==3:
                    if pending or int(fields[10])!=setup[4]:
                        raise ValueError()
                    rid=setup[2]&255
                    kind='other'
                    if rid in (13,14):
                        if fields[11]!='=':
                            raise ValueError()
                        data=bytes.fromhex(''.join(fields[12:]))
                        if len(data)!=setup[4] or data[0]!=rid:
                            raise ValueError()
                        kind={OPEN:'M1',AFTER_READ:'M2',EXIT:'M0'}.get(data,'unknown')
                        if len(data)==11 and data[:2]==bytes([13,11]):
                            kind='RGB'
                    pending[tag]=(kind,setup[4])
                continue
            if tag not in pending:
                continue
            kind,size=pending.pop(tag)
            if event!='C' or int(fields[4]) or int(fields[5])!=size:
                counts['Fehler']+=1
                state=0
                continue
            if kind=='descriptor':
                data=bytes.fromhex(''.join(fields[7:])) if fields[6]=='=' else b''
                verified=(endpoint.startswith('Ci') and len(data)==18 and data[:2]==b'\x12\x01'
                          and data[8:12]==bytes.fromhex('f5100850'))
                if verified:
                    counts['Kone II']+=1
                continue
            if not endpoint.startswith('Co'):
                raise ValueError()
            counts[kind]+=1
            if kind=='M1':
                state=1
            elif kind=='M2' and state==1:
                state=2
            elif kind=='RGB' and state in (2,3):
                state=3
            elif kind=='M0' and state==3:
                counts['Muster vollständig']+=1
                state=0
            elif kind!='other':
                state=0
        except (IndexError,ValueError):
            pending.clear()
            state=0
            counts['Unklar']+=1
    counts['Offen']=len(pending)
    return counts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('datei',type=Path)
    parser.add_argument('bus',type=int)
    parser.add_argument('adresse',type=int)
    args=parser.parse_args()
    if not args.datei.is_file():
        parser.error('Reguläre Textdatei erforderlich')
    with args.datei.open(encoding='ascii',errors='replace') as f:
        result=inspect(f,args.bus,args.adresse)
    print('USB-Muster · sichtbare Wirkung unbekannt')
    if not result['Kone II']:
        print('Kein vollständiger passender Gerätedeskriptor. Keine Zuordnung möglich.')
    for key in sorted(set(result)|{'Muster vollständig','RGB'}):
        print(key,result[key])

if __name__=='__main__':
    main()
