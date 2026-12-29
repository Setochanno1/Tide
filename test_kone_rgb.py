import unittest
from kone_rgb import encode


class RGB(unittest.TestCase):
    def test_channels(self):
        self.assertEqual(encode(['#ff0000','#00ff00','#0000ff']),bytes.fromhex('0d 0b ff0000 00ff00 0000ff'))

    def test_bounds(self):
        for value in (0,255):
            self.assertEqual(encode(['#'+('%02x'%value)*3]*3),bytes([13,11]+[value]*9))

    def test_reject(self):
        for colors in ([],['#ffffff']*4,['#000000']*2+[None],['#12 345']*3):
            with self.assertRaises(ValueError):
                encode(colors)
