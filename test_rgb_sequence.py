import unittest
from rgb_sequence import simulate, IDLE_SAMPLE, EXIT

OK=bytes.fromhex('04 01 00 00')
BUSY=bytes.fromhex('04 03 00 00')
FRAME=['#ff0000','#00ff00','#0000ff']


class TestProtocol(unittest.TestCase):
    def test_success(self):
        result,t=simulate(IDLE_SAMPLE,[FRAME],[OK,BUSY,OK,OK])
        self.assertEqual(result,'ok')
        self.assertEqual([x[1] for x in t if x[0]=='status'],[50,50,50,15])
        self.assertEqual([x[1] for x in t if x[0]=='event'],[1001,1002])
        self.assertEqual(t[-3],('rgb',bytes.fromhex('0d 0b ff0000 00ff00 0000ff')))
        self.assertEqual(t[-1],('exit intent only',EXIT))
        self.assertNotEqual(EXIT,IDLE_SAMPLE)

    def test_stops(self):
        for replies,error in [([], 'invalid'),([OK,b'1234'],'invalid'),([BUSY]*30,'timeout'),
                              ([b'\x04\x02\0\0'],'failed'),([bytes.fromhex('04 09 00 00')],'unknown')]:
            result,t=simulate(IDLE_SAMPLE,[FRAME],replies)
            self.assertEqual(result,error)
            self.assertFalse(any(x[0]=='rgb' for x in t))
            self.assertEqual(t[-1][1],EXIT)

    def test_no_blind_start(self):
        self.assertEqual(simulate(EXIT,[FRAME],[OK]*3)[1],[])

    def test_frame_failure(self):
        result,t=simulate(IDLE_SAMPLE,[FRAME,FRAME],[OK,OK,None])
        self.assertEqual(result,'invalid')
        self.assertEqual(sum(x[0]=='rgb' for x in t),1)
