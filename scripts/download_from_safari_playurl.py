#!/usr/bin/env python3
import json, os, re, subprocess, urllib.request
from pathlib import Path

UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
ROOT=Path('/Users/fangyuan/Documents/New project')
OUTROOT=ROOT/'outputs/bili_ppt_charts'
VIDEOS=OUTROOT/'videos'
RAW=OUTROOT/'raw_safari'
PLAY=OUTROOT/'safari_playurl'
META=ROOT/'outputs/bili_ppt_charts_collection.json'
FFMPEG=os.path.expanduser('~/Library/Application Support/bilibili/ffmpeg/ffmpeg')
TARGETS={'BV1GGUsYQEP5','BV11PUWYMEnH','BV1r7UxYTEY2','BV1pcSAYCEVR','BV1YzSwYZEaM'}

def safe(s):
    s=re.sub(r'[\\/:*?"<>|]+','_',s)
    s=re.sub(r'\s+',' ',s).strip()
    return s[:90]

def best_video(videos):
    return max(videos, key=lambda x: (x.get('height') or 0, x.get('width') or 0, x.get('bandwidth') or 0))

def best_audio(audios):
    return max(audios, key=lambda x: (x.get('bandwidth') or 0, x.get('id') or 0))

def download(url, path, ref):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.part')
    if tmp.exists():
        tmp.unlink()
    req=urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Referer': ref,
        'Origin': 'https://www.bilibili.com',
        'Accept': '*/*',
    })
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp,'wb') as f:
        total=int(r.headers.get('Content-Length') or 0)
        done=0; last=0
        while True:
            chunk=r.read(1024*1024)
            if not chunk: break
            f.write(chunk); done += len(chunk)
            if total and done-last >= max(total//5, 1024*1024*8):
                print(f'      {done/1024/1024:.1f}/{total/1024/1024:.1f} MiB')
                last=done
    tmp.replace(path)

collection=json.loads(META.read_text(encoding='utf-8'))
items=[x for x in collection['videos'] if x['bvid'] in TARGETS]
RAW.mkdir(parents=True, exist_ok=True)
VIDEOS.mkdir(parents=True, exist_ok=True)
for item in items:
    idx=item['index']; bvid=item['bvid']; title=item['title']
    play_path=PLAY/f'{bvid}.json'
    if not play_path.exists():
        raise FileNotFoundError(play_path)
    obj=json.loads(play_path.read_text(encoding='utf-8'))
    data=obj.get('data') or {}
    dash=data.get('dash') or {}
    videos=dash.get('video') or []
    audios=dash.get('audio') or []
    if not videos or not audios:
        raise RuntimeError(f'{bvid}: no DASH video/audio in {play_path}')
    v=best_video(videos); a=best_audio(audios)
    out=VIDEOS/f"{idx:02d}-{bvid}-{safe(title)}.mp4"
    raw_base=RAW/f"{idx:02d}-{bvid}"
    vpath=raw_base.with_suffix('.video.m4s')
    apath=raw_base.with_suffix('.audio.m4s')
    print(f'[{idx:02d}] {bvid} {title}')
    print(f"    video: {v.get('id')} {v.get('width')}x{v.get('height')} {v.get('codecs')} {v.get('bandwidth')}bps")
    print(f"    audio: {a.get('id')} {a.get('codecs')} {a.get('bandwidth')}bps")
    download(v.get('baseUrl') or v.get('base_url'), vpath, f'https://www.bilibili.com/video/{bvid}/')
    download(a.get('baseUrl') or a.get('base_url'), apath, f'https://www.bilibili.com/video/{bvid}/')
    tmp=out.with_name(out.stem + '.tmp.mp4')
    if tmp.exists(): tmp.unlink()
    subprocess.run([FFMPEG,'-y','-i',str(vpath),'-i',str(apath),'-c','copy',str(tmp)], check=True)
    tmp.replace(out)
    print(f'    saved: {out}')
