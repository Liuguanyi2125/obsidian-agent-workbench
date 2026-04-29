#!/usr/bin/env python3
import hashlib, json, re, time, urllib.parse, urllib.request
from pathlib import Path

MIXIN_KEY_ENC_TAB = [46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
MID=2422514
TARGET='PPT图表篇'
OUT=Path('outputs/bili_ppt_charts_collection.json')

def get_json(url, referer='https://www.bilibili.com/'):
    req=urllib.request.Request(url, headers={'User-Agent':UA,'Referer':referer,'Origin':'https://space.bilibili.com'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def mixin_key():
    data=get_json('https://api.bilibili.com/x/web-interface/nav')
    w=data['data']['wbi_img']
    raw=w['img_url'].rsplit('/',1)[-1].split('.')[0]+w['sub_url'].rsplit('/',1)[-1].split('.')[0]
    return ''.join(raw[i] for i in MIXIN_KEY_ENC_TAB)[:32]

def signed(params):
    key=mixin_key()
    p={k:str(v) for k,v in params.items() if v is not None}
    p['wts']=str(int(time.time()))
    p={k:re.sub(r"[!'()*]",'',v) for k,v in p.items()}
    query=urllib.parse.urlencode(sorted(p.items()))
    p['w_rid']=hashlib.md5((query+key).encode()).hexdigest()
    return urllib.parse.urlencode(sorted(p.items()))

def api(endpoint, params):
    url=endpoint+'?'+signed(params)
    data=get_json(url, referer=f'https://space.bilibili.com/{MID}/lists')
    if data.get('code')!=0:
        raise RuntimeError(f'{endpoint} failed: {data}')
    return data['data']

seasons=api('https://api.bilibili.com/x/polymer/web-space/seasons_series_list', {'mid':MID,'page_num':1,'page_size':20,'web_location':'333.999'})['items_lists']['seasons_list']
print('seasons:', len(seasons))
for s in seasons:
    meta=s['meta']
    print(meta['season_id'], meta['name'], 'total=', meta['total'])

target=None
for s in seasons:
    meta=s['meta']
    if TARGET in meta.get('title','') or TARGET in meta.get('name',''):
        target=meta
        break
if not target:
    raise SystemExit('Target collection not found')
season_id=target['season_id']
print('\nTARGET', season_id, target['name'], 'total', target['total'])

archives=[]
page=1
while True:
    data=api('https://api.bilibili.com/x/polymer/web-space/seasons_archives_list', {'mid':MID,'season_id':season_id,'sort_reverse':'false','page_num':page,'page_size':30,'web_location':'333.999'})
    page_info=data['page']
    batch=data.get('archives') or data.get('items') or []
    archives.extend(batch)
    print('page', page, 'got', len(batch), 'total', page_info.get('total'))
    if len(archives) >= page_info.get('total', len(archives)) or not batch:
        break
    page += 1

result={'mid':MID,'season_id':season_id,'collection':target,'videos':[{'index':i+1,'aid':v.get('aid'),'bvid':v.get('bvid'),'title':v.get('title'),'duration':v.get('duration'),'url':f"https://www.bilibili.com/video/{v.get('bvid')}/"} for i,v in enumerate(archives)]}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print('\nSaved', OUT.resolve())
for v in result['videos']:
    print(f"{v['index']:02d}. {v['bvid']} {v['duration']}s {v['title']}")
