import unittest
from unittest.mock import patch
import app as pg

class Checks(unittest.TestCase):
 def setUp(self):
  self.c=pg.app.test_client();pg.clocks.clear();pg.history.clear()
  pg.state.update(temperature=None,temp_sensor_connected=None,camera_connected=None,hardware_received_at=None,stream_url=None,temperature_source=None,vision_source=None,chick_age_days=3,range_mode='test',test_min=32.,test_max=35.,heater_mode='auto',manual_heater='OFF')
 def post(self,d):return self.c.post('/api/telemetry',json=d)
 def test_dashboard(self):
  r=self.c.get('/')
  self.assertEqual(r.status_code,200)
  html=r.get_data(as_text=True)
  for token in ('diagnosis-banner','heater-display','heater-mode','manual-heater','hw-temp-badge','hw-cam-badge'):
   self.assertIn(token,html)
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
 def test_event_logs(self):
  logs_res = self.c.get('/api/logs')
  self.assertEqual(logs_res.status_code, 200)
  self.assertIn('logs', logs_res.json)
  self.assertTrue(len(logs_res.json['logs']) >= 1)
  clear_res = self.c.post('/api/logs/clear')
  self.assertEqual(clear_res.status_code, 200)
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

 def test_demo1_comfortable(self):
  self.c.post('/api/temperature',json={'temperature_c':33,'source':'sensor'})
  r=self.post({'activity_status':'NORMAL','distribution_status':'EVEN_DISTRIBUTION','source':'cv'})
  self.assertEqual(r.status_code,200)
  self.assertEqual(r.json['diagnosis'],'COMFORTABLE')
  self.assertEqual(r.json['heater_command'],'OFF')
  self.assertFalse(r.json['relay_active'])

 def test_demo2_too_cold_huddling(self):
  self.c.post('/api/temperature',json={'temperature_c':29,'source':'sensor'})
  r=self.post({'activity_status':'LOW_ACTIVITY','distribution_status':'HEAT_ZONE_HUDDLING','source':'cv'})
  self.assertEqual(r.status_code,200)
  self.assertEqual(r.json['diagnosis'],'COLD_STRESS_HUDDLING')
  self.assertEqual(r.json['heater_command'],'ON')
  self.assertTrue(r.json['relay_active'])
  self.assertEqual(r.json['heater_action'],'INCREASE_HEAT')

 def test_demo3_too_hot_avoidance(self):
  self.c.post('/api/temperature',json={'temperature_c':36,'source':'sensor'})
  r=self.post({'activity_status':'NORMAL','distribution_status':'PERIMETER_AVOIDANCE','source':'cv'})
  self.assertEqual(r.status_code,200)
  self.assertEqual(r.json['diagnosis'],'HEAT_STRESS_AVOIDANCE')
  self.assertEqual(r.json['heater_command'],'OFF')
  self.assertFalse(r.json['relay_active'])
  self.assertEqual(r.json['heater_action'],'REDUCE_HEAT')

 def test_demo5_distribution_matters(self):
  self.c.post('/api/temperature',json={'temperature_c':33,'source':'sensor'})
  r=self.post({'distribution_status':'HEAT_ZONE_HUDDLING','source':'cv'})
  self.assertEqual(r.json['diagnosis'],'FLOOR_DRAFT_OR_CHILLING_HUDDLE')
  self.assertEqual(r.json['heater_command'],'ON')
  r=self.post({'distribution_status':'PERIMETER_AVOIDANCE','source':'cv'})
  self.assertEqual(r.json['diagnosis'],'RADIANT_HEAT_AVOIDANCE')
  self.assertEqual(r.json['heater_command'],'OFF')
  r=self.post({'distribution_status':'ASYMMETRIC_DRAFT_CLUSTER','source':'cv'})
  self.assertEqual(r.json['diagnosis'],'ASYMMETRIC_DRAFT_DETECTED')
  self.assertEqual(r.json['heater_command'],'OFF')

 def test_manual_heater_and_failsafe(self):
  with patch.object(pg,'monotonic',return_value=0):self.c.post('/api/temperature',json={'temperature_c':28,'source':'sensor'})
  with patch.object(pg,'monotonic',return_value=31):r=self.post({'distribution_status':'HEAT_ZONE_HUDDLING','source':'cv'})
  self.assertEqual(r.json['diagnosis'],'VISION_HUDDLING_TEMP_UNAVAILABLE')
  self.assertEqual(r.json['heater_command'],'OFF')
  self.assertEqual(r.json['heater_action'],'FAILSAFE_OFF')
  for d in [{'heater_mode':'invalid'},{'manual_heater':'MAYBE'}]:
   self.assertEqual(self.c.post('/api/settings',json=d).status_code,400)
  r=self.c.post('/api/settings',json={'heater_mode':'manual','manual_heater':'ON'})
  self.assertEqual(r.status_code,200)
  self.assertEqual(r.json['heater_command'],'ON')
  self.assertEqual(r.json['heater_action'],'MANUAL_OVERRIDE')
  h=self.c.get('/api/heater')
  self.assertEqual(h.status_code,200)
  self.assertTrue(h.json['relay_active'])
  self.assertEqual(h.json['heater_command'],'ON')

 def test_device_status_checks(self):
  for bad in [{},{'temp_sensor_connected':'yes'},{'unknown':True}]:
   self.assertEqual(self.c.post('/api/device-status',json=bad).status_code,400)
  r=self.c.post('/api/device-status',json={
   'temp_sensor_connected':True,
   'camera_connected':True,
   'temperature_c':33.1,
   'stream_url':'http://10.52.132.205:81/stream',
  })
  self.assertEqual(r.status_code,200)
  self.assertTrue(r.json['temp_sensor_connected'])
  self.assertTrue(r.json['camera_connected'])
  self.assertEqual(r.json['temperature'],33.1)
  self.assertEqual(r.json['stream_url'],'http://10.52.132.205:81/stream')
  codes={a['code'] for a in r.json['alerts']}
  self.assertNotIn('TEMP_SENSOR_DISCONNECTED',codes)
  self.assertNotIn('CAMERA_DISCONNECTED',codes)

  r=self.c.post('/api/device-status',json={'temp_sensor_connected':False,'camera_connected':False})
  self.assertEqual(r.status_code,200)
  self.assertFalse(r.json['temp_sensor_connected'])
  self.assertFalse(r.json['camera_connected'])
  self.assertIsNone(r.json['stream_url'])
  codes={a['code'] for a in r.json['alerts']}
  self.assertIn('TEMP_SENSOR_DISCONNECTED',codes)
  self.assertIn('CAMERA_DISCONNECTED',codes)

  g=self.c.get('/api/device-status')
  self.assertEqual(g.status_code,200)
  self.assertFalse(g.json['temp_sensor_connected'])
  self.assertFalse(g.json['camera_connected'])

if __name__=='__main__':unittest.main()
