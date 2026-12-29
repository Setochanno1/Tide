from tempfile import TemporaryDirectory
from PySide6.QtCore import QSettings
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint,Qt
from test_tide import app
import tide
from stages import next_slot

class Navigation(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.w=w=tide.Tide(QSettings(folder.name+"/profile.ini",QSettings.Format.IniFormat))
        self.addCleanup(w.close)
        w.show()
        w.tabs.setCurrentIndex(1)
        app.processEvents()

    def test_mask(self):
        w=self.w
        w.mask=63
        w.deck.select(0)
        w.deck.toggle(1)
        with patch.object(w.scaling,"start"):w.deck.apply()
        w.panel.cycle()
        self.assertEqual(w.panel.level.currentIndex(),2)
        w.slots.setCurrentIndex(1)
        w.slots.setCurrentIndex(0)
        self.assertEqual(w.mask,61)
        for mask in range(1,64):
            for i in range(6):
                if mask>>i&1:
                    self.assertEqual(next_slot(next_slot(i,1,mask),-1,mask),i)
        w.deck.toggle(1)
        with patch.object(w.scaling,"start"):w.deck.apply()

    def test_rail(self):
        w=self.w
        r=w.deck.rail
        w.deck.select(0)
        QTest.mouseClick(r,Qt.MouseButton.LeftButton,pos=QPoint(round(r.x(24500)),49))
        self.assertAlmostEqual(w.deck.values[0].value(),24500,delta=250)

    def test_monitor(self):
        w=self.w
        with patch('check_view.mouse_node',return_value=None):
            w.tabs.setCurrentIndex(0)
            c=w.check
            self.assertFalse(c.timer.isActive())
            events=[SimpleNamespace(type=t,code=k,value=v) for t,k,v in [(1,272,1),(2,0,20),(2,1,-17)]]
            c.sources=[SimpleNamespace(read=lambda:events)]
            c.poll()
            self.assertEqual(c.arrow.text(),'↗')
            self.assertIn(272,c.down)
            events[:]=[SimpleNamespace(type=1,code=272,value=0)]
            c.poll()
            self.assertFalse(c.down)
            w.nav[1].click()
            self.assertTrue(w.keyboard.isVisible())
            w.nav[2].click()
            self.assertTrue(w.audio.isVisible())
            self.assertFalse(w.tabs.isVisible())

    def test_discard(self):
        w=self.w
        d=w.deck
        before=(w.mask,w.panel.level.currentIndex(),w.fields['dpi'][0].value())
        d.select(4)
        d.toggle(1)
        d.values[0].setValue(9750)
        w.panel.bindings[0].setCurrentIndex(1)
        w.save()
        self.assertEqual(before,(w.mask,w.panel.level.currentIndex(),w.fields['dpi'][0].value()))
        d.cancel.click()
        self.assertEqual(before,(d.mask,d.index,d.values[0].value()))
        self.assertFalse(d.dirty)

    def test_direct(self):
        w=self.w
        w.stage,w.estimates,w.status_fd=1,(1532,5343,8865,15155),999
        try:
            w.panel.thumb.setCurrentText('Easy-Shift umschalten')
            w.panel.bindings[4].setCurrentIndex(2)
            w.scaling.remap.setChecked(True)
            with patch('dpi_panel.os.access',return_value=True),patch.object(w.scaling.worker,'start') as start,patch.object(w.scaling.worker,'write'):
                w.deck.use.click()
                self.assertEqual(start.call_args.args[1][4],'0')
                self.assertEqual(w.scaling.config,'{}')
                w.panel.accept.click()
                self.assertIn('toggle',w.scaling.config)
                self.assertIn('prev',w.scaling.config)
        finally:
            w.status_fd=None

    def test_tools(self):
        w=self.w
        self.assertEqual(w.tabs.count(),4)
        w.more.menu().actions()[1].trigger()
        self.assertTrue(w.log.isVisible())
        w.tools_dialog.close()
        w.tabs.setCurrentIndex(2)
        w.panel.thumb.setCurrentText('Easy-Shift halten')
        self.assertTrue(w.panel.bindings[4].isVisible())
        w.panel.expand.click()
        self.assertTrue(w.panel.key.isVisible())
