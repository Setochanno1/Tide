from time import monotonic
"""Bounded RGB transaction. Injected transport only. No device discovery."""
from rgb_sequence import OPEN, AFTER_READ, EXIT, IDLE_SAMPLE
from kone_rgb import encode


def session(bus, frames, cancelled=lambda:False, *, clock=monotonic):
    if bus.read(14,6)!=IDLE_SAMPLE or bus.read(4,4)!=bytes([4,1,0,0]):
        return 'baseline','skipped'
    def step(packet, delay):
        if bus.send(packet)!=len(packet):
            return 'short'
        for _ in range(30):
            bus.wait(delay)
            if cancelled():
                return 'cancelled'
            status=bus.read(4,4)
            if len(status)!=4 or status[0]!=4:
                return 'invalid'
            if status[1]==1:
                return 'ok'
            if status[1]!=3:
                return 'rejected' if status[1]==2 else 'unknown'
        return 'timeout'
    if cancelled():
        return 'cancelled','skipped'
    try:
        result=step(OPEN,0.050)
        if result=='ok':
            result='cancelled' if cancelled() else step(AFTER_READ,0.050)
        if result=='ok':
            last_done = None
            for frame in frames:
                if last_done is not None and not cancelled():
                    remaining = 0.030 - (clock() - last_done)
                    if remaining > 0:
                        bus.wait(remaining)
                if cancelled():
                    result='cancelled'
                    break
                result=step(encode(frame),0.015)
                if result!='ok':
                    break
                last_done = clock()
    except OSError:
        result='io-error'
    finally:
        try:
            cleanup='sent' if bus.send(EXIT)==len(EXIT) else 'short'
        except OSError:
            cleanup='io-error'
    return result,cleanup


def check_return(bus, cleanup):
    """One readback on the virtual bus. No retry or inference about light."""
    if cleanup != 'sent':
        return 'unverified'
    try:
        mode = bus.read(14, 6)
        status = bus.read(4, 4)
    except OSError:
        return 'unreadable'
    if len(mode)!=6 or mode[:2]!=bytes([14,6]) or len(status)!=4 or status[0]!=4:
        return 'malformed'
    if mode != IDLE_SAMPLE:
        return 'mode-differs'
    if status != bytes([4,1,0,0]):
        return 'status-differs'
    return 'baseline-matches'
