#!/usr/bin/env python3
import hashlib, math, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

url='https://openaipublic.azureedge.net/main/whisper/models/345ae4da62f9b3d59415adc60127b97c714f32e89e936602e85993674d08dcb1/medium.pt'
expected_sha='345ae4da62f9b3d59415adc60127b97c714f32e89e936602e85993674d08dcb1'
total=1528008539
out=Path.home()/'.cache/whisper/medium.pt'
chunk_dir=Path.home()/'.cache/whisper/medium_chunks'
chunk_dir.mkdir(parents=True, exist_ok=True)
start=out.stat().st_size if out.exists() else 0
if start > total:
    raise SystemExit(f'existing file too large: {start}')
print(f'existing prefix: {start}/{total} bytes ({start/total:.1%})')
chunk_size=64*1024*1024
ranges=[]
pos=start
while pos < total:
    end=min(pos+chunk_size-1,total-1)
    ranges.append((pos,end))
    pos=end+1
print('remaining chunks:', len(ranges))

def fetch(r):
    s,e=r
    path=chunk_dir/f'{s}-{e}.part'
    need=e-s+1
    if path.exists() and path.stat().st_size==need:
        return (r,'skip')
    tmp=path.with_suffix('.tmp')
    if tmp.exists(): tmp.unlink()
    cmd=['curl','--http1.1','-L','--fail','--retry','30','--retry-all-errors','--retry-delay','1','-H',f'Range: bytes={s}-{e}','-o',str(tmp),url]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if tmp.stat().st_size != need:
        raise RuntimeError(f'bad chunk {s}-{e}: got {tmp.stat().st_size}, need {need}')
    tmp.replace(path)
    return (r,'ok')

if ranges:
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs=[ex.submit(fetch,r) for r in ranges]
        done=0
        for fut in as_completed(futs):
            r,status=fut.result()
            done += 1
            print(f'chunk {done}/{len(ranges)} {status} {r[0]}-{r[1]}')

assembled=out.with_suffix('.pt.assembled')
with open(assembled,'wb') as w:
    if start:
        with open(out,'rb') as f:
            while True:
                b=f.read(1024*1024)
                if not b: break
                w.write(b)
    for s,e in ranges:
        path=chunk_dir/f'{s}-{e}.part'
        with open(path,'rb') as f:
            while True:
                b=f.read(1024*1024)
                if not b: break
                w.write(b)
if assembled.stat().st_size != total:
    raise SystemExit(f'assembled size mismatch: {assembled.stat().st_size} != {total}')
print('verifying sha256...')
h=hashlib.sha256()
with open(assembled,'rb') as f:
    for b in iter(lambda:f.read(8*1024*1024), b''):
        h.update(b)
actual=h.hexdigest()
print('sha256', actual)
if actual != expected_sha:
    raise SystemExit('sha256 mismatch')
assembled.replace(out)
print('saved', out, out.stat().st_size)
