import unittest
from swarm_colors import MARK,parse


def record(i):
    r=bytearray(69)
    r[:3]=bytes([6,69,i])
    r[38:41]=bytes([i,2,3])
    r[-2:]=sum(r[:-2]).to_bytes(2,'little')
    return MARK+bytes(12)+b'E'+r


class TestImport(unittest.TestCase):
    def test_order(self):
        self.assertEqual(parse(b''.join(record(i) for i in reversed(range(5))))[2][0],'#020203')

    def test_invalid(self):
        good=b''.join(record(i) for i in range(5))
        for bad in (good[:-1],good[:-2]+bytes(2),record(0)*5,good+record(0)):
            with self.assertRaises(ValueError):
                parse(bad)
