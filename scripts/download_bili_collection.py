#!/usr/bin/env python3
import hashlib, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

TAB=[46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
ROOT=Path('outputs/bili_ppt_charts')
VIDEOS=ROOT/'videos'
RAW=ROOT/'raw'
META=Path('outputs/bili_ppt_charts_collection.json')
FFMPEG=os.path.expanduser('~/Library/Application Support/bilibili/ffmpeg/ffmpeg')


def safe(s):
    s=re.sub(r'[\\/:*?"<>|]+','_',s)
    s=re.sub(r'\s+',' ',s).strip()
    return s[:90]

def get_json(url, ref='https://www.bilibili.com/'):
    req=urllib.request.Request(url, headers={'User-Agent':UA,'Referer':ref,'Origin':'https://www.bilibili.com'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def mixin_key():
    data=get_json('https://api.bilibili.com/x/web-interface/nav')
    w=data['data']['wbi_img']
    raw=w['img_url'].rsplit('/',1)[-1].split('.')[0]+w['sub_url'].rsplit('/',1)[-1].split('.')[0]
    return ''.join(raw[i] for i in TAB)[:32]

def sign(params):
    p={k:str(v) for k,v in params.items() if v is not None}
    p['wts']=str(int(time.time()))
    p={k:re.sub(r"[!'()*]",'',v) for k,v in p.items()}
    q=urllib.parse.urlencode(sorted(p.items()))
    p['w_rid']=hashlib.md5((q+mixin_key()).encode()).hexdigest()
    return urllib.parse.urlencode(sorted(p.items()))

def download(url, path, ref):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 1024*64:
        return
    tmp=path.with_suffix(path.suffix+'.part')
    req=urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Referer': ref,
        'Origin': 'https://www.bilibili.com',
        'Accept': '*/*',
    })
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp,'wb') as f:
        total=int(r.headers.get('Content-Length') or 0)
        done=0
        last=0
        while True:
            chunk=r.read(1024*1024)
            if not chunk: break
            f.write(chunk); done += len(chunk)
            if total and done-last > max(total//10, 1024*1024*8):
                print(f'      {done/1024/1024:.1f}/{total/1024/1024:.1f} MiB')
                last=done
    tmp.replace(path)

def playurl(bvid, cid):
    params={'bvid':bvid,'cid':cid,'qn':80,'fnval':4048,'fnver':0,'fourk':1}
    url='https://api.bilibili.com/x/player/wbi/playurl?'+sign(params)
    data=get_json(url, f'https://www.bilibili.com/video/{bvid}/')
    if data.get('code') != 0:
        raise RuntimeError(f'playurl failed {bvid}: {data}')
    return data['data']

def best_video(videos):
    return max(videos, key=lambda x: (x.get('height') or 0, x.get('width') or 0, x.get('bandwidth') or 0))

def best_audio(audios):
    return max(audios, key=lambda x: (x.get('bandwidth') or 0, x.get('id') or 0))

VIDEOS.mkdir(parents=True, exist_ok=True); RAW.mkdir(parents=True, exist_ok=True)
collection=json.loads(META.read_text(encoding='utf-8'))
outputs=[]
for item in collection['videos']:
    idx=item['index']; bvid=item['bvid']; title=item['title']; cid=None
    out=VIDEOS/f"{idx:02d}-{bvid}-{safe(title)}.mp4"
    outputs.append(str(out.resolve()))
    if out.exists() and out.stat().st_size > 1024*128:
        print(f'[{idx:02d}] exists: {out.name}')
        continue
    print(f'[{idx:02d}] {bvid} {title}')
    view=get_json('https://api.bilibili.com/x/web-interface/view?bvid='+bvid, f'https://www.bilibili.com/video/{bvid}/')
    if view.get('code') != 0:
        raise RuntimeError(f'view failed {bvid}: {view}')
    cid=view['data']['cid']
    data=playurl(bvid, cid)
    dash=data.get('dash') or {}
    raw_base=RAW/f"{idx:02d}-{bvid}"
    if dash.get('video') and dash.get('audio'):
        v=best_video(dash['video']); a=best_audio(dash['audio'])
        print(f"    video: {v.get('id')} {v.get('width')}x{v.get('height')} {v.get('codecs')}  audio: {a.get('id')} {a.get('codecs')}")
        vpath=raw_base.with_suffix('.video.m4s')
        apath=raw_base.with_suffix('.audio.m4s')
        download(v.get('baseUrl') or v.get('base_url'), vpath, f'https://www.bilibili.com/video/{bvid}/')
        download(a.get('baseUrl') or a.get('base_url'), apath, f'https://www.bilibili.com/video/{bvid}/')
        cmd=[FFMPEG,'-y','-i',str(vpath),'-i',str(apath),'-c','copy',str(out)]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elif data.get('durl'):
        d=max(data['durl'], key=lambda x: x.get('size') or 0)
        print(f"    combined durl: {d.get('size', 0)/1024/1024:.1f} MiB")
        src=raw_base.with_suffix('.combined.mp4')
        download(d.get('url'), src, f'https://www.bilibili.com/video/{bvid}/')
        cmd=[FFMPEG,'-y','-i',str(src),'-c','copy',str(out)]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    else:
        raise RuntimeError(f'no downloadable video/audio for {bvid}')
    print(f'    saved: {out}')

(ROOT/'downloaded_videos.txt').write_text('\n'.join(outputs)+'\n', encoding='utf-8')
print('\nDownloaded/available videos:')
for p in outputs: print(p)
