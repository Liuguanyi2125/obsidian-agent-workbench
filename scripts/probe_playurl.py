#!/usr/bin/env python3
import hashlib,json,re,time,urllib.parse,urllib.request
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
bvid='BV1xQUNYWEw2'
view=get('https://api.bilibili.com/x/web-interface/view?bvid='+bvid, f'https://www.bilibili.com/video/{bvid}/')
print('view', view['code'], view['data']['title'], view['data']['cid'])
cid=view['data']['cid']
for fnval in [16,4048,80]:
 params={'bvid':bvid,'cid':cid,'qn':80,'fnval':fnval,'fnver':0,'fourk':1}
 url='https://api.bilibili.com/x/player/wbi/playurl?'+sign(params)
 print('\nplayurl fnval',fnval)
 data=get(url, f'https://www.bilibili.com/video/{bvid}/')
 print('code',data.get('code'),data.get('message'))
 d=data.get('data') or {}
 print('accept', d.get('accept_quality'), d.get('accept_description'))
 if 'dash' in d:
  print('videos', [(v.get('id'),v.get('width'),v.get('height'),v.get('codecs'),len(v.get('baseUrl',''))) for v in d['dash'].get('video',[])[:8]])
  print('audios', [(a.get('id'),a.get('codecs'),len(a.get('baseUrl',''))) for a in d['dash'].get('audio',[])[:5]])
 if 'durl' in d:
  print('durl', [(x.get('size'),x.get('url')[:60]) for x in d.get('durl',[])[:2]])
