import unittest, tempfile, gzip
from pathlib import Path
from tide_rgb_logs import scan, packets

class Logs(unittest.TestCase):
    def test_format(self):
        self.assertEqual(list(packets('0x0D, 0x0B, 43 A3 EC 43 A3 EC 43 A3 EC')),['RGB'])
        self.assertEqual(list(packets('0d0b43a3ec')),[])
    def test_sequence(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a'
            p.write_bytes(gzip.compress('0e06010000ff\n0e06010100ff\nKONE_II 0d0b43a3ec43a3ec43a3ec\n0e06000000ff'.encode('utf-16le')))
            c = scan([p])
            self.assertEqual(c['Modell + RGB'],1)
            self.assertEqual(c['Folge M1 M2 RGB M0'],1)
