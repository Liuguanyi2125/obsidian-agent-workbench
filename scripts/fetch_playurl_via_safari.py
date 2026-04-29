#!/usr/bin/env python3
import hashlib, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

TAB=[46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
ROOT=Path('outputs/bili_ppt_charts')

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

def safari_xhr(url, page_url):
    # Ensure a same-site Bilibili tab exists, then execute the XHR inside Safari so Safari's login cookies are used.
    subprocess.run(['open','-a','Safari',page_url], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    js = """
(function() {
  var xhr = new XMLHttpRequest();
  xhr.open('GET', %s, false);
  xhr.withCredentials = true;
  xhr.setRequestHeader('Accept', 'application/json, text/plain, */*');
  xhr.send(null);
  return String(xhr.status) + '\\n' + xhr.responseText;
})()
""" % json.dumps(url)
    osa = f'''
set jsCode to {json.dumps(js)}
tell application "Safari"
    set targetTab to missing value
    repeat with w in windows
        repeat with t in tabs of w
            try
                if (URL of t) contains "bilibili.com" then
                    set targetTab to t
                    set current tab of w to t
                    exit repeat
                end if
            end try
        end repeat
        if targetTab is not missing value then exit repeat
    end repeat
    if targetTab is missing value then error "Safari 没有 bilibili.com 标签页"
    return do JavaScript jsCode in targetTab
end tell
'''
    return subprocess.check_output(['osascript','-e',osa], text=True, timeout=60)

def fetch(bvid):
    view=get_json('https://api.bilibili.com/x/web-interface/view?bvid='+bvid, f'https://www.bilibili.com/video/{bvid}/')
    if view.get('code') != 0:
        raise RuntimeError(view)
    d=view['data']
    params={'avid':d['aid'],'bvid':bvid,'cid':d['cid'],'qn':80,'fnval':4048,'fnver':0,'fourk':1,'gaia_source':'view-card','from_client':'BROWSER','is_main_page':'false','need_fragment':'false','isGaiaAvoided':'true','client_attr':0,'version_name':'4.9.73','app_id':100,'web_location':1315873}
    url='https://api.bilibili.com/x/player/wbi/playurl?'+sign(params)
    raw=safari_xhr(url, f'https://www.bilibili.com/video/{bvid}/')
    status, _, body = raw.partition('\n')
    outdir=ROOT/'safari_playurl'
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir/f'{bvid}.raw.txt').write_text(raw, encoding='utf-8')
    try:
        obj=json.loads(body)
    except Exception:
        obj={'http_status':status, 'raw_prefix': body[:500]}
    (outdir/f'{bvid}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2), encoding='utf-8')
    data=obj.get('data') or {}
    dash=data.get('dash') or {}
    return {
        'bvid': bvid,
        'http_status': status.strip(),
        'code': obj.get('code'),
        'message': obj.get('message'),
        'quality': data.get('quality'),
        'format': data.get('format'),
        'timelength': data.get('timelength'),
        'dash_video': len(dash.get('video') or []),
        'dash_audio': len(dash.get('audio') or []),
        'durl': len(data.get('durl') or []),
        'durl_lengths': [x.get('length') for x in (data.get('durl') or [])],
        'title': d.get('title'),
        'duration': d.get('duration'),
    }

if __name__ == '__main__':
    for bvid in sys.argv[1:]:
        print(json.dumps(fetch(bvid), ensure_ascii=False))
