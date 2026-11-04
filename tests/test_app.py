import unittest
from unittest.mock import patch
import app as pg

class Checks(unittest.TestCase):
 def setUp(self):
  self.c=pg.app.test_client();pg.clocks.clear();pg.history.clear()
  pg.state.update(temperature=None,temperature_source=None,vision_source=None,chick_age_days=3,range_mode='test',test_min=32.,test_max=35.)
 def post(self,d):return self.c.post('/api/telemetry',json=d)
 def test_dashboard(self):self.assertEqual(self.c.get('/').status_code,200)
 def test_boundaries(self):
  for t,s in [(30,'Too cold'),(32,'Within test range'),(35,'Within test range'),(36,'Too hot')]:
   r=self.c.post('/api/temperature',json={'temperature_c':t});self.assertEqual(r.status_code,200);self.assertEqual(r.json['temperature_status'],s)
 def test_invalid_and_atomic(self):
  self.post({'temperature':35})
  for d in [{},{'temperature':'hot'},{'temperature':True},{'temperature':None},{'temperature':float('nan')},{'temperature':126},{'temperature':20,'activity_score':'bad'},{'activity_status':'BAD'}]:
   self.assertEqual(self.post(d).status_code,400);self.assertEqual(pg.state['temperature'],35)
 def test_independent_alerts(self):
  r=self.post({'temperature':20,'activity_status':'CAMERA_OFFLINE'})
  self.assertEqual({a['code'] for a in r.json['alerts']},{'TOO_COLD','CAMERA_OFFLINE'})
 def test_staleness(self):
  with patch.object(pg,'monotonic',return_value=0):self.post({'temperature':34,'activity_status':'LOW_ACTIVITY'})
  with patch.object(pg,'monotonic',return_value=31):r=self.post({'activity_score':.1})
  self.assertEqual(r.json['temperature_freshness'],'stale');self.assertIsNone(r.json['activity_status'])
 def test_zero_zones(self):
  z={'heat_center':0,'comfort_mid':1,'outer_wall':0}
  self.assertEqual(self.post({'zones':z}).json['zones'],z)
  self.assertEqual(self.post({'zones':{'heat_center':.5}}).status_code,400)
 def test_settings(self):
  for d in [{'chick_age_days':True},{'chick_age_days':1.2},{'test_min':40},{'temperature':20}]:self.assertEqual(self.c.post('/api/settings',json=d).status_code,400)
  self.assertIsNone(self.c.post('/api/settings',json={'chick_age_days':40,'range_mode':'provisional_age'}).json['target_min'])
 def test_source(self):
  self.assertEqual(self.post({'temperature':34}).json['mode'],'Simulation')
  self.assertEqual(self.post({'temperature':34,'source':'cv'}).status_code,400)
 def test_history(self):
  for _ in range(65):self.post({'temperature':34})
  self.assertEqual(len(self.c.get('/api/history').json['history']),60)
 def test_camera_offline_hides_metrics_and_keeps_temperature(self):
  self.post({'temperature':34.5,'activity_status':'NORMAL',
             'distribution_status':'HEAT_ZONE_HUDDLING',
             'activity_score':0.2,'huddling_ratio':0.7,
             'zones':{'heat_center':0.7,'comfort_mid':0.2,'outer_wall':0.1}})
  r=self.post({'activity_status':'CAMERA_OFFLINE','source':'cv'})
  self.assertEqual(r.status_code,200)
  for key in pg.VISION_FIELDS - {'activity_status'}:
   self.assertIsNone(r.json[key],key)
  self.assertEqual(r.json['temperature'],34.5)
  codes={a['code'] for a in r.json['alerts']}
  self.assertIn('CAMERA_OFFLINE',codes)
  self.assertNotIn('DISTRIBUTION_OBSERVATION',codes)
 def test_camera_recovery(self):
  self.post({'activity_status':'CAMERA_OFFLINE','source':'cv'})
  r=self.post({'activity_status':'NORMAL','distribution_status':'EVEN_DISTRIBUTION',
               'zones':{'heat_center':0,'comfort_mid':1,'outer_wall':0},'source':'simulated'})
  self.assertEqual(r.json['zones']['heat_center'],0)
  self.assertNotIn('CAMERA_OFFLINE',{a['code'] for a in r.json['alerts']})

if __name__=='__main__':unittest.main()
