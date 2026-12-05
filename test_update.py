import unittest
from datetime import datetime, timezone, date
from update import event,dt,matches
class Tests(unittest.TestCase):
 def test_uid(self):
  a=event('same','A',date(2027,1,1));b=event('same','B',date(2027,1,2));self.assertEqual(a['uid'],b['uid'])
 def test_timezone(self):self.assertEqual(dt('2027-01-01T10:00:00+11:00').hour,23)
 def test_all_day(self):self.assertEqual(event('a','A',date(2027,1,1)).decoded('dtend'),date(2027,1,2))
 def test_names(self):self.assertTrue(matches('FC Barcelona',['Barcelona']))
