import unittest
from marquee import destination
class RoutingTests(unittest.TestCase):
 def test_routes(self):
  for title,feed in [('Tyson Fury vs Anthony Joshua — Main card','ufc'),('NBA — Game 7','spurs'),('FIFA U17 World Cup — Final','ucl'),('FA Cup — Final','epl'),('Copa del Rey — Final','laliga'),('Messi farewell','messi'),('Olympic squash final','squash'),('Olympic marathon','marathons'),('Masters final round','special')]:
   self.assertEqual(destination(title),feed)
