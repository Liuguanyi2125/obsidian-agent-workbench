#!/usr/bin/env python3
"""Build a portable, offline PPT template query companion pack.

The input is the self-contained HTML catalog browser produced by
``build_catalog_browser.py``.  This exporter deliberately removes absolute
source paths, converts the large PNG deck previews to compact WebP thumbnails,
and writes a folder that can be placed directly inside an extracted PPT
resource root.

The generated browser has no network, Python, Node.js, or server dependency.
Source-file links are relative to the companion folder, so the expected layout
is::

    ppt/
      <the original extracted resource folders>
      PPT模板快速查询工具/
        打开查询工具.html
        previews/

"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html
import json
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from PIL import Image, ImageOps


DATA_RE = re.compile(
    r'<script\s+id="catalog-data"\s+type="application/json">(.*?)</script>',
    re.DOTALL,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an offline, portable PPT template query companion pack."
    )
    parser.add_argument("--browser", required=True, type=Path, help="Existing index.html")
    parser.add_argument("--output-dir", required=True, type=Path, help="Companion folder")
    parser.add_argument("--zip", dest="zip_path", type=Path, help="Optional distributable ZIP")
    parser.add_argument("--title", default="PPT 模板快速查询")
    parser.add_argument("--thumbnail-width", type=int, default=480)
    parser.add_argument("--webp-quality", type=int, default=72)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    parser.add_argument("--limit", type=int, help="Build only the first N decks for testing")
    return parser.parse_args()


def atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def load_payload(browser_path: Path) -> dict[str, Any]:
    source = browser_path.read_text(encoding="utf-8")
    match = DATA_RE.search(source)
    if not match:
        raise SystemExit(f"Embedded catalog data not found: {browser_path}")
    payload = json.loads(html.unescape(match.group(1)))
    if not isinstance(payload, dict) or not isinstance(payload.get("decks"), list):
        raise SystemExit("Embedded catalog payload is malformed")
    return payload


def safe_json_for_html(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (
        payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def preview_source(browser_dir: Path, raw: Any) -> Path | None:
    value = str(raw or "").strip()
    if not value or "\x00" in value:
        return None
    decoded = unquote(value)
    path = Path(decoded)
    candidate = path if path.is_absolute() else browser_dir / path
    try:
        candidate = candidate.resolve(strict=True)
    except (FileNotFoundError, OSError):
        return None
    return candidate if candidate.is_file() else None


def flatten_preview_name(raw: str) -> str:
    path = Path(unquote(raw))
    stem = re.sub(r"[^0-9A-Za-z._-]+", "-", path.stem).strip("-.")
    if not stem:
        stem = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return f"{stem}.webp"


def convert_preview(source: Path, destination: Path, width: int, quality: int) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")
        if image.width > width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        image.save(destination, "WEBP", quality=quality, method=6)
        return {
            "width": image.width,
            "height": image.height,
            "bytes": destination.stat().st_size,
        }


def sanitize_cards(
    cards: list[Any], browser_dir: Path, output_dir: Path, limit: int | None
) -> tuple[list[dict[str, Any]], dict[Path, Path], list[str]]:
    selected = cards[:limit] if limit is not None else cards
    sanitized: list[dict[str, Any]] = []
    conversions: dict[Path, Path] = {}
    missing: list[str] = []
    output_names: dict[str, str] = {}

    for raw_card in selected:
        if not isinstance(raw_card, dict):
            continue
        card = {
            key: value
            for key, value in raw_card.items()
            if key not in {"absolutePath", "sourceRoot", "fileUrl"}
        }
        raw_preview = str(card.get("preview") or "")
        source = preview_source(browser_dir, raw_preview)
        if source is None:
            card["preview"] = ""
            if raw_preview:
                missing.append(raw_preview)
        else:
            filename = flatten_preview_name(raw_preview)
            existing = output_names.get(filename)
            if existing and existing != str(source):
                digest = hashlib.sha256(raw_preview.encode("utf-8")).hexdigest()[:10]
                filename = f"{Path(filename).stem}-{digest}.webp"
            output_names[filename] = str(source)
            destination = output_dir / "previews" / filename
            conversions.setdefault(source, destination)
            card["preview"] = f"previews/{filename}"
        sanitized.append(card)
    return sanitized, conversions, missing


HTML_TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <meta name="referrer" content="no-referrer">
  <title>__TITLE__</title>
  <style>
    :root { --bg:#f4f5f7; --panel:#fff; --ink:#172033; --muted:#667085; --line:#e4e7ec; --accent:#315efb; --chip:#eef2ff; --ok:#067647; --notice:#fffaeb; --notice-line:#fedf89; --shadow:0 10px 30px rgba(16,24,40,.08); }
    @media (prefers-color-scheme:dark) { :root { --bg:#101318; --panel:#181d25; --ink:#f3f5f8; --muted:#a6adbb; --line:#2d3440; --accent:#8aa4ff; --chip:#252d46; --ok:#75e0a7; --notice:#332b16; --notice-line:#7a5d18; --shadow:0 10px 30px rgba(0,0,0,.25); } }
    * { box-sizing:border-box; }
    body { margin:0; color:var(--ink); background:var(--bg); font:14px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif; }
    header { padding:34px clamp(18px,4vw,56px) 24px; background:linear-gradient(135deg,#172554,#315efb); color:#fff; }
    header h1 { margin:0 0 8px; font-size:clamp(25px,4vw,40px); letter-spacing:-.02em; }
    header p { margin:0; opacity:.85; }
    main { padding:22px clamp(16px,4vw,56px) 56px; }
    .notice { margin:0 0 16px; padding:12px 14px; border:1px solid var(--notice-line); border-radius:12px; background:var(--notice); }
    .notice strong { color:var(--ok); }
    .stats { display:flex; flex-wrap:wrap; gap:10px; margin:0 0 18px; }
    .stat { background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:11px 14px; box-shadow:var(--shadow); }
    .stat strong { display:block; font-size:19px; }
    .stat span { color:var(--muted); font-size:12px; }
    .toolbar { position:sticky; top:0; z-index:5; display:grid; grid-template-columns:minmax(220px,2fr) repeat(3,minmax(130px,1fr)); gap:10px; padding:13px; margin-bottom:12px; background:color-mix(in srgb,var(--bg) 88%,transparent); backdrop-filter:blur(14px); border:1px solid var(--line); border-radius:16px; }
    input,select { width:100%; min-height:42px; border:1px solid var(--line); border-radius:10px; padding:8px 11px; background:var(--panel); color:var(--ink); font:inherit; }
    .switches { grid-column:1/-1; display:flex; flex-wrap:wrap; gap:18px; color:var(--muted); }
    .switches label { display:flex; align-items:center; gap:7px; }
    .switches input { width:auto; min-height:auto; accent-color:var(--accent); }
    .result-line { margin:10px 2px 16px; color:var(--muted); }
    .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(270px,1fr)); gap:16px; }
    .card { display:flex; flex-direction:column; min-width:0; overflow:hidden; border:1px solid var(--line); border-radius:16px; background:var(--panel); box-shadow:var(--shadow); }
    .media { position:relative; aspect-ratio:16/9; display:grid; place-items:center; overflow:hidden; background:linear-gradient(145deg,var(--chip),var(--bg)); }
    .media img { width:100%; height:100%; object-fit:contain; background:#fff; }
    .placeholder { padding:20px; color:var(--muted); text-align:center; }
    .badge { position:absolute; right:9px; bottom:9px; padding:4px 8px; border-radius:999px; color:#fff; background:rgba(16,24,40,.72); font-size:11px; backdrop-filter:blur(5px); }
    .body { display:flex; flex:1; flex-direction:column; gap:10px; padding:14px; }
    .body h2 { margin:0; font-size:16px; line-height:1.4; }
    .meta { display:flex; flex-wrap:wrap; gap:6px; }
    .chip { padding:3px 8px; border-radius:999px; color:var(--accent); background:var(--chip); font-size:11px; }
    .path { overflow-wrap:anywhere; color:var(--muted); font:11px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; }
    .actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:auto; }
    button,.source-link { display:inline-flex; align-items:center; justify-content:center; border:1px solid var(--line); border-radius:9px; padding:7px 10px; color:var(--ink); background:var(--panel); cursor:pointer; font:inherit; text-decoration:none; }
    button:hover,.source-link:hover { border-color:var(--accent); color:var(--accent); }
    .source-link { color:#fff; border-color:var(--accent); background:var(--accent); }
    .source-link:hover { color:#fff; filter:brightness(1.08); }
    .empty { padding:54px 20px; border:1px dashed var(--line); border-radius:16px; color:var(--muted); text-align:center; }
    footer { margin-top:30px; padding-top:18px; border-top:1px solid var(--line); color:var(--muted); }
    @media (max-width:850px) { .toolbar { grid-template-columns:1fr 1fr; } .toolbar input[type="search"] { grid-column:1/-1; } }
    @media (max-width:520px) { .toolbar { grid-template-columns:1fr; position:static; } .toolbar input[type="search"],.switches { grid-column:1; } }
  </style>
</head>
<body>
  <header>
    <h1>__TITLE__</h1>
    <p>离线、无需安装·用于从已解压的 PPT 资源包中快速找模板。</p>
  </header>
  <main>
    <div class="notice"><strong>正确放置：</strong>请把整个“PPT 模板快速查询工具”文件夹放在已解压的 <code>ppt</code> 根目录里。点击“打开源 PPT”时，浏览器可能直接打开，也可能按本机设置下载；若未直接打开，请用“复制相对路径”定位。</div>
    <section class="stats" id="stats" aria-label="清单统计"></section>
    <section class="toolbar" aria-label="筛选器">
      <input id="query" type="search" placeholder="搜索文件名、路径、集合或标签…" autocomplete="off" autofocus>
      <select id="collection" aria-label="按资源集合筛选"></select>
      <select id="assetKind" aria-label="按资源类型筛选"></select>
      <select id="aspect" aria-label="按画布比例筛选"></select>
      <div class="switches">
        <label><input id="duplicates" type="checkbox">包含重复路径副本</label>
        <label><input id="withPreview" type="checkbox">只显示有预览的文件</label>
      </div>
    </section>
    <div class="result-line" id="resultLine" aria-live="polite"></div>
    <section class="grid" id="grid" aria-label="模板文件卡片"></section>
    <div class="empty" id="empty" hidden>没有符合当前条件的模板文件。</div>
    <footer>缩略图和自动标签只用于快速筛选；实际套用前请在 PowerPoint / WPS 中检查字体、裁切、动画、图层与可编辑性。本工具不包含或表示任何版权授权。</footer>
  </main>
  <script id="catalog-data" type="application/json">__CATALOG_JSON__</script>
  <script>
    "use strict";
    const payload=JSON.parse(document.getElementById("catalog-data").textContent);
    const decks=payload.decks;
    const $=(id)=>document.getElementById(id);
    const controls={query:$("query"),collection:$("collection"),assetKind:$("assetKind"),aspect:$("aspect"),duplicates:$("duplicates"),withPreview:$("withPreview")};
    function option(select,value,label){const item=document.createElement("option");item.value=value;item.textContent=label;select.appendChild(item);}
    function fillFilter(select,field,allLabel){option(select,"",allLabel);[...new Set(decks.map((d)=>d[field]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"zh-CN")).forEach((value)=>option(select,value,value));}
    fillFilter(controls.collection,"collection","全部资源集合");
    option(controls.assetKind,"","全部资源类型");
    const assetLabels=new Map(decks.map((d)=>[d.assetKind,d.assetKindLabel]));
    [...assetLabels].sort((a,b)=>a[1].localeCompare(b[1],"zh-CN")).forEach(([value,label])=>option(controls.assetKind,value,label));
    fillFilter(controls.aspect,"aspect","全部画布比例");
    const representativeCount=decks.filter((d)=>!d.isDuplicate).length;
    const slideCount=payload.audit.totalSlides??decks.reduce((sum,d)=>sum+d.slideCount,0);
    const validFiles=payload.audit.validFiles??decks.length;
    const previewCount=decks.filter((d)=>!d.isDuplicate&&d.preview).length;
    [[validFiles,"有效演示文件"],[representativeCount,"非重复代表"],[slideCount,"总页数"],[previewCount,"首屏预览"]].forEach(([value,label])=>{const box=document.createElement("div");box.className="stat";const strong=document.createElement("strong");strong.textContent=Number(value).toLocaleString("zh-CN");const span=document.createElement("span");span.textContent=label;box.append(strong,span);$("stats").appendChild(box);});
    function normalize(value){return String(value||"").normalize("NFKC").toLocaleLowerCase("zh-CN");}
    function matches(deck){if(!controls.duplicates.checked&&deck.isDuplicate)return false;if(controls.withPreview.checked&&!deck.preview)return false;if(controls.collection.value&&deck.collection!==controls.collection.value)return false;if(controls.assetKind.value&&deck.assetKind!==controls.assetKind.value)return false;if(controls.aspect.value&&deck.aspect!==controls.aspect.value)return false;const query=normalize(controls.query.value).trim();if(!query)return true;const haystack=normalize([deck.name,deck.relativePath,deck.collection,deck.assetKindLabel,deck.aspect,deck.theme,...deck.tags].join(" "));return query.split(/\s+/).every((term)=>haystack.includes(term));}
    function chip(text){const item=document.createElement("span");item.className="chip";item.textContent=text;return item;}
    function copyText(value,button){const done=()=>{const old=button.textContent;button.textContent="已复制";setTimeout(()=>button.textContent=old,1200);};if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(value).then(done).catch(()=>fallbackCopy(value,done));return;}fallbackCopy(value,done);}
    function fallbackCopy(value,done){const area=document.createElement("textarea");area.value=value;area.style.position="fixed";area.style.opacity="0";document.body.appendChild(area);area.select();try{document.execCommand("copy");done();}finally{area.remove();}}
    function sourceHref(relativePath){return "../"+relativePath.split("/").map((part)=>encodeURIComponent(part)).join("/");}
    function card(deck){const article=document.createElement("article");article.className="card";const media=document.createElement("div");media.className="media";const placeholder=document.createElement("div");placeholder.className="placeholder";placeholder.textContent=deck.preview?"正在载入预览…":"暂无预览";media.appendChild(placeholder);if(deck.preview){const image=document.createElement("img");image.loading="lazy";image.alt=deck.name+" 首屏预览";image.src=deck.preview;image.addEventListener("load",()=>placeholder.remove());image.addEventListener("error",()=>image.remove());media.prepend(image);}const badge=document.createElement("span");badge.className="badge";badge.textContent=deck.slideCount.toLocaleString("zh-CN")+" 页 · "+deck.aspect;media.appendChild(badge);const body=document.createElement("div");body.className="body";const title=document.createElement("h2");title.textContent=deck.name;const meta=document.createElement("div");meta.className="meta";meta.append(chip(deck.collection),chip(deck.assetKindLabel));deck.tags.forEach((tag)=>meta.append(chip(tag)));const path=document.createElement("div");path.className="path";path.textContent=deck.relativePath;const actions=document.createElement("div");actions.className="actions";const open=document.createElement("a");open.className="source-link";open.textContent="打开源 PPT";open.href=sourceHref(deck.relativePath);open.target="_blank";open.rel="noopener";const copy=document.createElement("button");copy.type="button";copy.textContent="复制相对路径";copy.addEventListener("click",()=>copyText(deck.relativePath,copy));actions.append(open,copy);body.append(title,meta,path,actions);article.append(media,body);return article;}
    function render(){const filtered=decks.filter(matches).sort((a,b)=>a.collection.localeCompare(b.collection,"zh-CN")||a.name.localeCompare(b.name,"zh-CN"));const fragment=document.createDocumentFragment();filtered.forEach((deck)=>fragment.appendChild(card(deck)));$("grid").replaceChildren(fragment);$("empty").hidden=filtered.length!==0;$("resultLine").textContent=`显示 ${filtered.length.toLocaleString("zh-CN")} / ${decks.length.toLocaleString("zh-CN")} 个文件；默认隐藏重复路径副本。`;}
    Object.values(controls).forEach((control)=>control.addEventListener(control.type==="search"?"input":"change",render));
    render();
  </script>
</body>
</html>
'''


README_TEMPLATE = """PPT 模板快速查询工具（离线版）
====================================

