#!/usr/bin/env python3
"""Build curated M3U files from public streams; never proxy or bypass access."""
import argparse, concurrent.futures, csv, json, os, re, subprocess, sys, hashlib, gzip, io, unicodedata, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse, urljoin
from urllib.request import urlopen, Request
BASE=Path(__file__).resolve().parent
SOURCES=['cities/camtr','subdivisions/ca-qc','countries/ca','languages/fra','languages/eng','languages/spa']
TDT_URL='https://www.tdtchannels.com/lists/tv.m3u8'
FREE_TV_URL='https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8'
MAX_CANDIDATES=6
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
            entry=(attrs,line.rsplit('",',1)[-1] if '",' in line else line.split(',',1)[-1])
        elif entry and line.startswith(('https://','http://')):
            yield dict(id=entry[0].get('tvg-id',''),logo=entry[0].get('tvg-logo',''),name=entry[1],url=line,genre=entry[0].get('x-fluxora-category',entry[0].get('group-title','')),source=entry[0].get('x-fluxora-source',''))
            entry=None
def load_tdt(cached):
    if cached:
        return (Path(cached)/'tdtchannels.m3u').read_text(encoding='utf-8-sig')
    with urlopen(Request(TDT_URL,headers={'User-Agent':'Fluxora/1.0'}),timeout=25) as r:
        body=r.read(12_000_000).decode('utf-8-sig')
    if not body.lstrip().startswith('#EXTM3U'):
        raise ValueError('Flux TDT non M3U')
    return body

def normalized_name(value):
    value=unicodedata.normalize('NFKD',value.casefold())
    value=''.join(c for c in value if not unicodedata.combining(c))
    value=re.sub(r'\(\d{3,4}p\)|\b(?:hd|sd|1080p|720p)\b','',value)
    return re.sub(r'[^a-z0-9]','',value)

def tdt_safe(url,hosts):
    try:
        u=urlparse(url)
        return (u.scheme=='https' and u.hostname in hosts and not u.username and not u.password
                and u.port in (None,443) and '.m3u8' in u.path.lower()
                and not re.search(r'\[|\]|%5b|%5d|token=|signature=|authorization=',url,re.I))
    except ValueError:return False

def merge_tdt(body,found,config):
    # Explicit channel-to-host mappings; never import entire unreviewed catalog.
    # TDT EPG identifiers differ from IPTV-org IDs, so retain canonical IDs.
    entries=list(parse(body)); added=0
    for c in config:
        if not c.get('tdt_hosts'):continue
        aliases={normalized_name(x) for x in c.get('tdt_names',[])}
        dest=found.setdefault(c['id'],{})
        for stream in entries:
            if not tdt_safe(stream['url'],c['tdt_hosts']):continue
            if re.search(r'geo.?block|geo.?restrict|not 24/7|\b(?:GEO|adult|xxx)\b',stream['name']+' '+stream['genre'],re.I):continue
            if (normalized_name(stream['name']) not in aliases and
                not (c.get('tdt_epg') and stream['id']==c['tdt_epg']) and
                stream['url'] not in c.get('tdt_direct',[])):continue
            if stream['url'] not in dest:
                dest[stream['url']]={**stream,'id':c['id'],'source':'TDTChannels'}
                added+=1
        # Individually reviewed public catalog fallbacks, independently probed.
        for url in c.get('tdt_direct',[]):
            if tdt_safe(url,c['tdt_hosts']) and url not in dest:
                dest[url]=dict(id=c['id'],name=c['title'],url=url,logo=c.get('logo',''),genre=c['group'],source='TDTChannels (catalogue)')
                added+=1
    return added

def load_free_tv(cached):
    if cached:
        return (Path(cached)/'free-tv.m3u').read_text(encoding='utf-8-sig')
    with urlopen(Request(FREE_TV_URL,headers={'User-Agent':'Fluxora/1.0'}),timeout=25) as r:
        body=r.read(12_000_000).decode('utf-8-sig')
    if not body.lstrip().startswith('#EXTM3U'):raise ValueError('Liste Free-TV non M3U')
    return body

