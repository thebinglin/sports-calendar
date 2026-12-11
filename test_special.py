import unittest
from special_events import parse_event,dedup,day
class SpecialTests(unittest.TestCase):
 def test_final(self):
  e={'id':'1','competitions':[{'date':'2026-12-13T16:00Z','notes':[{'headline':'Final'}],'status':{'type':{'name':'STATUS_SCHEDULED'}},'competitors':[{'team':{'displayName':'A'}},{'team':{'displayName':'B'}}]}]}
  self.assertEqual(parse_event('soccer/fifa.world.u17',e)['title'],'FIFA U17 World Cup — Final')
  e['competitions'][0]['notes'][0]['headline']='Semi-final'; self.assertIsNone(parse_event('soccer/fifa.world.u17',e))
 def test_timezone(self): self.assertEqual(str(day('2026-12-11T23:00:00+00:00')),'2026-12-12')
 def test_dedup(self): self.assertEqual(dedup([{'title':'Final','start':'2026-12-12','teams':['A team','B team']}],[('A team vs B team',day('2026-12-12'))]),[])
if __name__=='__main__': unittest.main()

class BoxingTests(unittest.TestCase):
 def test_boxing(self):
  from boxing_events import parse_scene,corroborated,eligible
  from datetime import date
  s='Upcoming fights Tyson Fury vs. Anthony Joshua Fri, Dec 11, 2026 - 8:00 PM ET Dmitry Bivol vs. Callum Smith Sat, Dec 12, 2026 - Time TBA Jake Paul vs. Cedric Doumbe Thu, Dec 24, 2026'
  rows=parse_scene(s)
  self.assertEqual(len(rows),1)
  self.assertTrue(corroborated('December 2026 Friday, December 11 Tyson Fury vs. Anthony Joshua Saturday, December 12 Dmitry Bivol vs. Callum Smith',*rows[0]))
  self.assertFalse(eligible('Jake Paul','Cedric Doumbe'))
  self.assertFalse(eligible('Dmitry Bivol','Callum Smith'))
  self.assertFalse(eligible('Devin Haney','Liam Paro'))
  self.assertFalse(eligible('Daniel Dubois','Joseph Parker'))
  self.assertTrue(eligible('Tyson Fury','Anthony Joshua'))
  self.assertTrue(eligible('Oleksandr Usyk','Tyson Fury'))
