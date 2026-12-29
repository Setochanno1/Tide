from itertools import groupby
import unittest,contextlib,io
from test_tide import app
import tide
from presets import PRESETS,ZONES
import test_color_test

class Loops(unittest.TestCase):
    def setUp(self):
        self.w=tide.Tide()
        self.w.show()
        self.p=self.w.lighting
        self.w.tabs.setCurrentWidget(self.p)
        app.processEvents()
    def tearDown(self):
        self.w.close()
    def test_slots(self):
        from kone_rgb import encode
        w,p=self.w,self.p
        for slot in range(5):
            w.slots.setCurrentIndex(slot)
            w.fields['dpi6'][0].setValue(1234+slot)
            w.panel.thumb.setCurrentText('Easy-Shift halten')
            w.panel.bindings[4].setCurrentIndex(2)
            w.panel.steps=[['Ctrl+A',150],['B',0]]
            w.save()
            for name,(_,effect,level,speed) in PRESETS.items():
                with self.subTest(slot=slot,name=name):
                    p.presets.setCurrentText(name)
                    p.use.click()
                    expected=p.frames()
                    self.assertEqual([x.currentIndex() for x in p.effects],[effect]*3)
                    self.assertEqual([w.fields[k][0].value() for k in p.level_keys],[level]*3)
                    self.assertEqual([x.value() for x in p.speeds],[speed]*3)
                    w.slots.setCurrentIndex((slot+1)%5)
                    w.slots.setCurrentIndex(slot)
                    self.assertEqual(p.frames(),expected)
                    self.assertEqual(w.fields['dpi6'][0].value(),1234+slot)
                    self.assertEqual(w.panel.bindings[4].currentIndex(),2)
                    self.assertEqual(w.panel.thumb.currentText(),'Easy-Shift halten')
                    self.assertEqual(w.panel.steps,[['Ctrl+A',150],['B',0]])
                    with contextlib.redirect_stdout(io.StringIO()):
                        ok,sent=test_color_test.Colors().trial(expected)
                    self.assertTrue(ok)
                    self.assertEqual(sent[2:-1],[encode(f.split(',')) for f,_ in groupby(expected.split(";"))])
                    self.assertLessEqual(len(sent),53)
        other=tide.Tide()
        try:
            for slot in range(5):
                other.slots.setCurrentIndex(slot)
                self.assertEqual(other.lighting.frames(),'#000000,#000000,#000000')
                self.assertEqual(other.fields['dpi6'][0].value(),1234+slot)
        finally:
            other.close()
    def test_zone_order(self):
        ok,sent=test_color_test.Colors().trial(','.join(ZONES))
        self.assertTrue(ok)
        self.assertEqual(sent[2],bytes.fromhex('0d0bff000000ff000000ff'))
    def test_invalid_animation(self):
        driver=test_color_test.Colors()
        for seq in [['#abcdef']*51,['#abcdef']*49+['#qqqqqq'],['#111111,#222222']]:
            self.assertEqual(driver.trial(';'.join(seq)),(False,[]))
    def test_animation_stop(self):
        self.p.presets.setCurrentText('Nordlicht')
        self.p.use.click()
        ok,sent=test_color_test.Colors().trial(self.p.frames(),cancel=True)
        self.assertFalse(ok)
        self.assertEqual(len(sent),4)
    def test_isolation(self):
        from presets import isolate
        ok,sent=test_color_test.Colors().trial(isolate())
        self.assertTrue(ok)
        self.assertEqual(sent[2:-1],[bytes.fromhex('0d0b '+f) for f in (
            'ffffff 000000 000000','000000 ffffff 000000','000000 000000 ffffff')])

    def test_tempo_loop(self):
        p,w=self.p,self.w
        for slot in range(5):
            w.slots.setCurrentIndex(slot)
            p.presets.setCurrentText('Welle · Spektrum')
            p.use.click()
            self.assertTrue(p.tempo.isEnabled())
            for value in (10,50,100,150,200,300,400):
                p.tempo.setValue(value)
                self.assertEqual([x.value() for x in p.speeds],[value]*3)
                for i in range(3):
                    self.assertEqual(p.preview(i,0),p.preview(i,1920/value))
                self.assertEqual(p.frames().split(';')[10],','.join(p.preview(i,1).name() for i in range(3)))
            p.speeds[1].setValue(80+slot)
            self.assertEqual(p.tempo_text.text(),'Individuell')
            expected=p.frames()
            w.slots.setCurrentIndex((slot+1)%5)
            w.slots.setCurrentIndex(slot)
            self.assertEqual(p.frames(),expected)
            self.assertEqual(p.tempo_text.text(),'Individuell')
            p.normal.click()
            self.assertEqual([x.value() for x in p.speeds],[100]*3)
            p.presets.setCurrentText('Rot')
            p.use.click()
            self.assertFalse(p.tempo.isEnabled())

    def test_positions(self):
        from PySide6.QtWidgets import QLabel
        labels=[x.text() for x in self.p.findChildren(QLabel)]
        for i,name in enumerate(('Hinten','Vorne','Mausrad'),1):
            self.assertIn(f'<b>{i} · {name}</b>',labels)
        self.p.presets.setCurrentText('Feuer und Eis')
        self.p.use.click()
        self.assertEqual(self.p.frames(),'#ff2700,#8b29ff,#00cfff')

    def test_mid_frame_loss(self):
        import color_test as c
        animation=';'.join(f'#00{i:02x}00' for i in range(50))
        with contextlib.redirect_stdout(io.StringIO()):
            for fault in range(1,51):
                ok,sent=test_color_test.Colors().trial(animation,fault=fault)
                self.assertFalse(ok)
                self.assertEqual(len(sent),fault+3)
                self.assertEqual(sent[-1],c.EXIT)
                self.assertEqual(sent.count(c.EXIT),1)

    def test_comparison(self):
        from presets import compare_tempo
        frames=compare_tempo()
        ok,sent=test_color_test.Colors().trial(frames)
        self.assertTrue(ok)
        values=[int(c[3:5],16) for c in frames.split(';')]
        for half,expected in [(values[:25],1),(values[25:],2)]:
            self.assertEqual(sum(a<95<=b for a,b in zip(half,half[1:])),expected)
        for packet in sent[2:-1]:
            self.assertEqual(packet[2:5]*3,packet[2:])