def merge_free_tv(body,found,config):
    """Community discovery only: match canonical IDs and reviewed channel hosts.
    Unknown channels/endpoints remain outside publication, in the review inventory.
    """
    by_root={}
    for c in config:
        root=c['id'].split('@')[0].casefold()
        by_root.setdefault(root,[]).append(c)
        for alias in c.get('free_tv_ids',[]):
            bucket=by_root.setdefault(alias.casefold(),[])
            if not any(x['id']==c['id'] for x in bucket):bucket.append(c)
    reviewed=[]; added=0
    known_roots={}
    for ident in found:
        known_roots.setdefault(ident.split('@')[0].casefold(),[]).append(ident)
    for stream in parse(body):
        root=stream['id'].split('@')[0].casefold()
        if not root:continue
        for c in by_root.get(root,[]):
            host=urlparse(stream['url']).hostname
            if not tdt_safe(stream['url'],c['hosts']) or re.search(r'geo.?block|not 24/7',stream['name'],re.I):continue
            # Never merge a generic country list by name alone, or accept a new CDN.
            if len(by_root[root])>1 and normalized_name(stream['name'])!=normalized_name(c['title']):continue
            dest=found.setdefault(c['id'],{})
            if stream['url'] not in dest:
                dest[stream['url']]={**stream,'id':c['id'],'source':'Free-TV'}
                added+=1
        if root not in by_root and len(known_roots.get(root,[]))==1 and eligible(stream):
            ident=known_roots[root][0]
            dest=found[ident]
            existing=next(iter(dest.values()))
            if eligible(existing) and stream['url'] not in dest:
                dest[stream['url']]={**stream,'id':ident,'genre':existing['genre'],'source':'Free-TV'}
                added+=1
        if re.search(r'^(?:6ter|télé.?québec|tele.?quebec|noovo|cpac|unis tv|tva)(?:\b|$)',stream['name'],re.I) and (root.endswith(('.ca','.fr')) or 'noovo' in stream['name'].casefold()):
            reviewed.append((stream['name'],stream['id'],urlparse(stream['url']).hostname or '', 'Source communautaire — contrôle des droits et réception requis'))
    return added,reviewed

def probe(url):
    try:
        p=subprocess.run(['ffprobe','-v','error','-rw_timeout','7000000','-analyzeduration','2500000','-probesize','1000000','-show_entries','stream=codec_type,codec_name,width,height','-of','json',url],capture_output=True,text=True,timeout=15)
        streams=json.loads(p.stdout or '{}').get('streams',[])
        video=[x for x in streams if x.get('codec_type')=='video' and x.get('width',0)>0 and x.get('height',0)>0]
        audio=any(x.get('codec_type')=='audio' and x.get('codec_name') for x in streams)
        if p.returncode==0 and video and audio:
            x=max(video,key=lambda x:(x.get('height',0),x.get('width',0)));return ('OK',f"{x.get('width')}x{x.get('height')}")
        return ('Échec','Pistes vidéo/audio non confirmées')
    except subprocess.TimeoutExpired:return ('Échec','Délai dépassé')
    except (ValueError,OSError):return ('Échec','Analyse impossible')
def sd_variant(url,body):
    """Pick a real low-bandwidth HLS variant on the same provider host."""
    options=[]; meta=None
    for line in body.splitlines():
        line=line.strip()
        if line.startswith('#EXT-X-STREAM-INF:'):
            meta=line
        elif meta and line and not line.startswith('#'):
            u=urljoin(url,line)
            if urlparse(u).scheme=='https' and urlparse(u).hostname==urlparse(url).hostname and not urlparse(u).username:
                r=re.search(r'RESOLUTION=(\d+)x(\d+)',meta)
                b=re.search(r'(?:^|,)BANDWIDTH=(\d+)',meta.split(':',1)[-1])
                h=int(r[2]) if r else 0
                if 0<h<=720:options.append((h,int(b[1]) if b else 0,u))
            meta=None
    return min(options)[2] if options else None
