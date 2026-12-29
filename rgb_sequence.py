"""Offline transcript model only. No transport, filesystem or USB access."""
from kone_rgb import encode

OPEN = bytes.fromhex('0e 06 01 00 00 ff')
AFTER_READ = bytes.fromhex('0e 06 01 01 00 ff')
EXIT = bytes.fromhex('0e 06 00 00 00 ff')
IDLE_SAMPLE = bytes.fromhex('0e 06 00 00 00 00')


def check(responses, delay, trace):
    for _ in range(30):
        reply = next(responses,None)
        trace.append(('status',delay,reply))
        if not isinstance(reply,bytes) or len(reply)!=4 or reply[0]!=4:
            return 'invalid'
        if reply[1]==1:
            return 'ok'
        if reply[1]!=3:
            return 'failed' if reply[1]==2 else 'unknown'
    return 'timeout'


def simulate(initial, frames, replies):
    """Model the read-device-info branch. Record intent only, never transmit.
    Conservative fail-stop policy, not a byte-for-byte clone of Swarm.
    """
    if initial != IDLE_SAMPLE:
        return 'unrecognized baseline',[]
    trace=[]
    responses=iter(replies)
    try:
        for mode in (OPEN, AFTER_READ):
            trace.append(('mode',mode))
            result=check(responses,50,trace)
            if result!='ok':
                return result,trace
            if mode==OPEN:
                trace.append(('device-info not simulated',))
        trace.append(('event',1001))
        for colors in frames:
            try:
                frame=encode(colors)
            except (TypeError,ValueError):
                return 'invalid color',trace
            trace.append(('event',1002))
            trace.append(('rgb',frame))
            result=check(responses,15,trace)
            if result!='ok':
                return result,trace
        return 'ok',trace
    finally:
        trace.append(('exit intent only',EXIT))
