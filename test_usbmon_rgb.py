from unittest import TestCase
from usbmon_rgb import inspect

def sample():
    yield 'a 1 S Ci:1:007:0 s 80 06 0100 0000 0012 18 <'
    yield 'a 2 C Ci:1:007:0 0 18 = 12010002 00000040 f5100850 00010000 0001'
    for packet in ('0e06010000ff','0e06010100ff','0d0bff000000ff000000ff','0e06000000ff'):
        n=len(packet)//2
        yield f'b 3 S Co:1:007:0 s 21 09 03{packet[:2]} 0003 {n:04x} {n} = {packet}'
        yield f'b 4 C Co:1:007:0 0 {n} >'

class Trace(TestCase):
    def test_match(self):
        self.assertEqual(inspect(sample(),1,7)['Muster vollständig'],1)
    def test_wrong_device(self):
        self.assertFalse(inspect((s.replace('0850','0950') for s in sample()),1,7)['RGB'])
    def test_error(self):
        self.assertFalse(inspect((s.replace(' 0 11 >',' -32 0') for s in sample()),1,7)['Muster vollständig'])
    def test_cut(self):
        self.assertFalse(inspect(list(sample())[:-1],1,7)['Muster vollständig'])
    def test_wrong_interface(self):
        self.assertFalse(inspect((s.replace('0003 ','0002 ') for s in sample()),1,7)['RGB'])