def probe_reliable(url):
    status,detail=probe(url)
    if status=='OK':return status,detail,url
    if '.m3u8' not in urlparse(url).path.lower():return status,detail,url
    try:
        with urlopen(Request(url,headers={'User-Agent':'BernyTV/1.0'}),timeout=4) as r:
            if urlparse(r.geturl()).hostname!=urlparse(url).hostname:return status,detail,url
            body=r.read(256000).decode('utf-8-sig')
        alternative=sd_variant(url,body)
        if alternative and alternative!=url:
            st,dt=probe(alternative)
            if st=='OK':return st,dt,alternative
    except (OSError,ValueError):pass
    return status,detail,url
# Keep the internal discovery taxonomy stable; expose only the approved group names.
DISPLAY_GROUPS = {'00A Favoris - Français': '00 Favoris (Français)', '00B Favorites - English': '00 Favoris (Anglais)', '00C Favoritos - Español': '00 Favoris (Espagnol)', '01 Québec - À tester': '100 Chaînes à tester', '02 Canada - À tester': '100 Chaînes à tester', '03 Actualités - Français': '07 Actualités', '04 News - English': '07 Actualités', '05 Español - Noticias y cultura': '07 Actualités', '06 Documentaires - Culture': '10 Documentaires et culture', '07 Musique - Concerts': '11 Musique et concerts', '08 Sports': '09 Sports', '09 Jeunesse': '13 Jeunesse', '11 Televisión - Español': '06 Monde hispanophone', '12 Cuisine - Voyages': '12 Cuisine et voyages', '13 Cinéma - Français': '08 Cinéma et séries', '14 Movies - English': '08 Cinéma et séries', '15 Cine - Español': '08 Cinéma et séries', '16 Séries - Français': '08 Cinéma et séries', '17 Series - English': '08 Cinéma et séries', '18 Series - Español': '08 Cinéma et séries', '19 Entertainment - English': '05 Monde anglophone', '05 Télévision (Anglais)': '05 Monde anglophone', '06 Télévision (Espagnol)': '06 Monde hispanophone', '08 Cinéma et séries (Français)': '08 Cinéma et séries', '09 Cinéma et séries (Anglais)': '08 Cinéma et séries', '10 Cinéma et séries (Espagnol)': '08 Cinéma et séries', '11 Sports': '09 Sports', '12 Documentaires et culture': '10 Documentaires et culture', '13 Musique et concerts': '11 Musique et concerts', '14 Cuisine et voyages': '12 Cuisine et voyages', '15 Jeunesse': '13 Jeunesse'}
CINEMA_PROVIDERS=['Rakuten','Roku','Samsung TV Plus','Sony One','Xumo','Vizio','Plex','Pluto TV','Tubi','Publica','RTVE','Autres sources']
GROUP_ORDER = ['00 Favoris','01 Québec','02 Canada','03 France','04 Francophonie mondiale','05 Monde anglophone','06 Monde hispanophone','07 Actualités'] + ['08 Cinéma et séries - '+n for n in CINEMA_PROVIDERS] + ['09 Sports','10 Documentaires et culture','11 Musique et concerts','12 Cuisine et voyages','13 Jeunesse','100 Chaînes à tester']
def cinema_provider(r):
    # Endpoint labels are distribution evidence, not proof of Canadian catalogue availability.
    host=(urlparse(r.get('url','')).hostname or '').lower()
    title=r.get('title',r.get('name',''))
    if re.match(r'Sony (?:One|Canal)\b',title,re.I):return 'Sony One'
    if host.endswith('.delivery.roku.com'):return 'Roku'
    if host.endswith('.tubi.video'):return 'Tubi'
    if host.endswith('.samsungtv.plus'):return 'Samsung TV Plus'
    if host.endswith('.pluto.tv'):return 'Pluto TV'
    if host.endswith('.plex.tv'):return 'Plex'
    if host.endswith('.rtve.es'):return 'RTVE'
    if host.endswith('.getpublica.com'):return 'Publica'
    if host.endswith(('.amagi.tv','.wurl.tv','.wurl.com','.otteravision.com')):
        for token,provider in [('rakuten','Rakuten'),('roku','Roku'),('samsung','Samsung TV Plus'),('xumo','Xumo'),('vizio','Vizio'),('plex','Plex'),('pluto','Pluto TV'),('tubi','Tubi')]:
            if re.search(r'(?:^|[.-])'+token+r'(?:[.-]|au|mexico|uk|us|ca|gb|es|fr|de|$)',host):return provider
    return 'Autres sources'
