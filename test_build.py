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
  self.assertEqual(auto_group('General','eng'),'19 Entertainment - English')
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

class FluxoraTests(unittest.TestCase):
 def test_favorites_and_roundtrip(self):
  from build import favorite_groups
  entries=[dict(id=str(i),title='Name '+str(i),group='04 Info',logo='https://example.org/logo.png',url='https://example.org/'+str(i),status='OK') for i in range(30)]
  entries[0]['status']='Panne temporaire'
  choices={'00 Favoris (Français)':[dict(id=str(i),location='Paris, France') for i in range(30)]}
  main,fav=favorite_groups(entries,choices)
  self.assertEqual(len(main),55)
  self.assertEqual(len({r['id'] for r in main}),30)
  self.assertEqual(len(fav),25)
  self.assertEqual(main[0]['id'],'1')
  self.assertEqual(main[0]['group'],'00 Favoris')
  self.assertNotIn('0',{r['id'] for r in fav})
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'test.m3u';write_playlist(p,main,'')
   self.assertEqual(list(parse(p.read_text()))[0]['genre'],'04 Info')
   self.assertIn('x-fluxora-location="Paris, France"',p.read_text())
   write_playlist(p,fav,'')
   self.assertIn('Paris · France',list(parse(p.read_text()))[0]['name'])

class QuebecCoverageTests(unittest.TestCase):
 def test_regional_pending_visible_not_favorite(self):
  from build import publication_entries, favorite_groups
  r=dict(id='tva',title='TVA Montréal',group='01 Québec - Montréal',logo='',url='https://example.org/live',regional=True,status='À tester au Canada')
  entries=publication_entries([r])
  self.assertEqual(entries[0]['group'],'100 Chaînes à tester')
  self.assertEqual(entries[0]['original_group'],r['group'])
  self.assertEqual(favorite_groups(entries,{'FR':[{'id':'tva','location':'Montréal'}]})[1],[])
 def test_nonregional_pending_excluded(self):
  from build import publication_entries
  self.assertEqual(publication_entries([dict(id='x',url='https://example.org/x',status='À tester au Canada')]),[])
 def test_sd_variant(self):
  from build import sd_variant
  body='#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=640x360\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=500,RESOLUTION=320x180\nhttps://other.example/foo.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=5000,RESOLUTION=1920x1080\nhigh.m3u8'
  self.assertEqual(sd_variant('https://example.org/master.m3u8',body),'https://example.org/low.m3u8')


class DisplayGroupTests(unittest.TestCase):
 def test_display_groups_and_order(self):
  from build import display_group,group_rank
  self.assertEqual(display_group(dict(group='10 Télévision - Français',id='6ter.fr@SD')),'03 France')
  self.assertEqual(display_group(dict(group='10 Télévision - Français',id='RTS.ch@SD')),'04 Francophonie mondiale')
  self.assertEqual(display_group(dict(group='01 Québec - FAST français')),'01 Québec')
  self.assertEqual(display_group(dict(group='16 Séries - Français')),'08 Cinéma et séries - Autres sources')
  self.assertGreater(group_rank(dict(group='100 Chaînes à tester')),group_rank(dict(group='13 Jeunesse')))


class MultiSourceTests(unittest.TestCase):
 def test_tdt_mapping_and_duplicate(self):
  from build import merge_tdt
  c=dict(id='Canonical.es@SD',title='La Prueba',group='11 Televisión - Español',tdt_names=['La Prueba'],tdt_epg='Prueba.TV',tdt_hosts=['valid.example'],tdt_direct=[])
  body='#EXTM3U\n#EXTINF:-1 tvg-id="Prueba.TV",La Prueba\nhttps://valid.example/main.m3u8\n#EXTINF:-1 tvg-id="Prueba.TV",La Prueba\nhttps://evil.example/main.m3u8\n#EXTINF:-1,Other\nhttps://valid.example/other.m3u8\n#EXTINF:-1,La Prueba [Geo-blocked]\nhttps://valid.example/geo.m3u8\n'
  found={}
  self.assertEqual(merge_tdt(body,found,[c]),1)
  self.assertEqual(list(found['Canonical.es@SD']),['https://valid.example/main.m3u8'])
  self.assertEqual(merge_tdt(body,found,[c]),0)
 def test_tdt_fallback_and_security(self):
  from build import merge_tdt,tdt_safe
  host=['valid.example']
  for v in ['http://valid.example/test.m3u8','https://valid.example@evil.example/a.m3u8','https://valid.example:8080/a.m3u8','https://valid.example/a.m3u8?token=secret','https://valid.example/a.m3u8?ip=[IP]']:
   self.assertFalse(tdt_safe(v,host))
  c=dict(id='Canonical.es@SD',title='La Prueba',group='11 Televisión - Español',tdt_hosts=host,tdt_direct=['https://valid.example/main.m3u8'])
  found={}
  self.assertEqual(merge_tdt('',found,[c]),1)
  self.assertEqual(found[c['id']]['https://valid.example/main.m3u8']['source'],'TDTChannels (catalogue)')

class FreeTVTests(unittest.TestCase):
 def test_reviewed_alternatives_only(self):
  from build import merge_free_tv
  c=dict(id='Foo.ca@SD',title='Foo',group='02 Canada',hosts=['approved.example'])
  body='#EXTM3U\n#EXTINF:-1 tvg-id="Foo.ca",Foo\nhttps://approved.example/a.m3u8\n#EXTINF:-1 tvg-id="Foo.ca",Foo\nhttps://unreviewed.example/a.m3u8\n#EXTINF:-1 tvg-id="6ter.fr",6ter\nhttps://unreviewed.example/6ter.m3u8\n'
  found={}
  n,review=merge_free_tv(body,found,[c])
  self.assertEqual(n,1)
  self.assertEqual(list(found['Foo.ca@SD']),['https://approved.example/a.m3u8'])
  self.assertEqual(review[0][0],'6ter')

class CinemaSourceTests(unittest.TestCase):
 def test_actual_source_groups(self):
  from build import display_group
  base=dict(group='14 Movies - English',title='Classic Movies')
  self.assertEqual(display_group({**base,'url':'https://network-movies-rakuten.amagi.tv/a.m3u8'}),'08 Cinéma et séries - Rakuten')
  self.assertEqual(display_group({**base,'url':'https://network-movies.roku.wurl.tv/a.m3u8'}),'08 Cinéma et séries - Roku')
  self.assertEqual(display_group({**base,'url':'https://random.example/rakuten/a.m3u8'}),'08 Cinéma et séries - Autres sources')
 def test_regional_shortcuts(self):
  from build import regional_shortcuts
  entries=[dict(id='x',group='100 Chaînes à tester',original_group='01 Québec - Régions',title='Test')]
  self.assertEqual(regional_shortcuts(entries)[0]['title'],'Test — À tester')
 def test_free_tv_alias_no_dup(self):
  from build import merge_free_tv
  found={}
  c=dict(id='CPACFrench.ca@SD',title='CPAC Français',group='02 Canada',hosts=['valid.example'],free_tv_ids=['CPACFrench.ca'])
  body='#EXTM3U\n#EXTINF:-1 tvg-id="CPACFrench.ca",CPAC (FR)\nhttps://valid.example/a.m3u8\n'
  self.assertEqual(merge_free_tv(body,found,[c])[0],1)
