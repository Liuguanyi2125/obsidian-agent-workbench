#!/usr/bin/env python3
"""Render exact catalog slides on demand with LibreOffice and Poppler.

The full library keeps one fast first-slide preview per deck.  This utility is
the second-stage renderer: after retrieval has narrowed the candidates, it
exports only the requested source slide to PDF and rasterizes that page to PNG.
Rendered files are cached by stable ``slide_id`` and source fingerprint.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PR_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
R_ID = f"{{{R_NS}}}id"


def single_slide_view(source: Path, source_slide: int, destination: Path) -> None:
    """Clone an OOXML deck while exposing only the requested slide in sldIdLst.

    Some large, otherwise valid decks are rejected by LibreOffice when all
    hundreds of slides are active.  Keeping package parts but pruning the
    presentation's slide list gives the renderer a smaller logical document
    without mutating the source archive.
    """

    presentation_name = "ppt/presentation.xml"
    rels_name = "ppt/_rels/presentation.xml.rels"
    with zipfile.ZipFile(source) as package:
        presentation = ET.fromstring(package.read(presentation_name))
        slide_list = presentation.find(f"{{{P_NS}}}sldIdLst")
        if slide_list is None:
            raise RuntimeError("presentation has no p:sldIdLst")
        slide_ids = list(slide_list)
        if source_slide < 1 or source_slide > len(slide_ids):
            raise RuntimeError(f"slide {source_slide} outside 1..{len(slide_ids)}")
        selected = slide_ids[source_slide - 1]
        selected_rel_id = selected.get(R_ID, "")
        if not selected_rel_id:
            raise RuntimeError("selected p:sldId has no relationship id")
        for slide_id in slide_ids:
            if slide_id is not selected:
                slide_list.remove(slide_id)

        relationships = ET.fromstring(package.read(rels_name))
        for relationship in list(relationships):
            rel_type = relationship.get("Type", "")
            if rel_type.endswith("/slide") and relationship.get("Id", "") != selected_rel_id:
                relationships.remove(relationship)

        modified = {
            presentation_name: ET.tostring(presentation, encoding="utf-8", xml_declaration=True),
            rels_name: ET.tostring(relationships, encoding="utf-8", xml_declaration=True),
        }
        with zipfile.ZipFile(destination, "w") as output:
            output.comment = package.comment
            for info in package.infolist():
                output.writestr(info, modified.get(info.filename, package.read(info.filename)))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--slide-id", action="append", default=[])
    parser.add_argument(
        "--results-json",
        action="append",
        default=[],
        type=Path,
        help="Search result JSON containing results[].slide_id; may be repeated.",
    )
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--dpi", type=int, default=120)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def atomic_text(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"schema": "ppt-exact-slide-previews/v1", "slides": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"schema": "ppt-exact-slide-previews/v1", "slides": {}}
    if not isinstance(payload, dict) or not isinstance(payload.get("slides"), dict):
        return {"schema": "ppt-exact-slide-previews/v1", "slides": {}}
    return payload


def slide_ids_from_results(paths: list[Path]) -> list[str]:
    slide_ids: list[str] = []
    for path in paths:
        payload = json.loads(path.expanduser().resolve().read_text(encoding="utf-8"))
        for result in payload.get("results", []):
            slide_id = str(result.get("slide_id") or "").strip()
            if slide_id:
                slide_ids.append(slide_id)
    return slide_ids


def unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def render_one(
    *,
    soffice: str,
    pdftoppm: str,
    source: Path,
    source_slide: int,
    destination: Path,
    dpi: int,
    timeout: int,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="ppt-exact-slide-") as temporary:
        temporary_dir = Path(temporary)
        profile = temporary_dir / "libreoffice-profile"
        profile.mkdir()
        export_dir = temporary_dir / "export"
        export_dir.mkdir()
        filter_value = (
            "pdf:impress_pdf_Export:"
            + json.dumps(
                {"PageRange": {"type": "string", "value": str(source_slide)}},
                separators=(",", ":"),
            )
        )
        def convert(input_path: Path, page_range: int) -> subprocess.CompletedProcess[str]:
            current_filter = (
                "pdf:impress_pdf_Export:"
                + json.dumps(
                    {"PageRange": {"type": "string", "value": str(page_range)}},
                    separators=(",", ":"),
                )
            )
            return subprocess.run(
                [
                    soffice,
                    f"-env:UserInstallation={profile.resolve().as_uri()}",
                    "--headless",
                    "--convert-to",
                    current_filter,
                    "--outdir",
                    str(export_dir),
                    str(input_path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
            )

        converted = convert(source, source_slide)
        pdfs = sorted(export_dir.glob("*.pdf"))
        used_single_slide_view = False
        first_failure = ""
        if converted.returncode != 0 or len(pdfs) != 1 or pdfs[0].stat().st_size == 0:
            first_failure = (
                f"returncode={converted.returncode}, pdf_count={len(pdfs)}, "
                f"stdout={converted.stdout.strip()!r}, stderr={converted.stderr.strip()!r}"
            )
            for pdf in pdfs:
                pdf.unlink()
            if source.suffix.casefold() in {".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm"}:
                logical_source = temporary_dir / "single-slide-view.pptx"
                single_slide_view(source, source_slide, logical_source)
                converted = convert(logical_source, 1)
                pdfs = sorted(export_dir.glob("*.pdf"))
                used_single_slide_view = True
        if converted.returncode != 0 or len(pdfs) != 1 or pdfs[0].stat().st_size == 0:
            raise RuntimeError(
                "LibreOffice export failed: "
                f"returncode={converted.returncode}, pdf_count={len(pdfs)}, "
                f"stdout={converted.stdout.strip()!r}, stderr={converted.stderr.strip()!r}; "
                f"initial_attempt={first_failure!r}"
            )
        raster_stem = temporary_dir / "slide"
        rasterized = subprocess.run(
            [
                pdftoppm,
                "-png",
                "-f",
                "1",
                "-singlefile",
                "-r",
                str(dpi),
                str(pdfs[0]),
                str(raster_stem),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
        rendered = raster_stem.with_suffix(".png")
        if rasterized.returncode != 0 or not rendered.is_file() or rendered.stat().st_size == 0:
            raise RuntimeError(
                "pdftoppm rasterization failed: "
                f"returncode={rasterized.returncode}, stderr={rasterized.stderr.strip()!r}"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_destination = destination.with_name(f".{destination.name}.tmp-{os.getpid()}")
        shutil.copy2(rendered, temporary_destination)
        os.replace(temporary_destination, destination)
        return {
            "libreoffice_stdout": converted.stdout.strip(),
            "libreoffice_stderr": converted.stderr.strip(),
            "single_slide_view": used_single_slide_view,
            "bytes": destination.stat().st_size,
        }


def main() -> int:
    args = parse_args()
    if args.dpi < 36 or args.dpi > 600:
        raise SystemExit("--dpi must be between 36 and 600")
    if args.timeout < 10:
        raise SystemExit("--timeout must be at least 10 seconds")

    catalog_path = args.catalog.expanduser().resolve()
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    output_dir = (args.output_dir or catalog_path.parent / "previews/slides").expanduser().resolve()
    manifest_path = output_dir / "exact-slide-previews.json"
    manifest = load_manifest(manifest_path)
    slide_ids = unique(
        [str(value).strip() for value in args.slide_id]
        + slide_ids_from_results(args.results_json)
    )
    if not slide_ids:
        raise SystemExit("Provide at least one --slide-id or --results-json")

    slide_by_id = {
        str(slide.get("slide_id")): slide
        for slide in catalog.get("slides", [])
        if slide.get("slide_id")
    }
    deck_by_id = {
        str(deck.get("deck_id")): deck
        for deck in catalog.get("decks", [])
        if deck.get("deck_id")
    }
    soffice = shutil.which("soffice")
    pdftoppm = shutil.which("pdftoppm")
    if not soffice or not pdftoppm:
        raise SystemExit(
            "Exact preview requires soffice and pdftoppm on PATH. "
            f"Detected: soffice={soffice!r}, pdftoppm={pdftoppm!r}"
        )

    rendered: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    manifest_slides = manifest.setdefault("slides", {})
    for slide_id in slide_ids:
        slide = slide_by_id.get(slide_id)
        if not slide:
            failures.append({"slide_id": slide_id, "error": "slide_id not found in catalog"})
            continue
        deck = deck_by_id.get(str(slide.get("deck_id")), {})
        source = Path(slide.get("source_pptx") or deck.get("absolute_path") or "").expanduser().resolve()
        source_slide = int(slide.get("source_slide") or slide.get("template_page") or 0)
        destination = output_dir / f"{slide_id}.png"
        try:
            stat = source.stat()
            fingerprint = f"{stat.st_size}:{stat.st_mtime_ns}"
            previous = manifest_slides.get(slide_id, {})
            cached = bool(
                not args.force
                and destination.is_file()
                and destination.stat().st_size > 0
                and previous.get("source_fingerprint") == fingerprint
                and int(previous.get("source_slide", 0)) == source_slide
                and int(previous.get("dpi", 0)) == args.dpi
            )
            details: dict[str, Any] = {}
            if not cached:
                details = render_one(
                    soffice=soffice,
                    pdftoppm=pdftoppm,
                    source=source,
                    source_slide=source_slide,
                    destination=destination,
                    dpi=args.dpi,
                    timeout=args.timeout,
                )
            record = {
                "slide_id": slide_id,
                "deck_id": slide.get("deck_id", ""),
                "source": str(source),
                "source_slide": source_slide,
                "preview": str(destination),
                "preview_kind": "libreoffice_exact_slide",
                "source_fingerprint": fingerprint,
                "dpi": args.dpi,
                "cached": cached,
                "rendered_at": previous.get("rendered_at") if cached else utc_now(),
                "bytes": destination.stat().st_size,
                **details,
            }
            manifest_slides[slide_id] = {
                key: value
                for key, value in record.items()
                if key not in {"cached", "libreoffice_stdout", "libreoffice_stderr"}
            }
            rendered.append(record)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            failures.append(
                {
                    "slide_id": slide_id,
                    "source": str(source),
                    "source_slide": source_slide,
                    "error_type": type(error).__name__,
                    "error": str(error),
                }
            )

    manifest["catalog"] = str(catalog_path)
    manifest["updated_at"] = utc_now()
    manifest["renderer"] = {
        "soffice": soffice,
        "pdftoppm": pdftoppm,
        "warning": "LibreOffice preview is optional and can reject valid PowerPoint files. A rendered image is only for candidate inspection; native PowerPoint/WPS QA remains required.",
    }
    atomic_text(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    result = {
        "requested": len(slide_ids),
        "rendered_or_cached": len(rendered),
        "failures": failures,
        "failure_count": len(failures),
        "manifest": str(manifest_path),
        "results": rendered,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