def display_group(r):
    group=r['group']
    if group.startswith('00') and ('Favoris' in group or 'Favorites' in group or 'Favoritos' in group):return '00 Favoris'
    if group in GROUP_ORDER:return group
    mapped=DISPLAY_GROUPS.get(group,group)
    if mapped=='08 Cinéma et séries':return '08 Cinéma et séries - '+cinema_provider(r)
    if mapped!=group:return mapped
    if group.startswith('01 Québec'):return '01 Québec'
    if group.startswith('02 Canada'):return '02 Canada'
    if group=='10 Télévision - Français':
        country=r.get('id','').split('@')[0].rsplit('.',1)[-1].lower()
        if country=='ca':return '01 Québec'
        if country=='fr' and not r.get('id','').lower().startswith('tv5monde'):return '03 France'
        return '04 Francophonie mondiale'
    return group
def group_rank(r):
    group=display_group(r)
    return GROUP_ORDER.index(group) if group in GROUP_ORDER else len(GROUP_ORDER)

def publication_entries(results):
    """Geographic access cannot be verified by a foreign GitHub runner."""
    entries=[]; seen=set()
    for r in results:
        if not r.get('url') or r['url'] in seen:continue
        if r['status'] in ('OK','Confirmé localement','Panne temporaire'):
            entries.append(r)
        elif r.get('regional') and r['status']=='À tester au Canada':
            group='100 Chaînes à tester'
            entries.append({**r,'group':group,'original_group':r['group']})
        else:continue
        seen.add(r['url'])
    return entries
def quote(s):return str(s).replace('"',"'").replace('\r',' ').replace('\n',' ')
def write_playlist(path, entries, epg):
    header='#EXTM3U'+(f' x-tvg-url="{quote(epg)}"' if epg else '')
    lines=[header]
    for r in sorted(entries,key=group_rank):
        group=display_group(r)
        r={**r,'original_group':r.get('original_group') or (r['group'] if group!=r['group'] else ''),'group':group}
        original=f' x-fluxora-category="{quote(r["original_group"])}"' if r.get('original_group') else ''
        location=f' x-fluxora-location="{quote(r["location"])}"' if r.get('location') else ''
        source=f' x-fluxora-source="{quote(r["source"])}"' if r.get('source') else ''
        lines += [f'#EXTINF:-1 tvg-id="{quote(r["id"])}" tvg-name="{quote(r["title"])}" tvg-logo="{quote(r["logo"])}" group-title="{quote(r["group"])}"{original}{location}{source},{quote(r["title"])}',r['url']]
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
# Registered FAST delivery platforms only; never trust an entire generic CDN,
# link resolver, IP address, or paid IPTV host. Community sources can still be
# wrong; these rules reduce risk without guaranteeing licensing or Canadian access.
FAST_SUFFIXES=('.amagi.tv','.wurl.com','.wurl.tv','.otteravision.com','.frequency.stream')
FAST_EXACT={'lotus.stingray.com','aegis-cloudfront-1.tubi.video','channels.trace.plus','stream-us-east-1.getpublica.com','live-manifest.production-public.tubi.io','sis-global.prod.samsungtv.plus','rtvelivestream.rtve.es','rtvelivestream-rtveplayplus.rtve.es','ztnr.rtve.es','live.france24.com','africa24.vedge.infomaniak.com'}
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
def favorite_groups(entries, preferences, limit=25):
    """Add shortcuts to favorites; keep full original categories. Same stable TVG ID for EPG."""
    by_id={r['id']:r for r in entries}
    selected=set(); front=[]; standalone=[]
    for group, choices in preferences.items():
        count=0
        for choice in choices:
            ident=choice['id']; r=by_id.get(ident)
            if not r or ident in selected or r.get('status') not in ('OK','Confirmé localement'):
                continue
            item={**r,'original_group':r['group'],'group':'00 Favoris','location':choice['location']}
            front.append(item)
            standalone.append({**item,'title':r['title']+' — '+choice['location'].replace(',',' ·')})
            selected.add(ident); count+=1
            if count>=limit:break
    return front+list(entries),standalone