你已经解压 PPT 资源包后，只需下面 3 步：

1. 找到已解压的 ppt 根目录。
   这一层应当能直接看到“版式库-木友圈”“顶级咨询公司PPT模板”“字体包”等内容。
2. 把整个“PPT模板快速查询工具”文件夹放进这个 ppt 根目录。
3. 双击“打开查询工具.html”，即可搜索、筛选和看缩略图。

正确结构：

ppt/
├── 【设计师版】2025年木友圈PPT灵感手册 - 木友圈/
├── 版式库-木友圈/
├── 顶级咨询公司PPT模板/
├── ...
└── PPT模板快速查询工具/
    ├── 打开查询工具.html
    └── previews/

注意：

- 工具完全离线运行，不需安装，不会上传文件。
- 请不要只复制 HTML；必须保留同级 previews 文件夹。
- 点击“打开源 PPT”后，不同浏览器可能是打开或下载。如果没有直接打开，点“复制相对路径”，再到 Finder / 文件资源管理器中定位。
- 缩略图和标签只是查询线索；正式使用前请在 PowerPoint / WPS 中检查原文件。
- 本工具不代表 PPT 模板的版权或商业授权。
"""


def build_zip(source_dir: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = zip_path.with_name(f".{zip_path.name}.tmp-{os.getpid()}")
    if temporary.exists():
        temporary.unlink()
    with zipfile.ZipFile(
        temporary,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as archive:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                arcname = Path(source_dir.name) / path.relative_to(source_dir)
                archive.write(path, arcname.as_posix())
    os.replace(temporary, zip_path)


def main() -> int:
    args = parse_args()
    browser_path = args.browser.expanduser().resolve()
    if not browser_path.is_file():
        raise SystemExit(f"Browser not found: {browser_path}")
    if args.thumbnail_width < 120:
        raise SystemExit("--thumbnail-width must be at least 120")
    if not 1 <= args.webp_quality <= 100:
        raise SystemExit("--webp-quality must be between 1 and 100")
    if args.workers < 1:
        raise SystemExit("--workers must be at least 1")
    if args.limit is not None and args.limit < 1:
        raise SystemExit("--limit must be at least 1")

    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = load_payload(browser_path)
    cards, conversions, missing = sanitize_cards(
        payload["decks"], browser_path.parent, output_dir, args.limit
    )

    results: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, str]] = []

    def run_conversion(item: tuple[Path, Path]) -> tuple[Path, Path, dict[str, Any]]:
        source, destination = item
        data = convert_preview(
            source, destination, args.thumbnail_width, args.webp_quality
        )
        return source, destination, data

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_map = {
            executor.submit(run_conversion, item): item for item in conversions.items()
        }
        for future in concurrent.futures.as_completed(future_map):
            source, destination = future_map[future]
            try:
                _source, _destination, data = future.result()
                results[str(destination.relative_to(output_dir))] = {
                    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                    **data,
                }
            except Exception as error:  # pragma: no cover - surfaced in manifest
                failures.append({"source": str(source), "error": repr(error)})
                if destination.exists():
                    destination.unlink()

    available_previews = {
        path.relative_to(output_dir).as_posix()
        for path in (output_dir / "previews").glob("*.webp")
        if path.is_file()
    }
    for card in cards:
        if card.get("preview") not in available_previews:
            card["preview"] = ""

    portable_payload = {
        "schema": "ppt-template-portable-query/v1",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "decks": cards,
        "audit": {
            "validFiles": len(cards) if args.limit is not None else payload.get("audit", {}).get("validFiles"),
            "totalSlides": sum(int(card.get("slideCount") or 0) for card in cards)
            if args.limit is not None
            else payload.get("audit", {}).get("totalSlides"),
        },
    }
    title = html.escape(args.title, quote=True)
    browser = (
        HTML_TEMPLATE.replace("__TITLE__", title)
        .replace("__CATALOG_JSON__", safe_json_for_html(portable_payload))
    )
    html_path = output_dir / "打开查询工具.html"
    atomic_write(html_path, browser)
    atomic_write(output_dir / "使用说明.txt", README_TEMPLATE)

    manifest = {
        "schema": "ppt-template-portable-query-manifest/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_browser_sha256": hashlib.sha256(browser_path.read_bytes()).hexdigest(),
        "deck_count": len(cards),
        "representative_count": sum(not bool(card.get("isDuplicate")) for card in cards),
        "duplicate_count": sum(bool(card.get("isDuplicate")) for card in cards),
        "total_slides": portable_payload["audit"]["totalSlides"],
        "preview_count": sum(bool(card.get("preview")) for card in cards),
        "unique_preview_files": len(available_previews),
        "missing_preview_references": missing,
        "conversion_failures": failures,
        "thumbnail_width": args.thumbnail_width,
        "webp_quality": args.webp_quality,
        "contains_absolute_source_paths": False,
        "files": results,
    }
    manifest_path = output_dir / "工具清单.json"
    atomic_write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    zip_path = args.zip_path.expanduser().resolve() if args.zip_path else None
    if zip_path:
        build_zip(output_dir, zip_path)

    summary = {
        "output_dir": str(output_dir),
        "html": str(html_path),
        "manifest": str(manifest_path),
        "zip": str(zip_path) if zip_path else "",
        "decks": len(cards),
        "preview_files": len(available_previews),
        "missing_preview_references": len(missing),
        "conversion_failures": len(failures),
        "output_bytes": sum(path.stat().st_size for path in output_dir.rglob("*") if path.is_file()),
        "zip_bytes": zip_path.stat().st_size if zip_path and zip_path.is_file() else 0,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
