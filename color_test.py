"""Kone II feature transport shared by short tests and the live worker."""


import fcntl
import hashlib
import os
from pathlib import Path
import platform, time, signal, sys, struct
from contextlib import ExitStack

SIGNATURE = '895afdee3e56bfde6ac3d7bf9376398d78503d29c700a2cb48735eb2cb500697'
# From the interface 03 descriptor, including the report ID.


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


OPEN,MODE,EXIT,IDLE = map(bytes.fromhex,('0e06010000ff','0e06010100ff','0e06000000ff','0e0600000000'))
from kone_rgb import encode
READY=bytes.fromhex('04010000')

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def verify(fd,identity):
    dev=os.fstat(fd).st_rdev
    require(identity==find_device('03') and identity[1]==f'{os.major(dev)}:{os.minor(dev)}','Gerät gewechselt')
    require(struct.unpack('<IHH',fcntl.ioctl(fd,0x80084803,bytes(8)))==(3,0x10f5,0x5008),'USB-ID falsch')
    n=struct.unpack('<I',fcntl.ioctl(fd,0x80044801,bytes(4)))[0]
    require(0<n<4096,'Deskriptorgröße')
    buf=bytearray(4100)
    struct.pack_into('<I',buf,0,n)
    fcntl.ioctl(fd,0x90044802,buf,True)
    require(hashlib.sha256(buf[4:4+n]).hexdigest()==SIGNATURE,'Deskriptor falsch')

def read(fd,rid,log):
    n={4:4,14:6,15:6}[rid]
    b=bytearray(n)
    b[0]=rid
    size=fcntl.ioctl(fd,0xc0004807|(n<<16),b,True)
    log.append(f'GET {rid:02X} · '+b[:size].hex(' '))
    require(size==n and b[0]==rid,'Antwort unvollständig')
    return bytes(b)

def send(fd,b,log,frame):
    name={OPEN:'Start',MODE:'Modus',frame:'Farbe',EXIT:'Abschluss'}[b]
    log.append(name+' · Versuch')
    n=fcntl.ioctl(fd,0xc0004806|(len(b)<<16),bytearray(b),True)
    require(n==len(b),'Übertragung unvollständig')
    log.append(name+' · übertragen')

def run(fd,live,log,stop,color):
    items=color.split(';')
    require(len(items) in (1,50),'Ungültige Bildanzahl')
    frames=[encode(item.split(',') if ',' in item else [item]*3) for item in items]
    frame=frames[0]
    initial=read(fd,14,log)
    require(initial in (IDLE,EXIT) and read(fd,4,log)==READY,'Ausgangszustand abweichend')
    v=read(fd,15,log)
    require(v==bytes.fromhex('0f0602300c30'),'0F abweichend')
    if not live:
        log.append('Nur gelesen')
        return
    for n in (3,2,1):
        require(not stop,'Abbruch')
        print('Jetzt auf die Maus schauen ·',n,flush=True)
        time.sleep(1)
    require(not stop,'Abbruch')
    require(read(fd,14,log)==initial and read(fd,4,log)==READY and read(fd,15,log)==v,'Werte verändert')
    deadline=time.monotonic()+7
    def check():
        require(not stop and time.monotonic()<deadline,'Abbruch oder Zeitlimit')
    check()
    def transmit(packet,frame):
        check()
        send(fd,packet,log,frame)
        for _ in range(10):
            time.sleep(.015 if packet==frame else .05)
            check()
            answer=read(fd,4,log)
            if answer==READY:
                break
            require(answer==bytes([4,3,0,0]),'Unerwarteter Status')
        else:
            raise ValueError('Gerät bleibt beschäftigt')
    try:
        for packet in (OPEN,MODE,frame):
            transmit(packet,frame)
        print('Jetzt 5 Sekunden auf die Maus schauen',flush=True)
        start=time.monotonic()
        last=start
        for index,next_frame in enumerate(frames[1:],1):
            target=max(start+index/10,last+.030)
            while time.monotonic()<target:
                check()
                time.sleep(.01)
            check()
            if time.monotonic()-start>=5:
                break
            if next_frame!=frame:
                transmit(next_frame,next_frame)
                last=time.monotonic()
                frame=next_frame
        while time.monotonic()-start<5:
            check()
            time.sleep(.025)
    finally:
        send(fd,EXIT,log,frame)
        time.sleep(.15)
        mode=read(fd,14,log)
        status=read(fd,4,log)
        require(mode==EXIT and status==READY,'Rücklesewerte abweichend! Nicht wiederholen.')
        log.append(f'0E · {initial[-1]:02X} → {mode[-1]:02X} · Abschlusswert bestätigt · Licht visuell prüfen')

def main():
    require(len(sys.argv)==1 or (len(sys.argv)==3 and sys.argv[1]=='--test5'),'Argumente ungültig')
    require(platform.system()=='Linux' and platform.machine()=='x86_64' and os.geteuid()!=0,'Linux x86_64 ohne sudo erforderlich')
    live=len(sys.argv)>1
    ident=find_device('03')
    stop=[]
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
        signal.signal(sig,lambda *_:stop.append(True))
    with ExitStack() as stack:
        fd=os.open(ident[0],(os.O_RDWR if live else os.O_RDONLY)|os.O_NOFOLLOW|os.O_NONBLOCK)
        stack.callback(os.close,fd)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        verify(fd,ident)
        print('Experiment · RGB-Test · 5 Sekunden beobachten · Rückkehr ungewiss' if live else 'Nur lesen',flush=True)
        log=[]
        try:
            run(fd,live,log,stop,sys.argv[2] if live else "#ff0000")
        finally:
            print(*log,sep='\n',flush=True)

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError) as e:
        sys.exit(f'Stopp · {e}')