def regional_shortcuts(entries):
    items=[]
    for r in entries:
        if r['group']!='100 Chaînes à tester':continue
        origin=r.get('original_group','')
        if origin.startswith(('01 Québec','02 Canada')):
            items.append({**r,'group':origin,'title':r['title']+' — À tester'})
    return items

def write_favorites(out, entries, epg):
    prefs=json.loads((BASE/'favorites.json').read_text(encoding='utf-8'))
    main, fav=favorite_groups(entries,prefs)
    write_playlist(out/'BERNY-TV.m3u',main+regional_shortcuts(entries),epg)
    write_playlist(out/'BERNY-TV-FAVORIS.m3u',fav,epg)
    return fav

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
    # General channels offered by the existing reviewed FAST hosts.
    if "General" in tags:return ["10 Télévision - Français","19 Entertainment - English","11 Televisión - Español"][idx]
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
GUIDE_URL='https://epg.kanya.io/us/guide.xml'
def size(detail):
    m=re.fullmatch(r'(\d+)x(\d+)',detail or '')
    return (int(m[2]),int(m[1])) if m else (0,0)
def advertised(name):
    m=re.search(r'\((\d{3,4})[pi]\)',name)
    return int(m[1]) if m else 2160 if '(4K)' in name else 0
def digest(url):
    return hashlib.sha256(url.encode()).hexdigest()
def load_local_report(path):
    report={}
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                try:
                    date=datetime.fromisoformat(row['tested_utc'])
                    if timedelta(0)<=datetime.now(timezone.utc)-date<=timedelta(days=14):
                        report[(row['id'],row['url_sha256'])]=row
                except (ValueError,TypeError,KeyError):pass
    return report
def epg_ids(raw):
    # Validate exact IDs and future programmes, not names or stale schedules.
    if raw[:2]==b'\x1f\x8b':
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:raw=f.read(64_000_001)
    if len(raw)>64_000_000:raise ValueError('Guide trop volumineux')
    root=ET.fromstring(raw)
    if root.tag!='tv':raise ValueError('XMLTV invalide')
    ids={c.get('id') for c in root.findall('channel')}
    active=set()
    now=datetime.now(timezone.utc)
    for programme in root.findall('programme'):
        try:
            stop=datetime.strptime(programme.get('stop',''),'%Y%m%d%H%M%S %z')
        except ValueError:continue
        if now<stop<=now+timedelta(days=14):active.add(programme.get('channel'))
    return ids & active
