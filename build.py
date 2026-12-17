#!/usr/bin/env python3
"""Build curated M3U files from public streams; never proxy or bypass access."""
import argparse, concurrent.futures, csv, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen, Request
BASE=Path(__file__).resolve().parent
SOURCES=['cities/camtr','subdivisions/ca-qc','countries/ca','languages/fra','languages/eng','languages/spa']
def load(source, cached):
    if cached:
        return (Path(cached)/(source.split('/')[-1]+'.m3u')).read_text(encoding='utf-8-sig')
    with urlopen(Request('https://iptv-org.github.io/iptv/'+source+'.m3u',headers={'User-Agent':'BernyTV/1.0'}),timeout=25) as r:
        return r.read(12_000_000).decode('utf-8-sig')
def parse(body):
    entry=None
    for line in body.splitlines():
        line=line.strip()
        if line.startswith('#EXTINF:'):
            attrs=dict(re.findall(r'([\w-]+)="([^"]*)"',line))
            entry=(attrs,line.rsplit(',',1)[-1])
        elif entry and line.startswith(('https://','http://')):
            yield dict(id=entry[0].get('tvg-id',''),logo=entry[0].get('tvg-logo',''),name=entry[1],url=line)
            entry=None
def probe(url):
    try:
        p=subprocess.run(['ffprobe','-v','error','-rw_timeout','7000000','-analyzeduration','2500000','-probesize','1000000','-select_streams','v:0','-show_entries','stream=codec_name,width,height','-of','json',url],capture_output=True,text=True,timeout=18)
        streams=json.loads(p.stdout or '{}').get('streams',[])
        if p.returncode==0 and streams and streams[0].get('width',0)>0:
            x=streams[0];return ('OK',f"{x.get('width')}x{x.get('height')}")
        return ('Échec','Pas de vidéo décodable')
    except subprocess.TimeoutExpired:return ('Échec','Délai dépassé')
    except (ValueError,OSError):return ('Échec','Analyse impossible')
def quote(s):return str(s).replace('"',"'").replace('\r',' ').replace('\n',' ')
def write_playlist(path, entries, epg):
    header='#EXTM3U'+(f' x-tvg-url="{quote(epg)}"' if epg else '')
    lines=[header]
    for r in entries:
        lines += [f'#EXTINF:-1 tvg-id="{quote(r["id"])}" tvg-name="{quote(r["title"])}" tvg-logo="{quote(r["logo"])}" group-title="{quote(r["group"])}",{quote(r["title"])}',r['url']]
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--cached',help='Directory of previously downloaded source files')
    ap.add_argument('--local',action='store_true',help='Run from Canada to include local/regional tests')
    ap.add_argument('--output',default=str(BASE))
    ap.add_argument('--workers',type=int,default=12)
    args=ap.parse_args()
    if not __import__('shutil').which('ffprobe'):sys.exit('ffprobe requis')
    config=json.loads((BASE/'channels.json').read_text(encoding='utf-8'))
    found={}
    for source in SOURCES:
        for stream in parse(load(source,args.cached)):
            if stream['id'] and stream['url'].startswith('https://'):
                found.setdefault(stream['id'],{})[stream['url']]=stream
    candidates=[]
    for c in config:
        available=[s for s in found.get(c['id'],{}).values() if urlparse(s['url']).hostname in c['hosts']]
        for url in c.get('direct',[]):
            if url.startswith('https://') and urlparse(url).hostname in c['hosts'] and not any(a['url']==url for a in available):
                available.append(dict(id=c['id'],logo=c.get('logo',''),name=c['title'],url=url))
        candidates.append({**c,'available':available})
    def check(c):
        if not c['available']:return {**c,'status':'Absent','detail':'Source non trouvée ou hôte modifié'}
        selected=None
        for s in c['available']:
            if c.get('regional') and not args.local:
                return {**c,**s,'status':'Confirmé localement' if c.get('local_confirmed') else 'À tester au Canada','detail':('Lecture confirmée par utilisateur '+c['local_confirmed']) if c.get('local_confirmed') else 'Région Canada; validation locale requise'}
            status,detail=probe(s['url'])
            result={**c,**s,'status':status,'detail':detail}
            if status=='OK':return result
            selected=result
        return selected
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(args.workers,20))) as pool:
        results=list(pool.map(check,candidates))
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    seen=set(); verified=[]; regional=[]
    for r in results:
        if 'url' not in r or r['url'] in seen:continue
        if r['status'] in ('OK','Confirmé localement'):verified.append(r);seen.add(r['url'])
        elif r.get('regional'):regional.append(r);seen.add(r['url'])
    epg=os.environ.get('EPG_URL','')
    if verified:
        write_playlist(out/'BERNY-TV.m3u',verified,epg)
    elif not (out/'BERNY-TV.m3u').exists():
        print('Aucun flux validé; playlist principale non créée.')
    else:print('Aucun flux validé; playlist précédente conservée.')
    write_playlist(out/'BERNY-TV-QUEBEC-TEST.m3u',regional,epg)
    # Optional, explicitly unverified discovery list for local device testing.
    trial=[]; trial_seen=set()
    for c in candidates:
        if c['available']:
            r={**c,**c['available'][0]}
            if r['url'] not in trial_seen:
                trial.append(r);trial_seen.add(r['url'])
    write_playlist(out/'BERNY-TV-TOUTES-TEST.m3u',trial,epg)
    with (out/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Chaîne','Groupe','Statut','Détail','ID'])
        w.writerows((r['title'],r['group'],r['status'],r['detail'],r['id']) for r in results)
    print(f'{sum(r["status"]=="OK" for r in verified)} flux validés à distance; {sum(r["status"]=="Confirmé localement" for r in verified)} confirmés localement; {len(regional)} flux régionaux à tester; {len(results)} chaînes sélectionnées.')
if __name__=='__main__':main()

