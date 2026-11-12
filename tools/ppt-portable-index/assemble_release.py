#!/usr/bin/env python3
"""Assemble frontend, complete data and a verified distributable ZIP."""
import argparse
import hashlib
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from verify_package import sha256_file, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--search-script', type=Path, required=True)
    parser.add_argument('--qa', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    source = Path(__file__).resolve().parent
    if args.zip.exists():
        raise SystemExit('拒绝覆盖现有 ZIP：' + str(args.zip))
    counts = json.loads((output/'data/counts.json').read_text(encoding='utf-8'))
    if not (output/'engineering/elements.sqlite3').is_file():
        raise SystemExit('完整工程数据尚未就绪')
    for name in ['portable-core.js','app.js','app.css','使用说明.md','使用说明.html','给朋友的一句话.txt']:
        shutil.copy2(source/name, output/name)
    for name in ['打开查询工具.html','index.html']:
        shutil.copy2(source/'index.html',output/name)
    (output/'tools').mkdir(exist_ok=True)
    for name in ['verify_package.py']:
        shutil.copy2(source/name,output/'tools'/name)
    # Encode filesystem paths in SQLite URIs so #, ?, spaces and Unicode in a
    # friend's extraction folder cannot turn into URI query/fragment syntax.
    search_code=args.search_script.read_text(encoding='utf-8')
    old_uri='uri = f"file:{args.database.resolve()}?mode=ro"'
    new_uri='uri = args.database.resolve().as_uri() + "?mode=ro"'
    if old_uri not in search_code and new_uri not in search_code:
        raise SystemExit('搜索脚本 URI 实现有变，请先复核')
    (output/'tools/search_ppt_elements_sqlite.py').write_text(search_code.replace(old_uri,new_uri),encoding='utf-8')
    if args.qa:
        shutil.copy2(args.qa,output/'验收报告.md')
    files=[]
    for path in sorted(output.rglob('*')):
        if path.is_symlink():
            raise SystemExit('拒绝携带软链接：' + str(path))
        if not path.is_file() or path.name in {'完整性清单.json','.DS_Store'}:
            continue
        files.append({'path':path.relative_to(output).as_posix(),'bytes':path.stat().st_size,'sha256':sha256_file(path)})
    manifest={'schema':'ppt-portable-complete-release/v1','exported_at':datetime.now().astimezone().isoformat(),
              'counts':counts,'total_files':len(files),'total_bytes':sum(f['bytes'] for f in files),
              'scope':'Current complete indexes and all existing previews; original PPT/font/software files excluded.',
              'files':files}
    (output/'完整性清单.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    problems=verify(output)
    if problems:
        raise SystemExit('\n'.join(problems))
    args.zip.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.zip,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for file in [*files,{'path':'完整性清单.json'}]:
            path=output/file['path']
            method=zipfile.ZIP_STORED if path.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.gz'} else zipfile.ZIP_DEFLATED
            archive.write(path,output.name+'/'+file['path'],compress_type=method)
    with zipfile.ZipFile(args.zip) as archive:
        bad=archive.testzip()
        if bad:
            raise SystemExit('ZIP CRC failed: '+bad)
    digest=sha256_file(args.zip)
    checksum=args.zip.with_suffix('.sha256.txt')
    checksum.write_text(digest+'  '+args.zip.name+'\n',encoding='utf-8')
    print(json.dumps({'zip':str(args.zip),'sha256':digest,'bytes':args.zip.stat().st_size,'files':len(files)+1,'counts':counts},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
