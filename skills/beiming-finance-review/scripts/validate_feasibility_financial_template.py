#!/usr/bin/env python3
"""Validate the designated feasibility financial workbook and its lineage."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


SOURCE_SHA = "9c731cb1cc829ace99eda4992d7fc77636764d857ae08e6ae1c2b88d5d598f3e"
NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def xl_content_fingerprint(path: Path) -> str:
    """Hash the workbook model under xl/ independently of package metadata."""
    digest = hashlib.sha256()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if name.endswith("/") or not name.startswith("xl/"):
                continue
            digest.update(name.encode("utf-8"))
            digest.update(b"\0")
            digest.update(archive.read(name))
    return digest.hexdigest()


def inspect_xlsx(path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rel_map = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels.findall(f"{{{NS_PKG_REL}}}Relationship")
        }
        sheets = []
        formula_count = 0
        sheet_formula_counts = {}
        for node in workbook.findall(f".//{{{NS_MAIN}}}sheet"):
            name = node.attrib["name"]
            target = rel_map[node.attrib[f"{{{NS_REL}}}id"]]
            target = target.lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            xml = ET.fromstring(archive.read(target))
            count = len(xml.findall(f".//{{{NS_MAIN}}}f"))
            sheets.append(name)
            sheet_formula_counts[name] = count
            formula_count += count
        defined_names = [
            node.attrib.get("name", "")
            for node in workbook.findall(f".//{{{NS_MAIN}}}definedName")
        ]
        external_links = sorted(name for name in names if name.startswith("xl/externalLinks/"))
        custom_properties = "docProps/custom.xml" in names
        # Legacy cell comments carry their author's name (revision v2_1 leaked one); the runtime asset ships none.
        comment_parts = sorted(n for n in names if re.match(r"xl/(comments\d*\.xml|threadedComments/|persons/|drawings/vmlDrawing)", n))
        core_text = archive.read("docProps/core.xml").decode("utf-8", errors="ignore") if "docProps/core.xml" in names else ""
    return {
        "sha256": sha256(path),
        "runtime_content_fingerprint_sha256": xl_content_fingerprint(path),
        "size_bytes": path.stat().st_size,
        "sheet_names": sheets,
        "sheet_count": len(sheets),
        "formula_count": formula_count,
        "sheet_formula_counts": sheet_formula_counts,
        "defined_names": defined_names,
        "external_link_count": len(external_links),
        "external_links": external_links,
        "custom_properties_present": custom_properties,
        "core_contains_personal_author": any(token in core_text for token in ("Administrator", "fangyuan", "方源")),
        "comment_parts": comment_parts,
    }


def validate(workbook: Path, manifest: dict[str, Any], project_mode: bool = False) -> dict[str, Any]:
    errors = []
    actual = inspect_xlsx(workbook)
    if manifest.get("native_recalculation_required") is not True:
        errors.append("NATIVE_RECALCULATION_REQUIREMENT_MISSING")
    expected_sheets = manifest.get("core_sheet_names", [])
    if actual["sheet_names"][: len(expected_sheets)] != expected_sheets:
        errors.append("CORE_SHEET_ORDER_CHANGED")
    if actual["formula_count"] < int(manifest.get("formula_cell_count", 0)):
        errors.append("TEMPLATE_FORMULA_LINEAGE_LOSS")
    if actual["external_link_count"]:
        errors.append("FORMULA_EXTERNAL_LINK_PRESENT")
    if not project_mode:
        if actual["sha256"] != manifest.get("runtime_asset_sha256"):
            errors.append("RUNTIME_ASSET_SHA_MISMATCH")
        if actual["runtime_content_fingerprint_sha256"] != manifest.get(
            "runtime_content_fingerprint_sha256"
        ):
            errors.append("RUNTIME_CONTENT_FINGERPRINT_MISMATCH")
        if actual["custom_properties_present"]:
            errors.append("RUNTIME_ASSET_CUSTOM_METADATA_PRESENT")
        if actual["core_contains_personal_author"]:
            errors.append("RUNTIME_ASSET_PERSONAL_AUTHOR_PRESENT")
        if actual["comment_parts"]:
            errors.append("RUNTIME_ASSET_COMMENT_PARTS_PRESENT")
    return {
        "status": "PASS" if not errors else "FAIL",
        "reason": "FS_FINANCIAL_TEMPLATE_FIT_PASS" if not errors else errors[0],
        "workbook": str(workbook),
        "inspection": actual,
        "errors": errors,
    }


def remove_one_formula(source: Path, target: Path) -> None:
    removed = False
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if not removed and info.filename.startswith("xl/worksheets/sheet") and info.filename.endswith(".xml"):
                root = ET.fromstring(data)
                formula = root.find(f".//{{{NS_MAIN}}}f")
                if formula is not None:
                    parent = next((node for node in root.iter() if formula in list(node)), None)
                    if parent is not None:
                        parent.remove(formula)
                        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                        removed = True
            dst.writestr(info, data)
    if not removed:
        raise RuntimeError("fixture workbook had no formula to remove")


def default_paths() -> tuple[Path, Path]:
    skills_root = Path(__file__).resolve().parents[2]
    manifest = skills_root / "beiming-writing" / "references" / "feasibility-financial-template-manifest.json"
    asset = skills_root / "beiming-writing" / "assets" / "feasibility-financial-template" / "讲课测算专用.xlsx"
    return manifest, asset


def self_test(manifest_path: Path, asset: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = []
    actual = validate(asset, manifest)
    rows.append({"id": "FT1", "name": "runtime template identity and topology", "expected": "PASS", "actual": actual["status"], "matched": actual["status"] == "PASS"})
    wrong_identity_manifest = dict(manifest)
    wrong_identity_manifest["runtime_content_fingerprint_sha256"] = "0" * 64
    wrong_identity = validate(asset, wrong_identity_manifest)
    rows.append({"id": "FT4", "name": "runtime content fingerprint mismatch is detected", "expected": "FAIL", "actual": wrong_identity["status"], "reason": wrong_identity["reason"], "matched": wrong_identity["status"] == "FAIL" and "RUNTIME_CONTENT_FINGERPRINT_MISMATCH" in wrong_identity["errors"]})
    with tempfile.TemporaryDirectory(prefix="beiming-fs-finance-") as tmp:
        broken = Path(tmp) / "formula-removed.xlsx"
        remove_one_formula(asset, broken)
        broken_result = validate(broken, manifest, project_mode=True)
        rows.append({"id": "FT2", "name": "formula removal is detected", "expected": "FAIL", "actual": broken_result["status"], "reason": broken_result["reason"], "matched": broken_result["status"] == "FAIL" and broken_result["reason"] == "TEMPLATE_FORMULA_LINEAGE_LOSS"})
        copied = Path(tmp) / "project-copy.xlsx"
        shutil.copy2(asset, copied)
        copied_result = validate(copied, manifest, project_mode=True)
        rows.append({"id": "FT3", "name": "unchanged project copy preserves formula topology", "expected": "PASS", "actual": copied_result["status"], "matched": copied_result["status"] == "PASS"})
        commented = Path(tmp) / "comment-added.xlsx"
        with zipfile.ZipFile(asset) as src, zipfile.ZipFile(commented, "w", zipfile.ZIP_DEFLATED) as dst:
            for item in src.infolist():
                dst.writestr(item, src.read(item.filename))
            dst.writestr("xl/comments1.xml", "<comments/>")
        commented_identity = dict(manifest, runtime_asset_sha256=sha256(commented), runtime_content_fingerprint_sha256=xl_content_fingerprint(commented))
        commented_result = validate(commented, commented_identity)
        rows.append({"id": "FT5", "name": "legacy comment parts in the runtime asset are detected", "expected": "FAIL", "actual": commented_result["status"], "reason": commented_result["reason"], "matched": commented_result["errors"] == ["RUNTIME_ASSET_COMMENT_PARTS_PRESENT"]})
    errors = [row["id"] for row in rows if not row["matched"]]
    return {
        "status": "PASS" if not errors else "FAIL",
        "checks": len(rows),
        "fixture_regressions": rows,
        "source_sha256": manifest.get("source_sha256"),
        "runtime_asset_sha256": actual["inspection"]["sha256"],
        "errors": errors,
    }


def main() -> int:
    default_manifest, default_asset = default_paths()
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--manifest", type=Path, default=default_manifest)
    parser.add_argument("--workbook", type=Path, default=default_asset)
    parser.add_argument("--project-mode", action="store_true")
    args = parser.parse_args()
    if not args.manifest.is_file() or not args.workbook.is_file():
        report = {"status": "FAIL", "reason": "TEMPLATE_OR_MANIFEST_MISSING", "manifest": str(args.manifest), "workbook": str(args.workbook)}
    else:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        if manifest.get("source_sha256") != SOURCE_SHA:
            report = {"status": "FAIL", "reason": "SOURCE_SHA_MISMATCH"}
        elif args.self_test:
            report = self_test(args.manifest, args.workbook)
        else:
            report = validate(args.workbook, manifest, project_mode=args.project_mode)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
