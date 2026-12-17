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
