import unittest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_tide import app
from keyboard_view import KEYS
import tide

class Keyboard(unittest.TestCase):
    def setUp(self):
        self.w=w=tide.Tide()
        self.addCleanup(w.close)
        w.show()
        w.nav[1].click()
        app.processEvents()
        self.pad=w.pad
        self.pad.reset()

    def test_chord(self):
        p=self.pad
        self.assertEqual(len(KEYS),105)
        QTest.keyPress(p,Qt.Key.Key_A)
        QTest.keyPress(p,Qt.Key.Key_W)
        self.assertEqual(p.board.down,{30,17})
        QTest.keyRelease(p,Qt.Key.Key_W)
        self.assertEqual(p.board.down,{30})
        self.w.nav[0].click()
        app.processEvents()
        self.assertFalse(p.board.down)
        self.assertEqual(p.board.seen,{30,17})
        p.reset()
        self.assertFalse(p.board.seen)

    def test_preview(self):
        self.w.keyboard.setCurrentIndex(1)
        self.assertTrue(self.w.key_light.isVisible())
        self.assertTrue(self.w.key_light.tint.isValid())
