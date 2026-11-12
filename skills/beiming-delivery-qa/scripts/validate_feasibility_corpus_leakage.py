#!/usr/bin/env python3
"""Detect exact and long contiguous copying from the approved corpus.

The runtime manifest contains hashes only; this validator cannot reconstruct
the source reports or use them to generate prose.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def normalize(text: str) -> str:
    return "".join(re.findall(r"[\u3400-\u9fffA-Za-z0-9]+", text)).lower()


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def candidate_paragraphs(path: Path) -> list[str]:
    if path.suffix.lower() == ".docx":
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        return [
            "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))
            for paragraph in root.findall(".//w:body//w:p", NS)
        ]
    return path.read_text(encoding="utf-8", errors="ignore").splitlines()


def source_index(manifest: dict[str, Any]) -> tuple[dict[str, set[str]], dict[str, list[tuple[str, set[str]]]]]:
    exact: dict[str, set[str]] = {}
    chunks: dict[str, list[tuple[str, set[str]]]] = {}
    for document in manifest.get("documents", []):
        doc_id = str(document.get("id"))
        for paragraph in document.get("paragraphs", []):
            exact.setdefault(str(paragraph.get("sha256")), set()).add(doc_id)
            values = set(paragraph.get("chunk20_stride5_hashes", []))
            chunks.setdefault(doc_id, []).append((str(paragraph.get("sha256")), values))
    return exact, chunks


def scan(paragraphs: list[str], manifest: dict[str, Any], exceptions: set[tuple[str, str]] | None = None) -> dict[str, Any]:
    exceptions = set() if exceptions is None else exceptions
    exact_index, chunk_index = source_index(manifest)
    findings = []
    reviewed = 0
    for paragraph_number, raw in enumerate(paragraphs, 1):
        norm = normalize(raw)
        if len(norm) < int(manifest.get("minimum_paragraph_chars", 80)):
            continue
        reviewed += 1
        paragraph_sha = digest(norm)
        for source_id in sorted(exact_index.get(paragraph_sha, set())):
            if (paragraph_sha, source_id) not in exceptions:
                findings.append({"type": "exact_paragraph", "paragraph": paragraph_number, "candidate_sha256": paragraph_sha, "source_id": source_id})
        candidate_chunks = {
            digest(norm[index : index + 20])[:24]
            for index in range(max(0, len(norm) - 19))
        }
        for source_id, source_paragraphs in chunk_index.items():
            for source_sha, source_chunks in source_paragraphs:
                matches = candidate_chunks & source_chunks
                if len(matches) >= 2 and paragraph_sha != source_sha and (paragraph_sha, source_id) not in exceptions:
                    findings.append({"type": "long_contiguous_candidate", "paragraph": paragraph_number, "candidate_sha256": paragraph_sha, "source_id": source_id, "matching_chunk_count": len(matches)})
                    break
    unique = []
    seen = set()
    for finding in findings:
        key = (finding["type"], finding["paragraph"], finding["source_id"])
        if key not in seen:
            unique.append(finding)
            seen.add(key)
    return {
        "status": "PASS" if not unique else "FAIL",
        "reason": "FS_APPROVED_CORPUS_FIT_PASS" if not unique else "FS_APPROVED_CORPUS_FIT_FAIL_LONG_COPY",
        "paragraphs_reviewed": reviewed,
        "findings": unique,
        "finding_count": len(unique),
    }


def synthetic_manifest(source_text: str) -> dict[str, Any]:
    norm = normalize(source_text)
    chunks = sorted({digest(norm[index : index + 20])[:24] for index in range(0, len(norm) - 19, 5)})
    return {
        "schema_version": 2,
        "minimum_paragraph_chars": 80,
        "documents": [{"id": "FSR-X", "paragraphs": [{"sha256": digest(norm), "chunk20_stride5_hashes": chunks}]}],
    }


def self_test() -> dict[str, Any]:
    source = "该项目通过当前工艺设备和运营组织完成产品生产并建立质量追溯体系同时以项目专属市场需求作为产能配置和收入测算依据从而形成可以复核的建设投资运营财务链条并将采购交付回款现金流与实施节点统一纳入当前项目管理"
    manifest = synthetic_manifest(source)
    safe = "本项目面向区域公共服务需求建设一套独立的信息系统并通过接口测试权限管理和运行验收确认交付质量项目投资与运维费用按照当前报价和实施周期单独测算"
    embedded = "当前项目另行形成方案并使用独立事实。" + source[15:80] + "其余建设参数和财务输入全部来自当前项目资料。"
    exact_result = scan([source], manifest)
    safe_result = scan([safe], manifest)
    embedded_result = scan([embedded], manifest)
    source_sha = digest(normalize(source))
    exception_result = scan([source], manifest, {(source_sha, "FSR-X")})
    rows = [
        {"id": "CL1", "name": "independent current-project paragraph", "expected": "PASS", "actual": safe_result["status"], "matched": safe_result["status"] == "PASS"},
        {"id": "CL2", "name": "exact source paragraph", "expected": "FAIL", "actual": exact_result["status"], "matched": exact_result["status"] == "FAIL"},
        {"id": "CL3", "name": "embedded long contiguous source text", "expected": "FAIL", "actual": embedded_result["status"], "matched": embedded_result["status"] == "FAIL"},
        {"id": "CL4", "name": "documented fixed-text exception", "expected": "PASS", "actual": exception_result["status"], "matched": exception_result["status"] == "PASS"},
    ]
    errors = [row["id"] for row in rows if not row["matched"]]
    return {"status": "PASS" if not errors else "FAIL", "checks": len(rows), "fixture_regressions": rows, "errors": errors}


def default_manifest() -> Path:
    skills_root = Path(__file__).resolve().parents[2]
    return skills_root / "beiming-writing" / "references" / "feasibility-approved-corpus-fingerprints.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--manifest", type=Path, default=default_manifest())
    parser.add_argument("--exceptions", type=Path)
    args = parser.parse_args()
    if args.self_test:
        report = self_test()
    elif args.candidate:
        if not args.manifest.is_file():
            report = {"status": "FAIL", "reason": "CORPUS_FINGERPRINT_MANIFEST_MISSING"}
        else:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            raw_exceptions = json.loads(args.exceptions.read_text(encoding="utf-8")) if args.exceptions else []
            exceptions = {(str(item["candidate_sha256"]), str(item["source_id"])) for item in raw_exceptions}
            report = scan(candidate_paragraphs(args.candidate), manifest, exceptions)
            report["candidate"] = str(args.candidate)
            report["candidate_sha256"] = file_sha256(args.candidate)
    else:
        parser.error("provide --self-test or --candidate")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
