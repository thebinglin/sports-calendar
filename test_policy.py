import unittest
from datetime import datetime,timezone,timedelta
from core.policy import normalize,knockout,due
class PolicyTests(unittest.TestCase):
 def test_accent(self): self.assertEqual(normalize('Atlético Madrid'),'atleticomadrid')
 def test_rounds(self):
  for s in ['Final','Quarterfinal','Semi-final','Round of 16','Knockout play-off']: self.assertTrue(knockout(s))
  self.assertFalse(knockout('League phase'))
 def test_due(self):
  now=datetime.now(timezone.utc)
  self.assertFalse(due(now.isoformat(),now,6))
  self.assertTrue(due((now-timedelta(hours=7)).isoformat(),now,6))
  self.assertTrue(due(None,now,6))
 def test_adaptive(self):
  from core.policy import interval
  now=datetime.now(timezone.utc)
  windows=[(now+timedelta(hours=1),now+timedelta(hours=3))]
  self.assertEqual(interval('ufc',now,windows),.5)
  self.assertEqual(interval('epl',now,windows),2)
  self.assertEqual(interval('epl',now,[]),12)
  self.assertEqual(interval('tennis',now,[]),6)
