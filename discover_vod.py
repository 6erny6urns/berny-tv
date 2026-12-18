#!/usr/bin/env python3
"""Conservative VOD discovery from Wikidata and Commons. No scraping commercial players."""
import csv,json,re,subprocess,concurrent.futures
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import Request,urlopen
BASE=Path(__file__).resolve().parent
UA='FluxoraDiscovery/1.0 (https://github.com/6erny6urns/berny-tv)'
LICENSES={'cc-by-4.0','cc-by-3.0','cc-by-2.5','cc-by-sa-4.0','cc-by-sa-3.0','cc-by-sa-2.5','cc-zero','cc0'}
QUERY="""SELECT DISTINCT ?film ?filmLabel ?video WHERE {
 ?film wdt:P31 wd:Q11424; wdt:P10 ?video; wdt:P364 ?lang.
 VALUES ?lang {wd:Q150 wd:Q1860 wd:Q1321}
 SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en,es". }
} LIMIT 500"""
def get(url,params):
    with urlopen(Request(url+'?'+urlencode(params),headers={'User-Agent':UA,'Accept':'application/json'}),timeout=45) as r:
        return json.loads(r.read(20_000_000))
def metadata(title):
    d=get('https://commons.wikimedia.org/w/api.php',dict(action='query',format='json',prop='imageinfo',iiprop='url|mime|extmetadata',titles='File:'+title))
    p=next(iter(d['query']['pages'].values()))
    return p.get('imageinfo',[{}])[0]
def check(row):
    label=row['filmLabel']['value']; url=row['video']['value']
    from urllib.parse import unquote
    name=unquote(urlparse(url).path.split('/')[-1])
    try:
        m=metadata(name); vals=m.get('extmetadata',{})
        license=vals.get('License',{}).get('value','').lower()
        direct=m.get('url',''); link=m.get('descriptionurl','')
        if license not in LICENSES or urlparse(direct).hostname!='upload.wikimedia.org' or not direct.startswith('https://') or m.get('mime') not in ('video/webm','video/mp4','video/ogg'):
            return (label,license,link,'Non retenu : licence ou format non confirmé','',0)
        proc=subprocess.run(['ffprobe','-v','error','-rw_timeout','8000000','-show_entries','format=duration:stream=codec_type','-of','json',direct],capture_output=True,text=True,timeout=22)
        d=json.loads(proc.stdout or '{}'); duration=float(d.get('format',{}).get('duration',0))
        kinds={s.get('codec_type') for s in d.get('streams',[])}
        if proc.returncode or duration<2400 or not {'video','audio'}<=kinds:
            return (label,license,link,'Non retenu : durée ou pistes non confirmées','',0)
        return (label,license,link,'OK',direct,int(duration))
    except Exception as exc:return (label,'','','Non testé : '+type(exc).__name__,'',0)
def main():
    rows=get('https://query.wikidata.org/sparql',{'query':QUERY,'format':'json'})['results']['bindings']
    unique={}
    for r in rows:unique.setdefault(r['video']['value'],r)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results=list(pool.map(check,list(unique.values())[:160]))
    with (BASE/'vod-review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Film','Licence','Attribution et source','Statut','Durée secondes'])
        w.writerows((title,license,link,status,duration) for title,license,link,status,url,duration in results)
    good={r[4]:r for r in results if r[3]=='OK'}
    path=BASE/'BERNY-TV-VOD.m3u'
    if len(good)<=50:
        print(f'{len(good)} films longs vérifiés; seuil >50 non atteint, aucune nouvelle playlist publiée.')
        # Retain only if existing known list remains independently verified; do not replace with stale links.
        return
    lines=['#EXTM3U']
    for title,license,link,status,url,duration in sorted(good.values(),key=lambda r:r[0].casefold()):
        title=re.sub(r'[\r\n"]',' ',title)
        lines.extend([f'#EXTINF:{duration} group-title="Films — Wikimedia Commons" x-fluxora-license="{license}" x-fluxora-source="{link}",{title}',url])
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'{len(good)} films vérifiés, playlist VOD actualisée.')
if __name__=='__main__':main()
