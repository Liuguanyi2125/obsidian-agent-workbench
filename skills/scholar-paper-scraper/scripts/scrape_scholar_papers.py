#!/usr/bin/env python3
"""Build a local publication package for a scholar.

Sources:
- DBLP author XML, selected by DBLP pid or author search.
- OpenAlex works, selected by OpenAlex author id or author search.
- Optional personal publication page / BibTeX for self-hosted fulltext links.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any


USER_AGENT = "Mozilla/5.0 (compatible; Codex scholar-paper-scraper)"
DBLP_AUTHOR_SEARCH = "https://dblp.org/search/author/api?q={query}&format=json"
DBLP_PID_XML = "https://dblp.org/pid/{pid}.xml"
OPENALEX_AUTHOR_SEARCH = "https://api.openalex.org/authors?search={query}&per-page=5"
OPENALEX_WORKS = (
    "https://api.openalex.org/works"
    "?filter=authorships.author.id:{author_id}"
    "&per-page=200"
    "&sort=publication_date:desc"
    "&cursor={cursor}"
)

KNOWN_AUTHORS: dict[str, dict[str, str]] = {
    "yann lecun": {
        "canonical": "Yann LeCun",
        "dblp_pid": "l/YannLeCun",
        "openalex_id": "A5001226970",
        "official_url": "http://yann.lecun.com/exdb/publis/",
        "official_bib_url": "http://yann.lecun.com/exdb/publis/lecun.bib",
        "official_tr_bib_url": "http://yann.lecun.com/exdb/publis/lecun-tr.bib",
        "note": "杨丽坤 is usually a typo for 杨立昆 / Yann LeCun in AI contexts.",
    },
    "杨立昆": {
        "canonical": "Yann LeCun",
        "dblp_pid": "l/YannLeCun",
        "openalex_id": "A5001226970",
        "official_url": "http://yann.lecun.com/exdb/publis/",
        "official_bib_url": "http://yann.lecun.com/exdb/publis/lecun.bib",
        "official_tr_bib_url": "http://yann.lecun.com/exdb/publis/lecun-tr.bib",
        "note": "Chinese name mapped to Yann LeCun.",
    },
    "杨丽坤": {
        "canonical": "Yann LeCun",
        "dblp_pid": "l/YannLeCun",
        "openalex_id": "A5001226970",
        "official_url": "http://yann.lecun.com/exdb/publis/",
        "official_bib_url": "http://yann.lecun.com/exdb/publis/lecun.bib",
        "official_tr_bib_url": "http://yann.lecun.com/exdb/publis/lecun-tr.bib",
        "note": "Corrected to 杨立昆 / Yann LeCun.",
    },
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_bytes(url: str, retries: int = 3, sleep_s: float = 1.0) -> bytes:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=90) as response:
                return response.read()
        except Exception as exc:
            last_error = exc
            if attempt == retries:
                break
            time.sleep(sleep_s * attempt)
    raise RuntimeError(f"failed to fetch {url}: {last_error}") from last_error


def fetch_text(url: str, encoding: str = "utf-8") -> str:
    return fetch_bytes(url).decode(encoding, "replace")


def clean_ws(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", unescape(value)).strip()


def strip_bibtex_markup(value: str) -> str:
    value = value.replace("\\`", "").replace("\\'", "").replace('\\"', "")
    value = value.replace("\\&", "&")
    value = re.sub(r"[{}]", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip().strip('"')


def norm_title(value: str) -> str:
    value = strip_bibtex_markup(value)
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = value.lower().replace("&amp;", "&")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^A-Za-z0-9]+", "-", value).strip("-").lower()
    return value or "scholar"


def one_or_many(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def normalize_dblp_pid(value: str) -> str:
    value = value.strip()
    if value.endswith(".html"):
        value = value[:-5]
    if "dblp.org/pid/" in value:
        value = value.split("dblp.org/pid/", 1)[1]
    return value.strip("/")


def normalize_openalex_id(value: str) -> str:
    value = value.strip()
    if value.startswith("https://openalex.org/"):
        value = value.rsplit("/", 1)[-1]
    return value


def first_text(node: ET.Element, tag: str) -> str:
    child = node.find(tag)
    return clean_ws("".join(child.itertext()) if child is not None else "")


def all_text(node: ET.Element, tag: str) -> list[str]:
    values: list[str] = []
    for child in node.findall(tag):
        text = clean_ws("".join(child.itertext()))
        if text:
            values.append(text)
    return values


def search_dblp_authors(query: str) -> list[dict[str, Any]]:
    url = DBLP_AUTHOR_SEARCH.format(query=urllib.parse.quote(query))
    data = json.loads(fetch_text(url))
    hits = one_or_many(data.get("result", {}).get("hits", {}).get("hit"))
    candidates: list[dict[str, Any]] = []
    for hit in hits:
        info = hit.get("info", {})
        author_url = info.get("url", "")
        candidates.append(
            {
                "source": "DBLP",
                "author": info.get("author", ""),
                "aliases": one_or_many(info.get("aliases", {}).get("alias")),
                "url": author_url,
                "pid": normalize_dblp_pid(author_url),
                "score": hit.get("@score", ""),
            }
        )
    return candidates


def parse_dblp_pid(pid: str) -> tuple[list[dict[str, str]], dict[str, Any]]:
    pid = normalize_dblp_pid(pid)
    url = DBLP_PID_XML.format(pid=pid)
    xml = fetch_text(url)
    root = ET.fromstring(xml)
    rows: list[dict[str, str]] = []
    for record in root.findall("r"):
        if not list(record):
            continue
        pub = list(record)[0]
        authors = all_text(pub, "author") + all_text(pub, "editor")
        ees = all_text(pub, "ee")
        urls = all_text(pub, "url")
        title = first_text(pub, "title")
        doi = ""
        arxiv = ""
        for ee in ees:
            lowered = ee.lower()
            if "doi.org/" in lowered and not doi:
                doi = ee.split("doi.org/", 1)[-1].strip()
            match = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9][0-9.]+|[a-z\-]+/[0-9]+)", ee, re.I)
            if match and not arxiv:
                arxiv = match.group(1)
            match = re.search(r"10\.48550/arxiv\.([0-9][0-9.]+)", lowered, re.I)
            if match and not arxiv:
                arxiv = match.group(1)

        rows.append(
            {
                "source": "DBLP",
                "dblp_key": pub.attrib.get("key", ""),
                "dblp_type": pub.tag,
                "publtype": pub.attrib.get("publtype", ""),
                "mdate": pub.attrib.get("mdate", ""),
                "year": first_text(pub, "year"),
                "month": first_text(pub, "month"),
                "title": title,
                "authors": "; ".join(authors),
                "venue": first_text(pub, "journal")
                or first_text(pub, "booktitle")
                or first_text(pub, "publisher")
                or first_text(pub, "school"),
                "journal": first_text(pub, "journal"),
                "booktitle": first_text(pub, "booktitle"),
                "publisher": first_text(pub, "publisher"),
                "volume": first_text(pub, "volume"),
                "number": first_text(pub, "number"),
                "pages": first_text(pub, "pages"),
                "doi": doi,
                "arxiv": arxiv,
                "ee_urls": " | ".join(ees),
                "dblp_urls": " | ".join(urls),
                "official_key": "",
                "official_fulltext_url": "",
                "title_norm": norm_title(title),
            }
        )
    meta = {
        "source_url": url,
        "html_url": f"https://dblp.org/pid/{pid}",
        "pid": pid,
        "name": root.attrib.get("name", ""),
        "expected_count_attribute": root.attrib.get("n", ""),
        "parsed_count": len(rows),
    }
    return rows, meta


def choose_dblp_pid(query: str, explicit_pid: str | None, known: dict[str, str]) -> tuple[str, list[dict[str, Any]]]:
    if explicit_pid:
        return normalize_dblp_pid(explicit_pid), []
    if known.get("dblp_pid"):
        return known["dblp_pid"], []
    candidates = search_dblp_authors(query)
    if not candidates:
        return "", []

    scored: list[tuple[int, str]] = []
    for candidate in candidates[:5]:
        pid = candidate.get("pid", "")
        try:
            _, meta = parse_dblp_pid(pid)
            count = int(meta.get("expected_count_attribute") or meta.get("parsed_count") or 0)
            candidate["publication_count"] = count
            scored.append((count, pid))
        except Exception as exc:
            candidate["error"] = str(exc)
    if scored:
        scored.sort(reverse=True)
        return scored[0][1], candidates
    return candidates[0]["pid"], candidates


def search_openalex_authors(query: str) -> list[dict[str, Any]]:
    url = OPENALEX_AUTHOR_SEARCH.format(query=urllib.parse.quote(query))
    data = json.loads(fetch_text(url))
    candidates: list[dict[str, Any]] = []
    for item in data.get("results", []):
        candidates.append(
            {
                "source": "OpenAlex",
                "id": normalize_openalex_id(item.get("id", "")),
                "display_name": item.get("display_name", ""),
                "full_name": item.get("full_name", ""),
                "works_count": item.get("works_count", ""),
                "cited_by_count": item.get("cited_by_count", ""),
                "raw_author_names": item.get("raw_author_names", []),
            }
        )
    return candidates


def choose_openalex_id(query: str, explicit_id: str | None, known: dict[str, str]) -> tuple[str, list[dict[str, Any]]]:
    if explicit_id:
        return normalize_openalex_id(explicit_id), []
    if known.get("openalex_id"):
        return normalize_openalex_id(known["openalex_id"]), []
    candidates = search_openalex_authors(query)
    if not candidates:
        return "", []
    return normalize_openalex_id(candidates[0]["id"]), candidates


def fetch_openalex_works(author_id: str) -> tuple[list[dict[str, str]], dict[str, Any]]:
    author_id = normalize_openalex_id(author_id)
    rows: list[dict[str, str]] = []
    cursor = "*"
    page = 0
    total_count = ""
    while cursor:
        page += 1
        url = OPENALEX_WORKS.format(author_id=urllib.parse.quote(author_id), cursor=urllib.parse.quote(cursor, safe=""))
        data = json.loads(fetch_text(url))
        if page == 1:
            total_count = str(data.get("meta", {}).get("count", ""))
        for work in data.get("results", []):
            authors: list[str] = []
            author_position = ""
            for authorship in work.get("authorships", []):
                author = authorship.get("author") or {}
                name = author.get("display_name") or authorship.get("raw_author_name") or ""
                if name:
                    authors.append(name)
                if (author.get("id") or "").endswith(author_id):
                    author_position = authorship.get("author_position") or ""
            primary = work.get("primary_location") or {}
            source = primary.get("source") or {}
            open_access = work.get("open_access") or {}
            title = work.get("title") or work.get("display_name") or ""
            rows.append(
                {
                    "source": "OpenAlex",
                    "openalex_id": work.get("id", ""),
                    "year": str(work.get("publication_year") or ""),
                    "publication_date": work.get("publication_date") or "",
                    "title": title,
                    "authors": "; ".join(authors),
                    "author_position": author_position,
                    "venue": source.get("display_name") or "",
                    "type": work.get("type") or "",
                    "doi": (work.get("doi") or "").replace("https://doi.org/", ""),
                    "landing_page_url": primary.get("landing_page_url") or open_access.get("oa_url") or "",
                    "pdf_url": primary.get("pdf_url") or "",
                    "is_open_access": str(open_access.get("is_oa", "")),
                    "oa_status": open_access.get("oa_status") or "",
                    "cited_by_count": str(work.get("cited_by_count") or ""),
                    "title_norm": norm_title(title),
                }
            )
        next_cursor = data.get("meta", {}).get("next_cursor")
        if not next_cursor or not data.get("results"):
            break
        cursor = next_cursor
        time.sleep(0.2)
    meta = {
        "source_url": f"https://api.openalex.org/works?filter=authorships.author.id:{author_id}",
        "author_url": f"https://openalex.org/{author_id}",
        "author_id": author_id,
        "reported_count": total_count,
        "parsed_count": len(rows),
    }
    return rows, meta


def split_bibtex_entries(text: str) -> list[str]:
    starts = [m.start() for m in re.finditer(r"@\w+\s*\{", text)]
    return [text[start : starts[idx + 1] if idx + 1 < len(starts) else len(text)].strip() for idx, start in enumerate(starts)]


def parse_bib_fields(entry: str) -> dict[str, str]:
    first = re.match(r"@(?P<type>\w+)\s*\{\s*(?P<key>[^,\s]+)\s*,", entry, re.S)
    if not first:
        return {}
    fields: dict[str, str] = {"entry_type": first.group("type"), "official_key": first.group("key")}
    body = entry[first.end() :]
    pos = 0
    while pos < len(body):
        match = re.search(r"([A-Za-z][A-Za-z0-9_-]*)\s*=", body[pos:])
        if not match:
            break
        key = match.group(1).lower()
        value_start = pos + match.end()
        while value_start < len(body) and body[value_start].isspace():
            value_start += 1
        if value_start >= len(body):
            break
        delimiter = body[value_start]
        if delimiter in {'"', "{"}:
            depth = 0
            chars: list[str] = []
            i = value_start + 1
            while i < len(body):
                ch = body[i]
                if delimiter == "{" and ch == "{":
                    depth += 1
                    chars.append(ch)
                elif delimiter == "{" and ch == "}":
                    if depth == 0:
                        break
                    depth -= 1
                    chars.append(ch)
                elif delimiter == '"' and ch == '"' and body[i - 1] != "\\":
                    break
                else:
                    chars.append(ch)
                i += 1
            fields[key] = strip_bibtex_markup("".join(chars))
            pos = i + 1
        else:
            value_end = re.search(r",|\n\}", body[value_start:])
            raw = body[value_start : value_start + value_end.start()] if value_end else body[value_start:]
            fields[key] = strip_bibtex_markup(raw)
            pos = value_start + len(raw)
    return fields


def parse_official_sources(
    official_url: str,
    bib_urls: list[str],
) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, Any]]:
    official_rows: list[dict[str, str]] = []
    link_rows: list[dict[str, str]] = []
    html = ""
    if official_url:
        html = fetch_text(official_url, encoding="latin-1")
        for match in re.finditer(r"href=['\"]([^'\"]+)['\"]", html, re.I):
            href = match.group(1)
            lowered = href.lower()
            if not lowered.endswith((".pdf", ".djvu", ".ps.gz")):
                continue
            link_rows.append(
                {
                    "official_key": "",
                    "format": "pdf" if lowered.endswith(".pdf") else "djvu" if lowered.endswith(".djvu") else "ps.gz",
                    "url": urllib.parse.urljoin(official_url, href),
                    "relative_path": href,
                    "listed_size": "",
                }
            )

        cite_matches = list(re.finditer(r"\\cite\{([^}]+)\}", html))
        keyed_rows: list[dict[str, str]] = []
        for idx, cite in enumerate(cite_matches):
            key = cite.group(1)
            chunk_end = cite_matches[idx + 1].start() if idx + 1 < len(cite_matches) else len(html)
            chunk = html[cite.start() : chunk_end]
            for href_match in re.finditer(r"href=['\"]([^'\"]+)['\"]", chunk, re.I):
                href = href_match.group(1)
                lowered = href.lower()
                if not lowered.endswith((".pdf", ".djvu", ".ps.gz")):
                    continue
                size_match = re.search(r"<td>([0-9]+KB)</td>\s*<td[^>]*>\s*<a href=['\"]" + re.escape(href), chunk, re.I)
                keyed_rows.append(
                    {
                        "official_key": key,
                        "format": "pdf" if lowered.endswith(".pdf") else "djvu" if lowered.endswith(".djvu") else "ps.gz",
                        "url": urllib.parse.urljoin(official_url, href),
                        "relative_path": href,
                        "listed_size": size_match.group(1) if size_match else "",
                    }
                )
        if keyed_rows:
            link_rows = keyed_rows

    for bib_url in bib_urls:
        if not bib_url:
            continue
        text = fetch_text(bib_url, encoding="latin-1")
        base_url = official_url or urllib.parse.urljoin(bib_url, ".")
        for entry in split_bibtex_entries(text):
            fields = parse_bib_fields(entry)
            if not fields:
                continue
            title = fields.get("title", "")
            original = fields.get("original") or fields.get("orig") or fields.get("pdf") or ""
            official_rows.append(
                {
                    "source": bib_url,
                    "official_key": fields.get("official_key", ""),
                    "entry_type": fields.get("entry_type", ""),
                    "year": fields.get("year", ""),
                    "title": title,
                    "authors": fields.get("author", ""),
                    "venue": fields.get("journal") or fields.get("booktitle") or fields.get("publisher") or fields.get("institution") or "",
                    "doi": fields.get("doi", ""),
                    "url": fields.get("url", ""),
                    "official_original_path": original,
                    "official_fulltext_url": urllib.parse.urljoin(base_url, original) if original else "",
                    "title_norm": norm_title(title),
                }
            )

    meta = {
        "official_url": official_url,
        "bib_urls": bib_urls,
        "bib_entries": len(official_rows),
        "fulltext_links": len(link_rows),
    }
    return official_rows, link_rows, meta


def add_official_matches(dblp_rows: list[dict[str, str]], official_rows: list[dict[str, str]]) -> None:
    by_title_year: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in official_rows:
        if row.get("title_norm"):
            by_title_year[(row["title_norm"], row.get("year", ""))].append(row)
    for row in dblp_rows:
        matches = by_title_year.get((row.get("title_norm", ""), row.get("year", "")), [])
        match = matches[0] if matches else None
        if match:
            row["official_key"] = match.get("official_key", "")
            row["official_fulltext_url"] = match.get("official_fulltext_url", "")
            if not row.get("doi") and match.get("doi"):
                row["doi"] = match["doi"]


def build_combined(*sources: list[dict[str, str]]) -> list[dict[str, str]]:
    combined: dict[tuple[str, str], dict[str, str]] = {}
    for rows in sources:
        for row in rows:
            key = (row.get("title_norm", ""), row.get("year", ""))
            if not key[0]:
                continue
            source = row.get("source", "")
            existing = combined.setdefault(
                key,
                {
                    "title": row.get("title", ""),
                    "year": row.get("year", ""),
                    "authors": row.get("authors", ""),
                    "venue": row.get("venue", ""),
                    "doi": row.get("doi", ""),
                    "arxiv": row.get("arxiv", ""),
                    "dblp_key": row.get("dblp_key", ""),
                    "openalex_id": row.get("openalex_id", ""),
                    "official_key": row.get("official_key", ""),
                    "official_fulltext_url": row.get("official_fulltext_url", ""),
                    "openalex_pdf_url": row.get("pdf_url", ""),
                    "source_flags": source,
                    "title_norm": key[0],
                },
            )
            if source and source not in existing["source_flags"].split("|"):
                existing["source_flags"] += "|" + source
            for field in ["authors", "venue", "doi", "arxiv", "dblp_key", "openalex_id", "official_key", "official_fulltext_url"]:
                if not existing.get(field) and row.get(field):
                    existing[field] = row[field]
            if not existing.get("openalex_pdf_url") and row.get("pdf_url"):
                existing["openalex_pdf_url"] = row["pdf_url"]
    return sorted(combined.values(), key=lambda r: (r.get("year", ""), r.get("title", "")), reverse=True)


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    fieldnames: list[str] = []
    seen = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_markdown_index(path: Path, author: str, rows: list[dict[str, str]], label: str) -> None:
    by_year: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_year[row.get("year") or "Unknown"].append(row)
    lines = [
        f"# {author} Publications - {label}",
        "",
        f"Generated: {now_iso()}",
        f"Total records: {len(rows)}",
        "",
    ]
    for year in sorted(by_year.keys(), reverse=True):
        lines.append(f"## {year}")
        for idx, row in enumerate(sorted(by_year[year], key=lambda r: r.get("title", "")), 1):
            venue = f" _{row.get('venue', '')}_" if row.get("venue") else ""
            doi = f" DOI: `{row.get('doi')}`." if row.get("doi") else ""
            fulltext = row.get("official_fulltext_url") or row.get("openalex_pdf_url") or row.get("pdf_url") or ""
            link = f" [full text]({fulltext})." if fulltext else ""
            lines.append(f"{idx}. **{row.get('title', '').rstrip('.')}**.{venue}{doi}{link}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def download_official_pdfs(out_dir: Path, link_rows: list[dict[str, str]], delay: float = 0.5) -> None:
    pdf_dir = out_dir / "pdfs_official"
    pdf_dir.mkdir(exist_ok=True)
    manifest: list[dict[str, Any]] = []
    for idx, row in enumerate([r for r in link_rows if r.get("format") == "pdf"], 1):
        url = row["url"]
        filename = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(urllib.parse.urlparse(url).path).name) or f"paper-{idx}.pdf"
        target = pdf_dir / filename
        if target.exists() and target.stat().st_size > 0:
            manifest.append({**row, "local_path": str(target), "bytes": target.stat().st_size, "status": "exists"})
            continue
        data = fetch_bytes(url)
        target.write_bytes(data)
        manifest.append({**row, "local_path": str(target), "bytes": len(data), "status": "downloaded"})
        print(f"downloaded {idx}: {target.name} ({len(data)} bytes)")
        time.sleep(delay)
    write_json(out_dir / "pdfs_official_manifest.json", manifest)


def write_summary(
    out_dir: Path,
    author: str,
    note: str,
    dblp_rows: list[dict[str, str]],
    openalex_rows: list[dict[str, str]],
    official_rows: list[dict[str, str]],
    link_rows: list[dict[str, str]],
    combined_rows: list[dict[str, str]],
    metadata: dict[str, Any],
) -> None:
    formats = Counter(row.get("format", "") for row in link_rows)
    lines = [
        f"# {author} paper scrape summary",
        "",
        f"Generated: {now_iso()}",
        "",
    ]
    if note:
        lines.extend(["## Name note", f"- {note}", ""])
    lines.extend(
        [
            "## Counts",
            f"- DBLP parsed publications: {len(dblp_rows)}",
            f"- OpenAlex parsed works: {len(openalex_rows)}",
            f"- Official BibTeX entries: {len(official_rows)}",
            f"- Official fulltext links: {len(link_rows)} ({dict(formats)})",
            f"- Combined unique title+year records: {len(combined_rows)}",
            "",
            "## Main files",
            "- `dblp_publications.csv` / `dblp_publications.json`",
            "- `openalex_works.csv` / `openalex_works.json`",
            "- `official_bib.csv`",
            "- `official_fulltext_links.csv`",
            "- `combined_unique_title_year.csv` / `combined_unique_title_year.md`",
            "",
            "## Coverage notes",
            "- DBLP is the cleanest primary bibliography feed for computer science, but it may miss preprints and non-CS works.",
            "- OpenAlex is broader and should be treated as a cross-check; author clustering can contain noise.",
            "- Personal pages and BibTeX files can provide full-text links but may be less current.",
            "",
        ]
    )
    if metadata.get("dblp", {}).get("source_url"):
        lines.append(f"- DBLP XML: {metadata['dblp']['source_url']}")
    if metadata.get("openalex", {}).get("source_url"):
        lines.append(f"- OpenAlex works: {metadata['openalex']['source_url']}")
    if metadata.get("official", {}).get("official_url"):
        lines.append(f"- Official page: {metadata['official']['official_url']}")
    out_dir.joinpath("README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape scholar publication metadata.")
    parser.add_argument("author", help="Scholar name, e.g. 'Yann LeCun' or '杨立昆'.")
    parser.add_argument("--out", default="outputs/scholar-paper-scraper", help="Output root directory.")
    parser.add_argument("--dblp-pid", help="Explicit DBLP pid, e.g. l/YannLeCun.")
    parser.add_argument("--openalex-id", help="Explicit OpenAlex author id, e.g. A5001226970.")
    parser.add_argument("--official-url", help="Personal publication page URL.")
    parser.add_argument("--official-bib-url", action="append", default=[], help="Personal BibTeX URL. Can repeat.")
    parser.add_argument("--official-tr-bib-url", action="append", default=[], help="Personal tech-report BibTeX URL. Can repeat.")
    parser.add_argument("--skip-dblp", action="store_true")
    parser.add_argument("--skip-openalex", action="store_true")
    parser.add_argument("--download-official-pdfs", action="store_true")
    args = parser.parse_args()

    known = KNOWN_AUTHORS.get(args.author.strip().lower(), KNOWN_AUTHORS.get(args.author.strip(), {}))
    canonical = known.get("canonical", args.author.strip())
    note = known.get("note", "")
    out_dir = Path(args.out).expanduser().resolve() / slugify(canonical)
    out_dir.mkdir(parents=True, exist_ok=True)

    candidates: dict[str, Any] = {}
    metadata: dict[str, Any] = {"generated_at": now_iso(), "requested_author": args.author, "canonical_author": canonical}
    dblp_rows: list[dict[str, str]] = []
    openalex_rows: list[dict[str, str]] = []
    official_rows: list[dict[str, str]] = []
    link_rows: list[dict[str, str]] = []

    if not args.skip_dblp:
        pid, dblp_candidates = choose_dblp_pid(canonical, args.dblp_pid, known)
        candidates["dblp"] = dblp_candidates
        if pid:
            dblp_rows, metadata["dblp"] = parse_dblp_pid(pid)

    if not args.skip_openalex:
        openalex_id, openalex_candidates = choose_openalex_id(canonical, args.openalex_id, known)
        candidates["openalex"] = openalex_candidates
        if openalex_id:
            openalex_rows, metadata["openalex"] = fetch_openalex_works(openalex_id)

    official_url = args.official_url or known.get("official_url", "")
    bib_urls = list(args.official_bib_url) + list(args.official_tr_bib_url)
    if not bib_urls:
        bib_urls = [url for url in [known.get("official_bib_url", ""), known.get("official_tr_bib_url", "")] if url]
    if official_url or bib_urls:
        official_rows, link_rows, metadata["official"] = parse_official_sources(official_url, bib_urls)
        add_official_matches(dblp_rows, official_rows)

    combined_rows = build_combined(dblp_rows, openalex_rows, official_rows)

    if dblp_rows:
        write_csv(out_dir / "dblp_publications.csv", dblp_rows)
        write_json(out_dir / "dblp_publications.json", dblp_rows)
        write_markdown_index(out_dir / "dblp_publications.md", canonical, dblp_rows, "DBLP")
    if openalex_rows:
        write_csv(out_dir / "openalex_works.csv", openalex_rows)
        write_json(out_dir / "openalex_works.json", openalex_rows)
    if official_rows:
        write_csv(out_dir / "official_bib.csv", official_rows)
    if link_rows:
        write_csv(out_dir / "official_fulltext_links.csv", link_rows)
    write_csv(out_dir / "combined_unique_title_year.csv", combined_rows)
    write_markdown_index(out_dir / "combined_unique_title_year.md", canonical, combined_rows, "Combined")
    write_json(out_dir / "source_metadata.json", {**metadata, "candidates": candidates})
    write_summary(out_dir, canonical, note, dblp_rows, openalex_rows, official_rows, link_rows, combined_rows, metadata)

    if args.download_official_pdfs:
        download_official_pdfs(out_dir, link_rows)

    print(f"output_dir={out_dir}")
    print(f"dblp={len(dblp_rows)} openalex={len(openalex_rows)} official_bib={len(official_rows)} fulltext_links={len(link_rows)} combined={len(combined_rows)}")


if __name__ == "__main__":
    main()
