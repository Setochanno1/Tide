import unittest
from test_tide import app
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
import tide
from presets import PRESETS

class StudioTests(unittest.TestCase):
    def setUp(self):
        w=self.w=tide.Tide()
        self.addCleanup(w.close)
        w.show()
        app.processEvents()
        self.p=w.lighting
        self.s=self.p.studio

    def test_templates(self):
        s=self.s
        self.assertTrue(s.isVisible())
        old=self.p.snapshot()
        for name in PRESETS:
            if name in s.tiles:
                s.tiles[name].click()
            else:
                s.load(name)
            self.assertEqual(self.p.snapshot()[1][0][0],PRESETS[name][1])
            s.undo.click()
            self.assertEqual(self.p.snapshot(),old)
        s.tiles['Nordlicht'].click()
        self.w.slots.setCurrentIndex(1)
        self.assertTrue(s.undo.isHidden())

    def test_zone_controls(self):
        s=self.s
        s.tiles['Nordlicht'].click()
        m=s.mouse
        for i,(x,y) in enumerate([(119,284),(-121,164),(114,80)]):
            pos=QPoint(round(m.width()/2+x*m.scale()),round(m.height()/2+(y-206)*m.scale()))
            QTest.mouseClick(m,Qt.MouseButton.LeftButton,pos=pos)
            self.assertEqual(s.index,i)
            before=self.p.snapshot()[1]
            s.adjust[0][1].setValue(37)
            s.adjust[1][1].setValue(173)
            for j,z in enumerate(self.p.snapshot()[1]):
                if j==i:
                    self.assertEqual(z[1:3],(173,37))
                else:
                    self.assertEqual(z,before[j])
        s.zones[0].click()
        s.change('effect',0)
        self.assertTrue(s.adjust[1][0].isHidden())
