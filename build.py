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
            yield dict(id=entry[0].get('tvg-id',''),logo=entry[0].get('tvg-logo',''),name=entry[1],url=line,genre=entry[0].get('group-title',''))
            entry=None
def probe(url):
    try:
        p=subprocess.run(['ffprobe','-v','error','-rw_timeout','7000000','-analyzeduration','2500000','-probesize','1000000','-select_streams','v:0','-show_entries','stream=codec_name,width,height','-of','json',url],capture_output=True,text=True,timeout=15)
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
# Registered FAST delivery platforms only; never trust an entire generic CDN,
# link resolver, IP address, or paid IPTV host. Community sources can still be
# wrong; these rules reduce risk without guaranteeing licensing or Canadian access.
FAST_SUFFIXES=('.amagi.tv','.wurl.com','.wurl.tv','.otteravision.com','.frequency.stream')
FAST_EXACT={'lotus.stingray.com','aegis-cloudfront-1.tubi.video'}
# Named channels with individually reviewed provider endpoints.
EXTRA={
 'FrequenceNovelas.fr@SD':('Fréquence Novelas','16 Séries - Français','d20oth1416y9a1.cloudfront.net'),
 '24HourFreeMovies.us@SD':('24 Hour Free Movies','14 Movies - English','d1j2u714xk898n.cloudfront.net'),
 'ColdCaseFiles.us@SD':('Cold Case Files','17 Series - English','aegis-cloudfront-1.tubi.video'),
 'EbonyTVbyLionsgate.us@SD':('Ebony TV by Lionsgate','14 Movies - English','aegis-cloudfront-1.tubi.video'),
 'Mythbusters.us@UK':('Mythbusters','06 Documentaires - Culture','d2bog959vw5xq.cloudfront.net'),
 'OuterSphere.us@SD':('OuterSphere','14 Movies - English','d3o593mz1glx8d.cloudfront.net'),
 'ScaresbyShudder.us@SD':('Scares by Shudder','14 Movies - English','aka-live1050.delivery.roku.com'),
 'UnsolvedMysteries.us@US':('Unsolved Mysteries','17 Series - English','d31z96rdrmwfsp.cloudfront.net'),
 'WuTangCollection.us@SD':('Wu Tang Collection','14 Movies - English','dbrb49pjoymg4.cloudfront.net'),
 'SonyCanalNovelas.us@SD':('Sony Canal Novelas','18 Series - Español','a89829b8dca2471ab52ea9a57bc28a35.mediatailor.us-east-1.amazonaws.com'),
 'TodoNovelas.es@SD':('Todo Novelas','18 Series - Español','dtsszjrztq9ti.cloudfront.net'),
}
def fast_host(url):
    u=urlparse(url)
    return u.scheme=='https' and not u.username and (u.hostname in FAST_EXACT or (u.hostname or '').endswith(FAST_SUFFIXES))
def clean_name(name):
    return re.sub(r'\s*\((?:\d{3,4}p|4K|HD|SD)\)\s*$', '', name).strip()
def auto_group(genre,lang):
    tags=set(genre.split(';'))
    idx={'fra':0,'eng':1,'spa':2}[lang]
    if tags & {'Adult','Religious','Shop','Undefined'}:return None
    if 'Movies' in tags:return ['13 Cinéma - Français','14 Movies - English','15 Cine - Español'][idx]
    if 'Series' in tags or 'Classic' in tags:return ['16 Séries - Français','17 Series - English','18 Series - Español'][idx]
    if tags & {'Kids','Animation','Family'}:return '09 Jeunesse'
    if tags & {'Documentary','Science','Education','Culture','History'}:return '06 Documentaires - Culture'
    if 'Music' in tags:return '07 Musique - Concerts'
    if 'Sports' in tags:return '08 Sports'
    if tags & {'Cooking','Travel','Outdoor','Lifestyle'}:return '12 Cuisine - Voyages'
    if tags & {'News','Business','Weather'}:return ['03 Actualités - Français','04 News - English','05 Español - Noticias y cultura'][idx]
    if tags & {'Entertainment','Comedy','Reality','Game Show'}:return ['10 Télévision - Français','19 Entertainment - English','11 Televisión - Español'][idx]
    # No bulk import of local general US channels.
    return None
def eligible(s):
    return fast_host(s['url']) and not re.search(r'\[(?:Geo-blocked|Not 24/7)\]|\b(?:adult|xxx|playboy|porn)\b',s['name'],re.I)
def discover(found,by_language,config):
    known={c['id'].split('@')[0] for c in config}
    # Curated channels take priority; one representation per logical channel.
    added=[]
    for ident,(title,group,host) in EXTRA.items():
        if ident.split('@')[0] not in known and ident in found:
            added.append(dict(id=ident,title=title,group=group,hosts=[host],auto=False))
            known.add(ident.split('@')[0])
    for lang in ('fra','eng','spa'):
        for ident in sorted(by_language[lang]):
            root=ident.split('@')[0]
            if root in known:continue
            streams=[x for x in found[ident].values() if eligible(x) and auto_group(x['genre'],lang)]
            if not streams:continue
            x=streams[0]; group=auto_group(x['genre'],lang)
            added.append(dict(id=ident,title=clean_name(x['name']),group=group,hosts=sorted({urlparse(y['url']).hostname for y in streams}),auto=True))
            known.add(root)
    return added
