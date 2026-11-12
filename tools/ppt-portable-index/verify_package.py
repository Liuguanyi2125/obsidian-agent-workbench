#!/usr/bin/env python3
"""Read-only integrity check for a portable PPT index; standard library only."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify(root):
    root = Path(root).resolve()
    manifest = root / '完整性清单.json'
    if not manifest.is_file():
        return ['缺少完整性清单.json，请选择完整解压后的工具目录。']
    try:
        items = json.loads(manifest.read_text(encoding='utf-8'))['files']
    except (ValueError, KeyError, TypeError) as error:
        return ['无法读取清单：' + str(error)]
    errors = []
    for item in items:
        relative = str(item.get('path', ''))
        parts = PurePosixPath(relative)
        if not relative or parts.is_absolute() or '..' in parts.parts or '\\' in relative:
            errors.append('清单路径不安全：' + relative)
            continue
        path = root / relative
        try:
            path.resolve().relative_to(root)
        except ValueError:
            errors.append('文件指向工具包外：' + relative)
            continue
        if not path.is_file():
            errors.append('缺少文件：' + relative)
        elif path.stat().st_size != item.get('bytes') or sha256_file(path) != item.get('sha256'):
            errors.append('大小或 SHA-256 不符：' + relative)
    return errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    problems = verify(args.root)
    print(json.dumps({'status':'PASS' if not problems else 'FAIL','errors':problems},ensure_ascii=False,indent=2))
    raise SystemExit(1 if problems else 0)
