"""One Linux RGB session owned by Tide. EOF, timeout or Stop ends it."""
from contextlib import ExitStack
from collections import deque
import fcntl, os, platform, select, signal, sys, time
from color_test import OPEN,MODE,EXIT,IDLE,READY,read,send,verify,find_device,require

def receive(fd,timeout=2):
    if not select.select([fd],[],[],timeout)[0]:
        raise ValueError('Keine Verbindung zur Oberfläche')
    block=os.read(fd,1100)
    if not block:
        return None
    require(len(block)%11==0,'Unvollständige Farbdaten')
    for i in range(0,len(block),11):
        require(block[i:i+2]==b'\x0d\x0b','Ungültiges Farbformat')
    return block[-11:]

def session(fd,next_frame,stop,notify):
    log=deque(maxlen=12)
    def frame():
        data=next_frame()
        if data is not None:
            require(type(data) is bytes and len(data)==11 and data[:2]==b'\x0d\x0b','Ungültiges Farbpaket')
        return data
    first=frame()
    if stop or first is None:
        return
    initial=read(fd,14,log)
    require(initial in (IDLE,EXIT) and read(fd,4,log)==READY,'Maus ist nicht bereit')
    require(read(fd,15,log)==bytes.fromhex('0f0602300c30'),'Unbekannter Gerätezustand')
    def transfer(packet,delay):
        send(fd,packet,log,first if packet in (OPEN,MODE) else packet)
        for _ in range(10):
            time.sleep(delay)
            answer=read(fd,4,log)
            if answer==READY:
                return
            require(answer==bytes([4,3,0,0]),'Unerwartete Antwort')
        raise ValueError('Gerät bleibt beschäftigt')
    if stop:
        return
    try:
        for mode in (OPEN,MODE):
            if stop:
                return
            transfer(mode,.05)
        last=None
        data=first
        while not stop and data is not None:
            if data!=last:
                if last is not None:
                    time.sleep(.030)
                if stop:
                    break
                transfer(data,.015)
                if last is None:
                    notify()
                last=data
            data=frame()
    finally:
        send(fd,EXIT,log,first)
        time.sleep(.15)
        require(read(fd,14,log)==EXIT and read(fd,4,log)==READY,'Abschluss nicht bestätigt')

def main():
    require(sys.argv[1:]==['--tide'] and not sys.stdin.isatty(),'Bitte über Tide öffnen')
    require(platform.system()=='Linux' and platform.machine()=='x86_64' and os.geteuid()!=0,'Linux x86_64 ohne sudo erforderlich')
    stop=[]
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
        signal.signal(sig,lambda *_:stop.append(True))
    identity=find_device('03')
    with ExitStack() as stack:
        fd=os.open(identity[0],os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
        stack.callback(os.close,fd)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        verify(fd,identity)
        session(fd,lambda:receive(0),stop,lambda:print('ACTIVE',flush=True))
    print('END',flush=True)

if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError) as exc:
        sys.exit(str(exc))
