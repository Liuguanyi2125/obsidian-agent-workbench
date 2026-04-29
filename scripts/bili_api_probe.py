#!/usr/bin/env python3
import hashlib, json, re, time, urllib.parse, urllib.request
from typing import Dict

MIXIN_KEY_ENC_TAB = [
    46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,
    27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,
    37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,
    22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52
]
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Referer': 'https://space.bilibili.com/2422514/lists',
    'Origin': 'https://space.bilibili.com',
}

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def get_mixin_key():
    data = get_json('https://api.bilibili.com/x/web-interface/nav', {'User-Agent': HEADERS['User-Agent'], 'Referer': 'https://www.bilibili.com/'})
    wbi = data['data']['wbi_img']
    img_key = wbi['img_url'].rsplit('/',1)[-1].split('.')[0]
    sub_key = wbi['sub_url'].rsplit('/',1)[-1].split('.')[0]
    raw = img_key + sub_key
    return ''.join(raw[i] for i in MIXIN_KEY_ENC_TAB)[:32]

def sign(params: Dict[str, object]):
    mixin_key = get_mixin_key()
    p = {k: str(v) for k, v in params.items() if v is not None}
    p['wts'] = str(int(time.time()))
    # Bili WBI filters these characters from string values.
    for k, v in list(p.items()):
        p[k] = re.sub(r"[!'()*]", '', v)
    query = urllib.parse.urlencode(sorted(p.items()))
    p['w_rid'] = hashlib.md5((query + mixin_key).encode()).hexdigest()
    return p

def call(endpoint, params):
    signed = sign(params)
    url = endpoint + '?' + urllib.parse.urlencode(sorted(signed.items()))
    print('\nURL', url)
    data = get_json(url)
    print('code/message:', data.get('code'), data.get('message'))
    print(json.dumps(data.get('data'), ensure_ascii=False)[:8000])
    return data

mid = 2422514
call('https://api.bilibili.com/x/polymer/web-space/seasons_series_list', {'mid': mid, 'page_num': 1, 'page_size': 50})
call('https://api.bilibili.com/x/polymer/web-space/home/seasons_series', {'mid': mid, 'page_num': 1, 'page_size': 50})