def verify_epg(url,channel_ids):
    try:
        with urlopen(Request(url,headers={'User-Agent':'BernyTV/1.0'}),timeout=25) as f:raw=f.read(64_000_001)
        matched=epg_ids(raw)&set(channel_ids)
        print(f'EPG : {len(matched)} identifiants avec horaires à venir.')
        return (url,matched) if matched else ('',set())
    except Exception as exc:
        print('EPG non vérifié : '+type(exc).__name__)
        return '',set()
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
    ap.add_argument('--local-report',default=str(BASE/'montreal-local.csv'),help='Optional recent Montréal test report (no private network information)')
    ap.add_argument('--plan',action='store_true',help='List candidates without probing or publishing')
    args=ap.parse_args()
    if not args.plan and not __import__('shutil').which('ffprobe'):sys.exit('ffprobe requis')
    config=json.loads((BASE/'channels.json').read_text(encoding='utf-8'))
    found={}; by_language={k:set() for k in ('fra','eng','spa')}
    loaded=0
    for source in SOURCES:
        try: body=load(source,args.cached);loaded+=1
        except (OSError,ValueError) as exc:
            print('Source indisponible : '+source+' ('+type(exc).__name__+')');continue
        for stream in parse(body):
            if stream['id'] and stream['url'].startswith('https://'):
                found.setdefault(stream['id'],{})[stream['url']]={**stream,'source':'IPTV-org'}
                if source.startswith('languages/'):by_language[source.split('/')[-1]].add(stream['id'])
    if not loaded:sys.exit("Aucune source disponible : listes existantes conservées.")
    try:
        tdt_body=load_tdt(args.cached)
    except (OSError,ValueError) as exc:
        print('TDTChannels indisponible : '+type(exc).__name__+' ; catalogue revu en secours')
        tdt_body=''
    tdt_variants=merge_tdt(tdt_body,found,config)
    print(f'TDTChannels : {tdt_variants} liens complémentaires candidats')
    try:
        free_body=load_free_tv(args.cached)
    except (OSError,ValueError) as exc:
        print('Free-TV indisponible : '+type(exc).__name__);free_body=''
    free_variants,reviewed=merge_free_tv(free_body,found,config)
    print(f'Free-TV : {free_variants} alternatives sur hôtes déjà approuvés')
    added=discover(found,by_language,config)
    config+=added
    out=Path(args.output)
    prior,counts=previous_state(out)
    local_report=load_local_report(Path(args.local_report))
    known_roots={c['id'].split('@')[0] for c in config}
    for ident,old in prior.items():
        if ident.split('@')[0] not in known_roots and eligible(old) and re.match(r'^(0[3-9]|1[0-9]) ',old['genre']):
            config.append(dict(id=ident,title=old['name'],group=old['genre'],hosts=[urlparse(old['url']).hostname],auto=True))
            known_roots.add(ident.split('@')[0])
    # Stable order: curated first inside each category, automatic names alphabetical.
    config.sort(key=lambda c:(c['group'][:2], bool(c.get('auto')), c['title'].casefold() if c.get('auto') else ''))
    if args.plan:
        from collections import Counter
        print(json.dumps(dict(total=len(config),automatic=len(added),tdt_variants=tdt_variants,groups=Counter(c['group'] for c in config)),ensure_ascii=False,indent=2))
        return
    out.mkdir(parents=True,exist_ok=True)
    with (out/'discovery-review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Chaîne','ID source','Hôte','État']);w.writerows(reviewed)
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
            # Prefer local success, then advertised HD and previously working endpoint.
        available.sort(key=lambda a:(local_report.get((c['id'],digest(a['url'])),{}).get('status')!='OK',a['url']!=(prev or {}).get('url'),not a.get('source','').startswith(('TDTChannels','Free-TV')),advertised(a['name']) or 720))
        if len(available)>MAX_CANDIDATES:
            # Keep previous endpoint, then strongest candidate; try up to six reviewed variants.
            available[1:]=sorted(available[1:],key=lambda a:(local_report.get((c['id'],digest(a['url'])),{}).get('status')!='OK',not a.get('source','').startswith(('TDTChannels','Free-TV')),advertised(a['name']) or 720))
        candidates.append({**c,'available':available[:MAX_CANDIDATES]})
    def check(c):
        if not c['available']:return {**c,'status':'Absent','detail':'Source non trouvée ou hôte modifié'}
        tested=[]
        for s in c['available']:
            local=local_report.get((c['id'],digest(s['url'])),{})
            if c.get('regional') and not args.local:
                status='Confirmé localement' if local.get('status')=='OK' or (c.get('local_confirmed') and s['url'] in c.get('direct',[])) else 'À tester au Canada'
                detail=local.get('resolution') or ('Lecture confirmée par utilisateur '+c['local_confirmed'] if c.get('local_confirmed') else 'Région Canada; validation locale requise')
            else:
                status,detail,final_url=probe_reliable(s['url'])
                s={**s,'url':final_url}
                if not args.local and status!='OK' and local.get('status')=='OK':
                    status,detail='Confirmé localement',local.get('resolution','')
            result={**c,**s,'status':status,'detail':detail,'local':local.get('status','Non testé')}
            tested.append(result)
            if not args.local and status in ('OK','Confirmé localement'):break
        # Confirmed local reception outweighs remote-only success; then choose actual height/width.
        successes=[x for x in tested if x['status'] in ('OK','Confirmé localement')]
        best=max(successes,key=lambda x:x.get('local')=='OK') if successes else tested[0]
        if args.local:
            best={**best,'local_tests':[(x['id'],digest(x['url']),x['status'],x['detail']) for x in tested]}
        return best
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(args.workers,20))) as pool:
        results=list(pool.map(check,candidates))
    if args.local:
        with (out/'montreal-local.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['id','url_sha256','tested_utc','status','resolution'])
            stamp=datetime.now(timezone.utc).isoformat()
            for r in results:
                w.writerows((ident,h,stamp,status,detail) for ident,h,status,detail in r.get('local_tests',[]))
    # Grace period: do not delete a formerly validated channel on a single outage.
    # Preserve only a previous authorized endpoint, never invent or proxy a stream.
    for r in results:
        ident=r['id']; old=prior.get(ident)
        r['failures']=0 if r['status'] in ('OK','Confirmé localement','À tester au Canada') else counts.get(ident,0)+1
        if not args.local and r['failures'] and r['failures']<=2 and old and (urlparse(old['url']).hostname in r['hosts'] or (not r.get('regional') and eligible(old))):
            r.update(url=old['url'],logo=old['logo'],source=old.get('source') or r.get('source',''),status='Panne temporaire',detail='Ancien flux conservé : '+str(r['failures'])+'/2 échecs')
    regional=[r for r in results if r.get('regional') and r.get('url')]
    verified=publication_entries(results)
    if not args.local and prior and len(verified)<len(prior)*0.75:
        sys.exit('Trop grande baisse de couverture : publication annulée, listes précédentes conservées.')
    epg,guide_matches=verify_epg(os.environ.get('EPG_URL',GUIDE_URL),[r['id'] for r in verified])
    # Do not manufacture schedules or rename stable channel identifiers.
    # Preserve last verified guide link on transient guide outage.
    if not epg and (out/'BERNY-TV.m3u').exists():
        old_header=(out/'BERNY-TV.m3u').read_text(encoding='utf-8-sig').splitlines()[0]
        if f'x-tvg-url="{GUIDE_URL}"' in old_header:epg=GUIDE_URL
    if verified and (any(r["status"] in ("OK","Confirmé localement","Panne temporaire") for r in verified) or not (out/"BERNY-TV.m3u").exists()):write_favorites(out,verified,epg)
    elif args.local:write_favorites(out,[],epg)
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
        w=csv.writer(f);w.writerow(['Chaîne','Groupe','Statut','Détail','ID','Échecs consécutifs','Origine','EPG vérifié','Test Montréal'])
        w.writerows((r['title'],display_group({**r,'group':'100 Chaînes à tester'}) if r['status']=='À tester au Canada' else display_group(r),r['status'],r['detail'],r['id'],r['failures'],r.get('source') or ('Découverte FAST' if r.get('auto') else 'Sélection'),'Oui' if r['id'] in guide_matches else 'Non confirmé',r.get('local','Non testé')) for r in results)
    from collections import Counter
    print(dict(Counter(r['status'] for r in results)))
    print(f'{len(verified)} chaînes dans BERNY-TV.m3u; {len(added)} découvertes / ajouts; {len(results)} candidates.')
if __name__=='__main__':main()


