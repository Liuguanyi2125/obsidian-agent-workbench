#!/usr/bin/env python3
import importlib.util, json, urllib.parse, urllib.request, re, hashlib, time
TAB=[46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
def get(url, ref='https://www.bilibili.com/'):
 req=urllib.request.Request(url,headers={'User-Agent':UA,'Referer':ref,'Origin':'https://www.bilibili.com'})
 with urllib.request.urlopen(req,timeout=20) as r: return json.load(r)
def mk():
 d=get('https://api.bilibili.com/x/web-interface/nav')
 w=d['data']['wbi_img']; raw=w['img_url'].rsplit('/',1)[-1].split('.')[0]+w['sub_url'].rsplit('/',1)[-1].split('.')[0]
 return ''.join(raw[i] for i in TAB)[:32]
def sign(p):
 p={k:str(v) for k,v in p.items()}; p['wts']=str(int(time.time()))
 p={k:re.sub(r"[!'()*]",'',v) for k,v in p.items()}
 q=urllib.parse.urlencode(sorted(p.items()))
 p['w_rid']=hashlib.md5((q+mk()).encode()).hexdigest()
 return urllib.parse.urlencode(sorted(p.items()))
for bvid in ['BV1xQUNYWEw2','BV1ZjUHYHETD']:
 view=get('https://api.bilibili.com/x/web-interface/view?bvid='+bvid, f'https://www.bilibili.com/video/{bvid}/')
 cid=view['data']['cid']
 print('\n', bvid, view['data']['title'], cid)
 for ep in ['https://api.bilibili.com/x/player/wbi/v2','https://api.bilibili.com/x/player/v2']:
  url=ep+'?'+sign({'bvid':bvid,'cid':cid})
  try:
   data=get(url, f'https://www.bilibili.com/video/{bvid}/')
   print(ep, data.get('code'), data.get('message'))
   sub=(data.get('data') or {}).get('subtitle')
   print(json.dumps(sub, ensure_ascii=False)[:1200])
  except Exception as e: print('ERR',ep,type(e).__name__,e)
