import unittest
from unittest.mock import Mock
from rgb_session import session
from rgb_sequence import IDLE_SAMPLE, EXIT

class SessionTest(unittest.TestCase):
    def setUp(self):
        self.b=Mock()
        self.b.read.side_effect=[IDLE_SAMPLE,bytes([4,1,0,0])]
    def test_baseline(self):
        self.b.read.side_effect=[bytes(6)]
        self.assertEqual(session(self.b,[]),('baseline','skipped'))
        self.b.send.assert_not_called()
    def test_stop_before_start(self):
        self.assertEqual(session(self.b,[],lambda:True),('cancelled','skipped'))
        self.b.send.assert_not_called()
    def test_short(self):
        self.b.send.side_effect=[5,6]
        self.assertEqual(session(self.b,[]),('short','sent'))
        self.b.send.assert_called_with(EXIT)
    def test_double_failure(self):
        self.b.send.side_effect=OSError()
        self.assertEqual(session(self.b,[]),('io-error','io-error'))
        self.assertEqual(self.b.send.call_count,2)
    def test_pacing(self):
        for gap,expected in [(0,.030),(.010,.020),(.045,0)]:
            now=[0.]
            sends=[]
            def send(payload):
                if payload[0]==13:
                    sends.append(now[0])
                return len(payload)
            def wait(t):
                now[0]+=t
            def frames():
                yield ['#123456']*3
                now[0]+=gap
                yield ['#abcdef']*3
            self.b.send.side_effect=send
            self.b.wait.side_effect=wait
            self.b.read.side_effect=[IDLE_SAMPLE]+[bytes([4,1,0,0])]*5
            self.assertEqual(session(self.b,frames(),clock=lambda:now[0]),('ok','sent'))
            self.assertAlmostEqual(sends[1]-sends[0],.015+gap+expected)

    def test_stop_in_gap(self):
        stop=[]
        self.b.send.side_effect=len
        self.b.wait.side_effect=lambda t:stop.append(True) if t==.030 else None
        self.b.read.side_effect=[IDLE_SAMPLE]+[bytes([4,1,0,0])]*4
        self.assertEqual(session(self.b,[['#ffffff']*3]*2,lambda:bool(stop),clock=lambda:0),('cancelled','sent'))
        self.assertEqual(self.b.send.call_count,4)
        self.b.send.assert_called_with(EXIT)

    def test_return_is_read_only(self):
        from rgb_session import check_return
        self.assertEqual(check_return(self.b,'sent'),'baseline-matches')
        self.b.send.assert_not_called()

    def test_no_retry_after_failed_exit(self):
        from rgb_session import check_return
        self.assertEqual(check_return(self.b,'short'),'unverified')
        self.assertFalse(self.b.mock_calls)