def previous_state(out):
    prior={}; counts={}
    if (out/'BERNY-TV.m3u').exists():
        prior={x['id']:x for x in parse((out/'BERNY-TV.m3u').read_text(encoding='utf-8-sig'))}
    if (out/'audit.csv').exists():
        with (out/'audit.csv').open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                try:counts[row['ID']]=int(row.get('Échecs consécutifs') or 0)
                except (ValueError,KeyError):pass
    return prior,counts
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--cached',help='Directory of previously downloaded source files')
    ap.add_argument('--local',action='store_true',help='Run from Canada to include local/regional tests')
    ap.add_argument('--output',default=str(BASE))
    ap.add_argument('--workers',type=int,default=20)
    ap.add_argument('--plan',action='store_true',help='List candidates without probing or publishing')
    args=ap.parse_args()
    if not args.plan and not __import__('shutil').which('ffprobe'):sys.exit('ffprobe requis')
    config=json.loads((BASE/'channels.json').read_text(encoding='utf-8'))
    found={}; by_language={k:set() for k in ('fra','eng','spa')}
    for source in SOURCES:
        for stream in parse(load(source,args.cached)):
            if stream['id'] and stream['url'].startswith('https://'):
                found.setdefault(stream['id'],{})[stream['url']]=stream
                if source.startswith('languages/'):by_language[source.split('/')[-1]].add(stream['id'])
    added=discover(found,by_language,config)
    config+=added
    out=Path(args.output)
    prior,counts=previous_state(out)
    known_roots={c['id'].split('@')[0] for c in config}
    for ident,old in prior.items():
        if ident.split('@')[0] not in known_roots and eligible(old) and re.match(r'^(0[3-9]|1[0-9]) ',old['genre']):
            config.append(dict(id=ident,title=old['name'],group=old['genre'],hosts=[urlparse(old['url']).hostname],auto=True))
            known_roots.add(ident.split('@')[0])
    # Stable order: curated first inside each category, automatic names alphabetical.
    config.sort(key=lambda c:(c['group'][:2], bool(c.get('auto')), c['title'].casefold() if c.get('auto') else ''))
    if args.plan:
        from collections import Counter
        print(json.dumps(dict(total=len(config),automatic=len(added),groups=Counter(c['group'] for c in config)),ensure_ascii=False,indent=2))
        return
    out.mkdir(parents=True,exist_ok=True)
    candidates=[]
    for c in config:
        available=[s for s in found.get(c['id'],{}).values() if (urlparse(s['url']).hostname in c['hosts'] and (not c.get('auto') or eligible(s))) or (not c.get('regional') and eligible(s))]
        for url in c.get('direct',[]):
            if url.startswith('https://') and urlparse(url).hostname in c['hosts'] and not any(a['url']==url for a in available):
                available.append(dict(id=c['id'],logo=c.get('logo',''),name=c['title'],url=url))
        # Reuse a known good URL first, if still in the source. Names and IDs stay stable.
        prev=prior.get(c['id'])
        if prev and (urlparse(prev['url']).hostname in c['hosts'] or (not c.get('regional') and eligible(prev))):
            if not any(a['url']==prev['url'] for a in available):available.append(prev)
            available.sort(key=lambda a:a['url']!=prev['url'])
        candidates.append({**c,'available':available[:2]})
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
    # Grace period: do not delete a formerly validated channel on a single outage.
    # Preserve only a previous authorized endpoint, never invent or proxy a stream.
    for r in results:
        ident=r['id']; old=prior.get(ident)
        r['failures']=0 if r['status'] in ('OK','Confirmé localement','À tester au Canada') else counts.get(ident,0)+1
        if r['failures'] and r['failures']<=2 and old and (urlparse(old['url']).hostname in r['hosts'] or (not r.get('regional') and eligible(old))):
            r.update(url=old['url'],logo=old['logo'],status='Panne temporaire',detail='Ancien flux conservé : '+str(r['failures'])+'/2 échecs')
    seen=set(); verified=[]; regional=[]
    for r in results:
        if 'url' not in r:continue
        if r.get('regional'):regional.append(r)
        if r['url'] in seen:continue
        if r['status'] in ('OK','Confirmé localement','Panne temporaire'):
            verified.append(r);seen.add(r['url'])
    epg=os.environ.get('EPG_URL','')
    if verified:write_playlist(out/'BERNY-TV.m3u',verified,epg)
    elif not (out/'BERNY-TV.m3u').exists():print('Aucun flux validé; playlist principale non créée.')
    else:print('Aucun flux validé; playlist précédente conservée.')
    write_playlist(out/'BERNY-TV-QUEBEC-TEST.m3u',regional,epg)
    trial=[]; trial_seen=set()
    for c in candidates:
        if c['available']:
            r={**c,**c['available'][0]}
            if r['url'] not in trial_seen:
                trial.append(r);trial_seen.add(r['url'])
    write_playlist(out/'BERNY-TV-TOUTES-TEST.m3u',trial,epg)
    with (out/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Chaîne','Groupe','Statut','Détail','ID','Échecs consécutifs','Origine'])
        w.writerows((r['title'],r['group'],r['status'],r['detail'],r['id'],r['failures'],'Découverte FAST' if r.get('auto') else 'Sélection') for r in results)
    from collections import Counter
    print(dict(Counter(r['status'] for r in results)))
    print(f'{len(verified)} chaînes dans BERNY-TV.m3u; {len(added)} découvertes / ajouts; {len(results)} candidates.')
if __name__=='__main__':main()
