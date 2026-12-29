import unittest
from unittest.mock import patch
import color_test as c

class Colors(unittest.TestCase):
    def trial(self,color,baseline=c.EXIT,cancel=False,changed=False,final=c.EXIT,fault=None):
        sent=[]
        clock=[0.]
        stop=[]
        def wait(n):
            clock[0]+=n
            if cancel and len(sent)==3:
                stop.append(True)
        def io(fd,op,b,m):
            if op in (0xc0064806,0xc00b4806):
                sent.append(bytes(b))
                if fault==len(sent)-2 and len(b)==11:
                    raise OSError("USB")
            else:
                b[:]={14:final if sent else (c.EXIT if changed and clock[0]>0 else baseline),4:c.READY,15:bytes.fromhex('0f0602300c30')}[b[0]]
            return len(b)
        with patch.object(c.fcntl,'ioctl',io),patch.object(c.time,'sleep',wait),patch.object(c.time,'monotonic',lambda:clock[0]):
            try:
                c.run(1,True,[],stop,color)
            except (OSError,ValueError):
                return False,sent
        return True,sent
    def test_colors(self):
        for color in ('ff0000','00ff00','0000ff','123456'):
            self.assertEqual(self.trial('#'+color),(True,[c.OPEN,c.MODE,bytes.fromhex('0d0b'+color*3),c.EXIT]))
    def test_invalid(self):
        self.assertEqual(self.trial('bad'),(False,[]))
    def test_mismatch(self):
        self.assertEqual(self.trial('#ffffff',c.MODE),(False,[]))
    def test_cancel(self):
        ok,sent=self.trial('#ffffff',cancel=True)
        self.assertFalse(ok)
        self.assertEqual(sent[-1],c.EXIT)

    def test_zero_to_ff(self):
        self.assertEqual(self.trial('#00ff00',c.IDLE),(True,[c.OPEN,c.MODE,bytes.fromhex('0d0b00ff0000ff0000ff00'),c.EXIT]))
    def test_changed_during_countdown(self):
        self.assertEqual(self.trial('#abcdef',c.IDLE,changed=True),(False,[]))
    def test_bad_return(self):
        self.assertFalse(self.trial('#ffffff',c.IDLE,final=c.MODE)[0])
