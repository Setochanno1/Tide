import os,unittest
from unittest.mock import patch
import live_rgb as rgb
from devices import MotionRate,EVENT
from test_tide import app
import tide

A=bytes.fromhex('0d0bff000000ff000000ff')
B=bytes.fromhex('0d0bffffff000000ffffff')

class LiveTests(unittest.TestCase):
    def simulate(self,stream,failure=None):
        sent=[]
        def answer(fd,rid,log):
            if failure=='status' and len(sent)==3:
                return bytes([4,2,0,0])
            return {14:rgb.EXIT,4:rgb.READY,15:bytes.fromhex('0f0602300c30')}[rid]
        def output(fd,b,*args):
            sent.append(b)
        it=iter(stream)
        with patch.object(rgb,'send',output),patch.object(rgb,'read',answer),patch.object(rgb.time,'sleep'):
            try:
                rgb.session(1,lambda:next(it,None),[],lambda:None)
            except ValueError:
                return sent,False
        return sent,True
    def test_long(self):
        self.assertEqual(self.simulate([A]*10000),([rgb.OPEN,rgb.MODE,A,rgb.EXIT],True))
        self.assertEqual(self.simulate([A,B]*5000),([rgb.OPEN,rgb.MODE]+[A,B]*5000+[rgb.EXIT],True))
    def test_error(self):
        for stream,fail in (([A,B],'status'),([A,rgb.OPEN],None)):
            self.assertEqual(self.simulate(stream,fail),([rgb.OPEN,rgb.MODE,A,rgb.EXIT],False))
        self.assertEqual(self.simulate([rgb.EXIT]),([],False))
    def test_disconnect(self):
        r,w=os.pipe()
        try:
            with self.assertRaises(ValueError):
                rgb.receive(r,0)
            os.write(w,A+B)
            self.assertEqual(rgb.receive(r),B)
            os.close(w)
            self.assertIsNone(rgb.receive(r))
        finally:
            os.close(r)
    def test_rate(self):
        for hz in (125,500,1000,2000):
            rate=MotionRate()
            for i in range(90):
                rate.feed(EVENT.pack(1,i*(1000000//hz),2,0,10)+EVENT.pack(1,i*(1000000//hz),0,0,0))
            self.assertEqual(rate.hz(),hz)
    def test_edit(self):
        w=tide.Tide()
        try:
            p=w.panel
            p.steps=[['Ctrl+A',150],['B',20]]
            p.render()
            p.listing.setCurrentRow(0)
            p.move_step(1)
            p.edit_step(p.listing.item(1))
            p.pause.setValue(245)
            p.replace_step()
            w.load(1)
            w.load(0)
            self.assertEqual(p.steps,[['B',20],['Ctrl+A',245]])
        finally:
            w.close()
