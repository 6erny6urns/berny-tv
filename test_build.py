import tempfile, unittest
from pathlib import Path
from build import parse,write_playlist
class PlaylistTests(unittest.TestCase):
 def test_parse(self):
  x=list(parse('#EXTM3U\n#EXTINF:-1 tvg-id="test" tvg-logo="https://example.org/logo.png" group-title="Info",Name\nhttps://example.org/live.m3u8\n'))
  self.assertEqual(x[0]['id'],'test')
  self.assertEqual(x[0]['url'],'https://example.org/live.m3u8')
 def test_write(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'test.m3u'
   write_playlist(p,[dict(id='test',title='Télé "test"',logo='',group='01 Québec',url='https://example.org/live.m3u8')],'')
   self.assertEqual(list(parse(p.read_text()))[0]['id'],'test')
   self.assertIn('group-title="01 Québec"',p.read_text())
if __name__=='__main__':unittest.main()

class DiscoveryTests(unittest.TestCase):
 def test_hosts_and_categories(self):
  from build import fast_host,eligible,auto_group
  self.assertTrue(fast_host('https://abc.playouts.now.amagi.tv/a.m3u8'))
  self.assertFalse(fast_host('https://amagi.tv.evil.example/a'))
  self.assertFalse(fast_host('https://123.cloudfront.net/a'))
  self.assertFalse(eligible({'url':'https://abc.amagi.tv/a','name':'Film [Geo-blocked]'}))
  self.assertEqual(auto_group('Movies','fra'),'13 Cinéma - Français')
  self.assertEqual(auto_group('Series','spa'),'18 Series - Español')
  self.assertIsNone(auto_group('Adult;Movies','eng'))
  self.assertIsNone(auto_group('General','eng'))
 def test_discovery_dedup_and_curated(self):
  from build import discover
  stream=dict(id='Movie.us@SD',name='Movie (1080p)',url='https://a.amagi.tv/a',genre='Movies',logo='')
  found={stream['id']:{stream['url']:stream}}
  languages={'fra':set(),'eng':{stream['id']},'spa':{stream['id']}}
  result=discover(found,languages,[])
  self.assertEqual(len(result),1)
  self.assertEqual(result[0]['title'],'Movie')
  self.assertEqual(discover(found,languages,[{'id':'Movie.us@HD'}]),[])

class UltimateTests(unittest.TestCase):
 def test_quality(self):
  from build import size,advertised
  self.assertGreater(size('1920x1080'),size('1280x720'))
  self.assertEqual(size('Délai dépassé'),(0,0))
  self.assertEqual(advertised('News (1080p)'),1080)
 def test_epg_matches_and_freshness(self):
  from build import epg_ids
  from datetime import datetime,timezone,timedelta
  future=(datetime.now(timezone.utc)+timedelta(hours=2)).strftime('%Y%m%d%H%M%S %z')
  raw=f'<tv><channel id="a"/><channel id="b"/><programme channel="a" stop="{future}"/><programme channel="b" stop="20000101000000 +0000"/></tv>'.encode()
  self.assertEqual(epg_ids(raw),{'a'})
 def test_local_report(self):
  from build import load_local_report,digest
  from datetime import datetime,timezone,timedelta
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'montreal-local.csv'
   now=datetime.now(timezone.utc)
   p.write_text('id,url_sha256,tested_utc,status,resolution\n'+f'a,{digest("https://example.com/a")},{now.isoformat()},OK,1920x1080\n'+f'b,x,{(now-timedelta(days=15)).isoformat()},OK,720x480\n')
   self.assertEqual(len(load_local_report(p)),1)
