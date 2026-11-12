#!/usr/bin/env python3
"""Build a read-only, incremental element index for an OOXML PPT library.

The existing ``ppt-template-catalog`` answers "which slide may fit?".  This
tool adds the object-level answer: exact deck/page/shape, group nesting,
geometry, nearby semantic text, relationship closure, animation targets and a
fail-closed import recommendation.

The source presentations are *only* opened for reading.  All generated files
are written below ``--output-dir``.  The public index is JSONL so a full library
does not need to be held in memory by a search UI.

Default record policy deliberately avoids a million low-value rectangles and
text boxes.  It emits reusable top-level groups, pictures, charts, tables,
connectors, custom geometry and complex graphic frames, plus nested groups and
one timing asset per animated slide.  Primitive/text counts are retained in
``decks.jsonl``.  ``--include-primitives`` is available for forensic runs.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
import os
import posixpath
import re
import shlex
import sys
import tempfile
import zipfile
from collections import Counter, deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator, Sequence

try:
    from lxml import etree
except ImportError as exc:  # pragma: no cover - exercised only on unprepared hosts
    raise SystemExit(
        "index_ppt_elements.py requires lxml (the bundled workspace Python includes it)."
    ) from exc


SCHEMA = "ppt-element-catalog/element-v1"
SUMMARY_SCHEMA = "ppt-element-catalog/summary-v1"
CACHE_SCHEMA = "ppt-element-catalog/cache-v1"
PARSER_VERSION = "0.1.0"
NORMALIZATION_PROFILE = "ppt-element-normalization/v1-lite"
FILTER_POLICY_REUSABLE = "reusable-components-v1"
FILTER_POLICY_ALL = "all-visual-elements-v1"

SUPPORTED_EXTENSIONS = {".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm"}
MAX_XML_BYTES = 128 * 1024 * 1024
MAX_DEPENDENCIES = 256
MAX_ANIMATION_EFFECTS = 64
MAX_TEXT_SAMPLE = 240

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
DGM_NS = "http://schemas.openxmlformats.org/drawingml/2006/diagram"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"

NS = {
    "p": P_NS,
    "a": A_NS,
    "c": C_NS,
    "dgm": DGM_NS,
    "r": R_NS,
    "rel": REL_NS,
    "ct": CT_NS,
    "mc": MC_NS,
}

R_ID = f"{{{R_NS}}}id"
R_EMBED = f"{{{R_NS}}}embed"
R_LINK = f"{{{R_NS}}}link"

REL_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
SAFE_STATIC_REL_TAILS = {"image"}
SAFE_CHART_REL_TAILS = {"package", "chartStyle", "chartColorStyle", "image"}

IMPORTER_PATH = Path(
    "/Users/fangyuan/Documents/New project/tools/ppt-ooxml-importer/ppt_ooxml_importer.py"
)

SHAPE_TAGS = {
    f"{{{P_NS}}}sp",
    f"{{{P_NS}}}pic",
    f"{{{P_NS}}}cxnSp",
    f"{{{P_NS}}}grpSp",
    f"{{{P_NS}}}graphicFrame",
    f"{{{P_NS}}}contentPart",
}

CNVPR_PATHS = {
    "sp": "p:nvSpPr/p:cNvPr",
    "pic": "p:nvPicPr/p:cNvPr",
    "cxnSp": "p:nvCxnSpPr/p:cNvPr",
    "grpSp": "p:nvGrpSpPr/p:cNvPr",
    "graphicFrame": "p:nvGraphicFramePr/p:cNvPr",
    "contentPart": "p:nvContentPartPr/p:cNvPr",
}

GENERIC_SHAPE_NAMES = re.compile(
    r"^(?:shape|group|picture|text ?box|freeform|rectangle|line|connector|graphic|"
    r"组合|形状|图片|文本框|自由曲线|矩形|直线|连接符)\s*\d*$",
    re.IGNORECASE,
)


class CatalogError(RuntimeError):
    """Expected, deck-local indexing failure."""


@dataclass(frozen=True)
class Relationship:
    rid: str
    rel_type: str
    target: str
    target_mode: str | None

    @property
    def external(self) -> bool:
        return (self.target_mode or "").casefold() == "external"

    @property
    def tail(self) -> str:
        return self.rel_type.rsplit("/", 1)[-1]


@dataclass(frozen=True)
class GroupMap:
    """Axis-aligned child-coordinate mapping for one p:grpSp."""

    off_x: float
    off_y: float
    ext_cx: float
    ext_cy: float
    ch_off_x: float
    ch_off_y: float
    ch_ext_cx: float
    ch_ext_cy: float
    rotation_deg: float
    flip_h: bool
    flip_v: bool


@dataclass
class ShapeInfo:
    element: etree._Element
    local: str
    depth: int
    z_order: int
    tree_position: tuple[int, ...]
    shape_id: int | None
    shape_id_raw: str
    name: str
    alt_text: str
    path_segments: tuple[str, ...]
    path_ids: tuple[int | None, ...]
    parent_group_path: tuple[int | None, ...]
    top_level_shape_id: int | None
    top_level_shape_path: str
    local_bbox: dict[str, Any] | None
    slide_bbox: dict[str, Any] | None
    text: str
    placeholder_type: str
    max_font_pt: float
    kind: str
    geometry_type: str | None
    graphic_data_uri: str | None
    selected: bool


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).casefold() in {"1", "true", "yes", "y"}


def compact_text(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u200b", "")
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def text_sample(value: str, limit: int = MAX_TEXT_SAMPLE) -> str:
    value = compact_text(value)
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_c14n(element: etree._Element) -> bytes:
    return etree.tostring(element, method="c14n", exclusive=False, with_comments=False)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def atomic_write_json(path: Path, payload: Any, *, indent: int | None = 2) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=indent, sort_keys=False)
    atomic_write_text(path, text + "\n")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index reusable OOXML PowerPoint elements without modifying source decks."
    )
    parser.add_argument(
        "--catalog",
        required=True,
        type=Path,
        help="Existing ppt-template-catalog catalog.json or decks.csv.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Destination for elements.jsonl, decks.jsonl, summary and cache.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Index only the first N deterministic catalog decks (smoke-test aid).",
    )
    incremental = parser.add_mutually_exclusive_group()
    incremental.add_argument(
        "--incremental",
        dest="incremental",
        action="store_true",
        default=True,
        help="Reuse unchanged per-deck cache shards (default).",
    )
    incremental.add_argument(
        "--no-incremental",
        dest="incremental",
        action="store_false",
        help="Ignore prior cache shards and reparse selected decks.",
    )
    parser.add_argument(
        "--cache",
        "--cache-dir",
        dest="cache_dir",
        type=Path,
        help="Cache directory; default is <output-dir>/.cache/decks.",
    )
    parser.add_argument(
        "--no-cache-write",
        action="store_true",
        help="Read an existing cache when incremental, but do not update cache shards.",
    )
    parser.add_argument(
        "--include-primitives",
        action="store_true",
        help="Emit every visual shape; default emits reusable components only.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=min(4, max(1, os.cpu_count() or 1)),
        help="Parallel deck readers (default: min(4, CPU count)).",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress per-deck progress on stderr."
    )
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error("--limit must be zero or positive")
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    return args


def _csv_rows(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def catalog_decks(path: Path) -> tuple[list[dict[str, Any]], str]:
    """Load only deck rows; prefer the compact sibling decks.csv when present."""

    path = path.expanduser().resolve()
    if not path.is_file():
        raise CatalogError(f"catalog does not exist: {path}")
    if path.suffix.casefold() == ".csv":
        return list(_csv_rows(path)), "decks_csv"
    if path.suffix.casefold() != ".json":
        raise CatalogError("--catalog must be catalog.json or decks.csv")

    sibling_csv = path.with_name("decks.csv")
    if sibling_csv.is_file():
        return list(_csv_rows(sibling_csv)), "sibling_decks_csv"

    # Fallback for portable copies that contain only catalog.json.  The local
    # canonical catalog has decks.csv, so the 275 MB slides array is normally
    # never loaded by this tool.
    with path.open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    rows = payload.get("decks")
    if not isinstance(rows, list):
        raise CatalogError(f"catalog has no decks array: {path}")
    return [row for row in rows if isinstance(row, dict)], "catalog_json"


def normalized_deck_row(row: dict[str, Any]) -> dict[str, Any]:
    source = row.get("absolute_path") or row.get("source_pptx") or ""
    relative = row.get("relative_path") or row.get("deck_relative_path") or ""
    deck_id = str(row.get("deck_id") or "")
    if not deck_id:
        deck_id = "deck-" + hashlib.sha256(str(relative).casefold().encode()).hexdigest()[:20]
    return {
        "deck_id": deck_id,
        "absolute_path": str(source),
        "relative_path": str(relative),
        "filename": str(row.get("filename") or Path(str(source)).name),
        "deck_name": str(row.get("deck_name") or Path(str(source)).stem),
        "collection": str(row.get("collection") or ""),
        "asset_kind": str(row.get("asset_kind") or ""),
        "extension": str(row.get("extension") or Path(str(source)).suffix).casefold(),
        "size_bytes": as_int(row.get("size_bytes")),
        "mtime_ns": as_int(row.get("mtime_ns")),
        "sha256": str(row.get("sha256") or "").casefold(),
        "source_fingerprint": str(row.get("source_fingerprint") or ""),
        "slide_count_catalog": as_int(row.get("slide_count")),
        "deck_preview": str(row.get("preview") or ""),
        "preview_kind": str(row.get("preview_kind") or ""),
        "is_duplicate": as_bool(row.get("is_duplicate")),
        "duplicate_of_deck_id": str(row.get("duplicate_of_deck_id") or ""),
    }


def xml_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        recover=False,
        remove_blank_text=False,
        huge_tree=False,
    )


def read_part(archive: zipfile.ZipFile, part: str) -> bytes:
    part = part.lstrip("/")
    try:
        info = archive.getinfo(part)
    except KeyError as exc:
        raise CatalogError(f"missing package part: {part}") from exc
    if info.file_size > MAX_XML_BYTES and part.casefold().endswith((".xml", ".rels")):
        raise CatalogError(f"XML part exceeds {MAX_XML_BYTES} bytes: {part}")
    return archive.read(info)


def read_xml(archive: zipfile.ZipFile, part: str) -> etree._Element:
    try:
        return etree.fromstring(read_part(archive, part), parser=xml_parser())
    except etree.XMLSyntaxError as exc:
        raise CatalogError(f"invalid XML in {part}: {exc}") from exc


def rels_path(source_part: str) -> str:
    directory, filename = posixpath.split(source_part)
    return posixpath.join(directory, "_rels", filename + ".rels")


def resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def relationships(archive: zipfile.ZipFile, source_part: str) -> dict[str, Relationship]:
    part = rels_path(source_part)
    if part not in archive.namelist():
        return {}
    root = read_xml(archive, part)
    result: dict[str, Relationship] = {}
    for node in root.findall(f"{{{REL_NS}}}Relationship"):
        rid = node.get("Id", "")
        if not rid:
            continue
        if rid in result:
            raise CatalogError(f"duplicate relationship id {rid} in {part}")
        result[rid] = Relationship(
            rid=rid,
            rel_type=node.get("Type", ""),
            target=node.get("Target", ""),
            target_mode=node.get("TargetMode"),
        )
    return result


def content_types(archive: zipfile.ZipFile) -> tuple[dict[str, str], dict[str, str]]:
    root = read_xml(archive, "[Content_Types].xml")
    defaults: dict[str, str] = {}
    overrides: dict[str, str] = {}
    for node in root:
        local = local_name(node.tag)
        if local == "Default":
            defaults[node.get("Extension", "").casefold()] = node.get("ContentType", "")
        elif local == "Override":
            overrides[node.get("PartName", "").lstrip("/")] = node.get("ContentType", "")
    return defaults, overrides


def content_type_for(
    part: str, defaults: dict[str, str], overrides: dict[str, str]
) -> str:
    if part in overrides:
        return overrides[part]
    return defaults.get(PurePosixPath(part).suffix.lstrip(".").casefold(), "")


def presentation_slides(
    archive: zipfile.ZipFile,
) -> tuple[list[dict[str, Any]], int, int]:
    part = "ppt/presentation.xml"
    root = read_xml(archive, part)
    rel_by_id = relationships(archive, part)
    size = root.find("p:sldSz", namespaces=NS)
    slide_width = as_int(size.get("cx")) if size is not None else 0
    slide_height = as_int(size.get("cy")) if size is not None else 0
    rows: list[dict[str, Any]] = []
    slide_list = root.find("p:sldIdLst", namespaces=NS)
    if slide_list is not None:
        for page, node in enumerate(slide_list.findall("p:sldId", namespaces=NS), start=1):
            rid = node.get(R_ID, "")
            rel = rel_by_id.get(rid)
            if rel is None or rel.external:
                raise CatalogError(f"slide {page} has unresolved/external relationship {rid}")
            target = resolve_target(part, rel.target)
            if target not in archive.namelist():
                raise CatalogError(f"slide {page} is missing part {target}")
            rows.append(
                {
                    "page": page,
                    "presentation_sld_id": node.get("id", ""),
                    "presentation_rid": rid,
                    "slide_part": target,
                }
            )
    if not rows:
        slide_parts = sorted(
            (
                name
                for name in archive.namelist()
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
            ),
            key=lambda item: as_int(re.search(r"(\d+)", item).group(1)) if re.search(r"(\d+)", item) else 0,
        )
        rows = [
            {
                "page": page,
                "presentation_sld_id": "",
                "presentation_rid": "",
                "slide_part": slide_part,
            }
            for page, slide_part in enumerate(slide_parts, start=1)
        ]
    return rows, slide_width, slide_height


def own_cnvpr(element: etree._Element) -> etree._Element | None:
    path = CNVPR_PATHS.get(local_name(element.tag))
    return element.find(path, namespaces=NS) if path else None


def paragraphs_text(element: etree._Element) -> str:
    paragraphs: list[str] = []
    for paragraph in element.findall(".//a:p", namespaces=NS):
        value = compact_text("".join(node.text or "" for node in paragraph.findall(".//a:t", NS)))
        if value:
            paragraphs.append(value)
    return "\n".join(paragraphs)


def max_font_points(element: etree._Element) -> float:
    values: list[int] = []
    for node in element.xpath(".//*[@sz]"):
        raw = node.get("sz", "")
        if raw.isdigit():
            values.append(int(raw))
    return max(values, default=0) / 100.0


def placeholder_type(element: etree._Element) -> str:
    local = local_name(element.tag)
    path = {
        "sp": "p:nvSpPr/p:nvPr/p:ph",
        "pic": "p:nvPicPr/p:nvPr/p:ph",
        "graphicFrame": "p:nvGraphicFramePr/p:nvPr/p:ph",
    }.get(local)
    node = element.find(path, namespaces=NS) if path else None
    return node.get("type", "body") if node is not None else ""


def _xfrm(element: etree._Element) -> etree._Element | None:
    local = local_name(element.tag)
    if local == "grpSp":
        return element.find("p:grpSpPr/a:xfrm", namespaces=NS)
    if local == "graphicFrame":
        return element.find("p:xfrm", namespaces=NS)
    if local == "contentPart":
        return element.find("p:xfrm", namespaces=NS)
    return element.find("p:spPr/a:xfrm", namespaces=NS)


def local_bbox(element: etree._Element) -> dict[str, Any] | None:
    transform = _xfrm(element)
    if transform is None:
        return None
    offset = transform.find("a:off", namespaces=NS)
    extent = transform.find("a:ext", namespaces=NS)
    if offset is None or extent is None:
        return None
    return {
        "x": float(as_int(offset.get("x"))),
        "y": float(as_int(offset.get("y"))),
        "cx": float(as_int(extent.get("cx"))),
        "cy": float(as_int(extent.get("cy"))),
        "rotation_deg": as_int(transform.get("rot")) / 60000.0,
        "flip_h": as_bool(transform.get("flipH")),
        "flip_v": as_bool(transform.get("flipV")),
    }


def group_map(element: etree._Element) -> GroupMap | None:
    transform = _xfrm(element)
    if transform is None:
        return None
    offset = transform.find("a:off", namespaces=NS)
    extent = transform.find("a:ext", namespaces=NS)
    child_offset = transform.find("a:chOff", namespaces=NS)
    child_extent = transform.find("a:chExt", namespaces=NS)
    if offset is None or extent is None or child_offset is None or child_extent is None:
        return None
    return GroupMap(
        off_x=float(as_int(offset.get("x"))),
        off_y=float(as_int(offset.get("y"))),
        ext_cx=float(as_int(extent.get("cx"))),
        ext_cy=float(as_int(extent.get("cy"))),
        ch_off_x=float(as_int(child_offset.get("x"))),
        ch_off_y=float(as_int(child_offset.get("y"))),
        ch_ext_cx=float(as_int(child_extent.get("cx"))),
        ch_ext_cy=float(as_int(child_extent.get("cy"))),
        rotation_deg=as_int(transform.get("rot")) / 60000.0,
        flip_h=as_bool(transform.get("flipH")),
        flip_v=as_bool(transform.get("flipV")),
    )


def apply_group_maps(
    bbox: dict[str, Any] | None, ancestor_maps: Sequence[GroupMap | None]
) -> dict[str, Any] | None:
    if bbox is None:
        return None
    x, y, cx, cy = bbox["x"], bbox["y"], bbox["cx"], bbox["cy"]
    approximate = bool(bbox.get("rotation_deg") or bbox.get("flip_h") or bbox.get("flip_v"))
    for mapping in reversed(ancestor_maps):
        if mapping is None or mapping.ch_ext_cx == 0 or mapping.ch_ext_cy == 0:
            approximate = True
            continue
        sx = mapping.ext_cx / mapping.ch_ext_cx
        sy = mapping.ext_cy / mapping.ch_ext_cy
        x = mapping.off_x + (x - mapping.ch_off_x) * sx
        y = mapping.off_y + (y - mapping.ch_off_y) * sy
        cx *= abs(sx)
        cy *= abs(sy)
        if mapping.rotation_deg or mapping.flip_h or mapping.flip_v:
            approximate = True
    return {
        "x": int(round(x)),
        "y": int(round(y)),
        "cx": int(round(cx)),
        "cy": int(round(cy)),
        "geometry_status": "axis_aligned_approx" if approximate else "exact",
    }


def geometry_type(element: etree._Element) -> str | None:
    local = local_name(element.tag)
    if local == "pic":
        return "picture"
    if local == "grpSp":
        return "group"
    if local == "graphicFrame":
        return "graphic_frame"
    shape_properties = element.find("p:spPr", namespaces=NS)
    if shape_properties is None:
        return "connector" if local == "cxnSp" else None
    custom = shape_properties.find("a:custGeom", namespaces=NS)
    if custom is not None:
        return "custom"
    preset = shape_properties.find("a:prstGeom", namespaces=NS)
    if preset is not None:
        return preset.get("prst", "preset")
    return "unknown"


def graphic_data_uri(element: etree._Element) -> str | None:
    node = element.find("a:graphic/a:graphicData", namespaces=NS)
    return node.get("uri") if node is not None else None


def classify_kind(element: etree._Element) -> str:
    local = local_name(element.tag)
    if local == "grpSp":
        return "group"
    if local == "pic":
        return "picture"
    if local == "cxnSp":
        return "connector"
    if local == "contentPart":
        return "unknown"
    if local == "graphicFrame":
        uri = graphic_data_uri(element) or ""
        if element.find(".//c:chart", namespaces=NS) is not None or uri == C_NS:
            return "chart"
        if element.find(".//a:tbl", namespaces=NS) is not None or uri.endswith("/table"):
            return "table"
        if element.find(".//dgm:relIds", namespaces=NS) is not None or "diagram" in uri:
            return "diagram"
        return "unknown"
    return "shape"


def default_selected(element: etree._Element, depth: int, include_primitives: bool) -> bool:
    if include_primitives:
        return True
    local = local_name(element.tag)
    if local == "grpSp":
        return True  # top-level and nested groups are independently searchable
    if depth > 0:
        return False
    if local in {"pic", "cxnSp", "graphicFrame", "contentPart"}:
        return True
    return local == "sp" and element.find("p:spPr/a:custGeom", namespaces=NS) is not None


def choose_mc_branch(element: etree._Element) -> list[etree._Element]:
    """Use one AlternateContent branch to avoid duplicate Choice/Fallback objects."""

    choice = element.find(f"{{{MC_NS}}}Choice")
    fallback = element.find(f"{{{MC_NS}}}Fallback")
    branch = choice if choice is not None else fallback
    return list(branch) if branch is not None else []


def collect_shapes(
    shape_tree: etree._Element,
    *,
    include_primitives: bool,
) -> tuple[list[ShapeInfo], Counter[str], list[str]]:
    infos: list[ShapeInfo] = []
    counts: Counter[str] = Counter()
    id_values: list[str] = []

    def visit_container(
        container: etree._Element,
        *,
        depth: int,
        ancestor_maps: tuple[GroupMap | None, ...],
        path_segments: tuple[str, ...],
        path_ids: tuple[int | None, ...],
        top_id: int | None,
        top_path: str,
        position_prefix: tuple[int, ...],
    ) -> None:
        visual_index = 0
        for raw_index, child in enumerate(container):
            if child.tag == f"{{{MC_NS}}}AlternateContent":
                proxy = etree.Element("proxy")
                proxy.extend(choose_mc_branch(child))
                visit_container(
                    proxy,
                    depth=depth,
                    ancestor_maps=ancestor_maps,
                    path_segments=path_segments,
                    path_ids=path_ids,
                    top_id=top_id,
                    top_path=top_path,
                    position_prefix=position_prefix + (raw_index,),
                )
                continue
            if child.tag not in SHAPE_TAGS:
                continue
            local = local_name(child.tag)
            cnv = own_cnvpr(child)
            raw_id = cnv.get("id", "") if cnv is not None else ""
            shape_id = int(raw_id) if raw_id.isdigit() else None
            id_values.append(raw_id)
            segment_token = raw_id if raw_id else f"pos{raw_index}"
            segment = f"{local}#{segment_token}"
            current_path_segments = path_segments + (segment,)
            current_path_ids = path_ids + (shape_id,)
            current_top_id = shape_id if depth == 0 else top_id
            current_top_path = segment if depth == 0 else top_path
            local_box = local_bbox(child)
            slide_box = apply_group_maps(local_box, ancestor_maps)
            placeholder = placeholder_type(child)
            info = ShapeInfo(
                element=child,
                local=local,
                depth=depth,
                z_order=visual_index,
                tree_position=position_prefix + (raw_index,),
                shape_id=shape_id,
                shape_id_raw=raw_id,
                name=cnv.get("name", "") if cnv is not None else "",
                alt_text=(
                    (cnv.get("descr") or cnv.get("title") or "") if cnv is not None else ""
                ),
                path_segments=current_path_segments,
                path_ids=current_path_ids,
                parent_group_path=path_ids,
                top_level_shape_id=current_top_id,
                top_level_shape_path=current_top_path,
                local_bbox=local_box,
                slide_bbox=slide_box,
                text=paragraphs_text(child),
                placeholder_type=placeholder,
                max_font_pt=max_font_points(child),
                kind=classify_kind(child),
                geometry_type=geometry_type(child),
                graphic_data_uri=graphic_data_uri(child),
                selected=default_selected(child, depth, include_primitives),
            )
            infos.append(info)
            counts[info.kind] += 1
            counts[f"ooxml:{local}"] += 1
            if info.text:
                counts["text_bearing"] += 1
            visual_index += 1
            if local == "grpSp":
                visit_container(
                    child,
                    depth=depth + 1,
                    ancestor_maps=ancestor_maps + (group_map(child),),
                    path_segments=current_path_segments,
                    path_ids=current_path_ids,
                    top_id=current_top_id,
                    top_path=current_top_path,
                    position_prefix=position_prefix + (raw_index,),
                )

    visit_container(
        shape_tree,
        depth=0,
        ancestor_maps=(),
        path_segments=(),
        path_ids=(),
        top_id=None,
        top_path="",
        position_prefix=(),
    )
    return infos, counts, id_values


def occurrence_identity(
    deck_id: str, presentation_sld_id: str, slide_part: str, shape_path: str
) -> tuple[str, str, str]:
    slide_identity = presentation_sld_id if presentation_sld_id.isdigit() else slide_part
    quality = "stable" if presentation_sld_id.isdigit() else "fallback"
    key = "\0".join(("ppt-element-occurrence/v1", deck_id, slide_identity, shape_path))
    full_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return "el-" + full_hash[:32], full_hash, quality


def normalized_bbox(
    bbox: dict[str, Any] | None, slide_width: int, slide_height: int
) -> dict[str, float] | None:
    if bbox is None or not slide_width or not slide_height:
        return None
    return {
        "x": round(bbox["x"] / slide_width, 6),
        "y": round(bbox["y"] / slide_height, 6),
        "w": round(bbox["cx"] / slide_width, 6),
        "h": round(bbox["cy"] / slide_height, 6),
    }


def guess_slide_title(infos: Sequence[ShapeInfo], slide_height: int) -> str:
    candidates: list[tuple[float, int, str]] = []
    for order, info in enumerate(infos):
        if not info.text or info.kind not in {"shape", "table"}:
            continue
        value = text_sample(info.text.replace("\n", " "), 180)
        if not value:
            continue
        score = info.max_font_pt * 3.0
        if info.placeholder_type in {"title", "ctrTitle"}:
            score += 1000
        elif info.placeholder_type == "subTitle":
            score += 180
        if info.slide_bbox is not None and slide_height:
            score += max(0.0, 1.0 - info.slide_bbox["y"] / slide_height) * 100
        if len(value) <= 48:
            score += 45
        elif len(value) > 120:
            score -= min(100, len(value) - 120)
        candidates.append((score, -order, value))
    return max(candidates)[2] if candidates else ""


def _rect_metrics(a: dict[str, Any], b: dict[str, Any]) -> tuple[bool, bool, float]:
    ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["cx"], a["y"] + a["cy"]
    bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["cx"], b["y"] + b["cy"]
    dx = max(bx1 - ax2, ax1 - bx2, 0)
    dy = max(by1 - ay2, ay1 - by2, 0)
    intersects = dx == 0 and dy == 0
    acx, acy = (ax1 + ax2) / 2.0, (ay1 + ay2) / 2.0
    bcx, bcy = (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
    aligned = (
        abs(acy - bcy) <= max(a["cy"], b["cy"]) * 0.75
        or abs(acx - bcx) <= max(a["cx"], b["cx"]) * 0.75
    )
    return intersects, aligned, math.hypot(dx, dy)


def context_for(
    selected: ShapeInfo,
    infos: Sequence[ShapeInfo],
    slide_title: str,
    slide_width: int,
    slide_height: int,
) -> tuple[str, str, str, float]:
    if selected.text:
        own = text_sample(selected.text)
        return own, own, "对象自身含可见文字", 0.95
    candidates: list[tuple[tuple[Any, ...], ShapeInfo]] = []
    diagonal = max(1.0, math.hypot(slide_width, slide_height))
    for candidate in infos:
        if not candidate.text or candidate is selected or candidate.kind not in {"shape", "table"}:
            continue
        value = text_sample(candidate.text.replace("\n", " "), 140)
        if not value or len(value) < 2:
            continue
        same_parent = candidate.parent_group_path == selected.parent_group_path
        shared_depth = 0
        for left, right in zip(candidate.parent_group_path, selected.parent_group_path):
            if left != right:
                break
            shared_depth += 1
        if selected.slide_bbox is not None and candidate.slide_bbox is not None:
            intersects, aligned, distance = _rect_metrics(selected.slide_bbox, candidate.slide_bbox)
        else:
            intersects, aligned, distance = False, False, diagonal * 10
        rank = (
            0 if same_parent else 1 if shared_depth else 2,
            0 if intersects else 1 if aligned else 2,
            distance / diagonal,
            candidate.z_order,
        )
        candidates.append((rank, candidate))
    candidates.sort(key=lambda item: item[0])
    picked = [text_sample(item.text.replace("\n", " "), 120) for _, item in candidates[:3]]
    context_parts: list[str] = []
    if slide_title:
        context_parts.append(f"页标题：{slide_title}")
    if picked:
        context_parts.append("邻近文本：" + "｜".join(picked))
    context = text_sample("\n".join(context_parts), 360)
    if picked:
        semantic = picked[0]
        reason = "对象无文字；采用同组或空间最近的文字作为语义提示"
        confidence = 0.76 if candidates[0][0][0] == 0 else 0.62
    elif slide_title:
        semantic = slide_title
        reason = "对象无文字且没有可靠邻近文本；退回页标题"
        confidence = 0.42
    elif selected.alt_text:
        semantic = text_sample(selected.alt_text, 120)
        reason = "对象无文字；采用 OOXML alt text"
        confidence = 0.55
    elif selected.name and not GENERIC_SHAPE_NAMES.match(selected.name.strip()):
        semantic = text_sample(selected.name, 120)
        reason = "对象无文字；采用非通用形状名称"
        confidence = 0.3
    else:
        semantic = ""
        reason = "没有足够语义上下文"
        confidence = 0.0
    return context, semantic, reason, confidence


def direct_relationship_ids(element: etree._Element) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for node in element.iter():
        for attr_name, value in node.attrib.items():
            qname = etree.QName(attr_name)
            if qname.namespace == R_NS and qname.localname in {"id", "embed", "link"}:
                if value and value not in seen:
                    result.append(value)
                    seen.add(value)
    return result


def dependency_closure(
    archive: zipfile.ZipFile,
    source_part: str,
    element: etree._Element,
    defaults: dict[str, str],
    overrides: dict[str, str],
) -> dict[str, Any]:
    names = set(archive.namelist())
    rows: list[dict[str, Any]] = []
    closure_parts: dict[str, dict[str, Any]] = {}
    queue: deque[tuple[str, str, int, bool]] = deque(
        (source_part, rid, 0, True) for rid in direct_relationship_ids(element)
    )
    expanded_parts: set[str] = set()
    truncated = False
    while queue:
        from_part, rid, depth, direct = queue.popleft()
        if len(rows) >= MAX_DEPENDENCIES:
            truncated = True
            break
        rel = relationships(archive, from_part).get(rid)
        if rel is None:
            rows.append(
                {
                    "from_part": from_part,
                    "rid": rid,
                    "type": None,
                    "target": None,
                    "target_mode": None,
                    "external": None,
                    "resolved": False,
                    "resolved_part": None,
                    "content_type": None,
                    "bytes": None,
                    "part_sha256": None,
                    "direct": direct,
                    "depth": depth,
                    "supported_by_current_importer": False,
                }
            )
            continue
        resolved_part = None if rel.external else resolve_target(from_part, rel.target)
        exists = bool(resolved_part and resolved_part in names)
        payload = archive.read(resolved_part) if exists and resolved_part else None
        part_hash = sha256_bytes(payload) if payload is not None else None
        part_type = (
            content_type_for(resolved_part, defaults, overrides) if resolved_part else None
        )
        tail = rel.tail
        supported = (
            not rel.external
            and exists
            and tail in (SAFE_STATIC_REL_TAILS | SAFE_CHART_REL_TAILS)
        )
        rows.append(
            {
                "from_part": from_part,
                "rid": rid,
                "type": tail,
                "type_uri": rel.rel_type,
                "target": rel.target,
                "target_mode": rel.target_mode,
                "external": rel.external,
                "resolved": exists,
                "resolved_part": resolved_part,
                "content_type": part_type,
                "bytes": len(payload) if payload is not None else None,
                "part_sha256": part_hash,
                "direct": direct,
                "depth": depth,
                "supported_by_current_importer": supported,
            }
        )
        if payload is not None and resolved_part is not None:
            closure_parts[resolved_part] = {
                "part": resolved_part,
                "content_type": part_type,
                "bytes": len(payload),
                "sha256": part_hash,
            }
        if not exists or resolved_part is None or resolved_part in expanded_parts:
            continue
        expanded_parts.add(resolved_part)
        for child_rid in relationships(archive, resolved_part):
            queue.append((resolved_part, child_rid, depth + 1, False))

    manifest_lines = []
    for row in sorted(
        rows,
        key=lambda item: (
            str(item.get("from_part")),
            str(item.get("type")),
            str(item.get("resolved_part")),
            str(item.get("rid")),
        ),
    ):
        manifest_lines.append(
            "\0".join(
                str(row.get(key) or "")
                for key in ("from_part", "type", "resolved_part", "content_type", "part_sha256")
            )
        )
    closure_hash = sha256_bytes("\n".join(manifest_lines).encode("utf-8"))
    external_count = sum(row.get("external") is True for row in rows)
    unresolved_count = sum(row.get("resolved") is False for row in rows)
    unknown_count = sum(
        bool(row.get("type"))
        and row.get("type") not in (SAFE_STATIC_REL_TAILS | SAFE_CHART_REL_TAILS)
        for row in rows
    )
    return {
        "relationships": rows,
        "closure_parts": [closure_parts[key] for key in sorted(closure_parts)],
        "context_parts": [],
        "dependency_closure_sha256": closure_hash,
        "context_closure_sha256": None,
        "external_count": external_count,
        "unresolved_count": unresolved_count,
        "unknown_relationship_count": unknown_count,
        "truncated": truncated,
    }


def animation_targets(slide_root: etree._Element) -> tuple[dict[int, list[dict[str, Any]]], dict[str, Any]]:
    timing = slide_root.find("p:timing", namespaces=NS)
    if timing is None:
        return {}, {
            "present": False,
            "tag_counts": {},
            "target_ids": [],
            "target_reference_count": 0,
            "timing_c14n_sha256": None,
            "unsupported_reasons": [],
        }
    tag_counts = Counter(local_name(node.tag) for node in timing.iter())
    target_map: dict[int, list[dict[str, Any]]] = {}
    unsupported: set[str] = set()
    effect_tags = {
        "set",
        "anim",
        "animClr",
        "animEffect",
        "animMotion",
        "animRot",
        "animScale",
        "cmd",
        "audio",
        "video",
    }
    if tag_counts.get("audio") or tag_counts.get("video") or tag_counts.get("cmd"):
        unsupported.add("media_or_command_timing")
    for node in timing.xpath(".//*[@spid]"):
        raw = node.get("spid", "")
        if not raw.isdigit():
            unsupported.add(f"non_numeric_spid:{raw}")
            continue
        spid = int(raw)
        effect_node: etree._Element | None = None
        preset_node: etree._Element | None = None
        cursor: etree._Element | None = node
        while cursor is not None and cursor is not timing:
            local = local_name(cursor.tag)
            if effect_node is None and local in effect_tags:
                effect_node = cursor
            if local == "cTn" and any(
                cursor.get(key) is not None for key in ("presetID", "presetClass", "presetSubtype")
            ):
                preset_node = cursor
                break
            cursor = cursor.getparent()
        effect = {
            "target_kind": local_name(node.tag),
            "kind": local_name(effect_node.tag) if effect_node is not None else "build",
            "preset_class": preset_node.get("presetClass") if preset_node is not None else None,
            "preset_id": preset_node.get("presetID") if preset_node is not None else None,
            "preset_subtype": preset_node.get("presetSubtype") if preset_node is not None else None,
            "duration_raw": None,
            "filter": effect_node.get("filter") if effect_node is not None else None,
            "transition": effect_node.get("transition") if effect_node is not None else None,
        }
        duration_node = None
        if effect_node is not None:
            duration_node = effect_node.find(".//p:cTn", namespaces=NS)
        if duration_node is not None:
            effect["duration_raw"] = duration_node.get("dur")
        fingerprint = json.dumps(effect, sort_keys=True, ensure_ascii=False)
        current = target_map.setdefault(spid, [])
        if all(json.dumps(item, sort_keys=True, ensure_ascii=False) != fingerprint for item in current):
            current.append(effect)
    all_effects = sum(len(values) for values in target_map.values())
    return target_map, {
        "present": True,
        "tag_counts": dict(sorted(tag_counts.items())),
        "target_ids": sorted(target_map),
        "target_reference_count": all_effects,
        "timing_c14n_sha256": sha256_bytes(safe_c14n(timing)),
        "unsupported_reasons": sorted(unsupported),
    }


def animation_for_shape(
    info: ShapeInfo,
    target_map: dict[int, list[dict[str, Any]]],
    timing_asset_id: str | None,
) -> dict[str, Any]:
    subtree_ids = [
        int(value)
        for value in info.element.xpath(".//p:cNvPr/@id", namespaces=NS)
        if str(value).isdigit()
    ]
    targeted_ids = sorted(set(subtree_ids) & set(target_map))
    effects: list[dict[str, Any]] = []
    for shape_id in targeted_ids:
        for effect in target_map.get(shape_id, []):
            row = dict(effect)
            row["shape_id"] = shape_id
            effects.append(row)
    truncated = len(effects) > MAX_ANIMATION_EFFECTS
    effects = effects[:MAX_ANIMATION_EFFECTS]
    direct_count = len(target_map.get(info.shape_id, [])) if info.shape_id is not None else 0
    return {
        "present_on_slide": bool(target_map),
        "targeted": bool(targeted_ids),
        "is_target": bool(targeted_ids),
        "direct_target_count": direct_count,
        "target_count": sum(len(target_map.get(shape_id, [])) for shape_id in targeted_ids),
        "target_shape_ids": targeted_ids,
        "timing_asset_id": timing_asset_id,
        "effect_summaries": effects,
        "effects": effects,
        "effects_truncated": truncated,
        "retarget_status": "not_evaluated",
        "unsupported_reasons": (
            ["import-shape does not migrate slide timing"] if targeted_ids else []
        ),
    }


def type_details(info: ShapeInfo, dependencies: dict[str, Any]) -> dict[str, Any]:
    element = info.element
    if info.kind == "group":
        descendant_kinds = Counter(classify_kind(node) for node in element.iter() if node.tag in SHAPE_TAGS)
        descendant_kinds["group"] -= 1
        descendant_kinds += Counter()  # remove zero/negative entries
        mapping = group_map(element)
        group_transform = None
        if mapping is not None:
            group_transform = {
                "off": {"x": int(mapping.off_x), "y": int(mapping.off_y)},
                "ext": {"cx": int(mapping.ext_cx), "cy": int(mapping.ext_cy)},
                "chOff": {"x": int(mapping.ch_off_x), "y": int(mapping.ch_off_y)},
                "chExt": {"cx": int(mapping.ch_ext_cx), "cy": int(mapping.ch_ext_cy)},
            }
        return {
            "group_transform": group_transform,
            "direct_child_count": sum(child.tag in SHAPE_TAGS for child in element),
            "descendant_count": sum(descendant_kinds.values()),
            "descendant_kind_counts": dict(sorted(descendant_kinds.items())),
            "contains_unsupported_descendant": bool(
                element.xpath(".//p:graphicFrame | .//p:contentPart", namespaces=NS)
            ),
            "contains_external_relationship": bool(dependencies["external_count"]),
        }
    if info.kind == "picture":
        blip = element.find("p:blipFill/a:blip", namespaces=NS)
        src = element.find("p:blipFill/a:srcRect", namespaces=NS)
        return {
            "embed_rid": blip.get(R_EMBED) if blip is not None else None,
            "link_rid": blip.get(R_LINK) if blip is not None else None,
            "src_rect": dict(src.attrib) if src is not None else {},
        }
    if info.kind == "chart":
        chart = element.find(".//c:chart", namespaces=NS)
        return {
            "chart_rid": chart.get(R_ID) if chart is not None else None,
            "graphic_data_uri": info.graphic_data_uri,
        }
    if info.kind == "table":
        table = element.find(".//a:tbl", namespaces=NS)
        rows = table.findall("a:tr", namespaces=NS) if table is not None else []
        columns = max((len(row.findall("a:tc", namespaces=NS)) for row in rows), default=0)
        style = table.find("a:tblPr/a:tableStyleId", namespaces=NS) if table is not None else None
        return {
            "rows": len(rows),
            "columns": columns,
            "cell_count": sum(len(row.findall("a:tc", namespaces=NS)) for row in rows),
            "table_style_id": style.text if style is not None else None,
        }
    if info.kind == "connector":
        start = element.find("p:nvCxnSpPr/p:cNvCxnSpPr/a:stCxn", namespaces=NS)
        end = element.find("p:nvCxnSpPr/p:cNvCxnSpPr/a:endCxn", namespaces=NS)
        return {
            "geometry": info.geometry_type,
            "start": dict(start.attrib) if start is not None else None,
            "end": dict(end.attrib) if end is not None else None,
        }
    if info.kind == "shape":
        custom = element.find("p:spPr/a:custGeom", namespaces=NS)
        return {
            "geometry_kind": "custGeom" if custom is not None else "prstGeom",
            "preset_geometry": (
                element.find("p:spPr/a:prstGeom", namespaces=NS).get("prst")
                if element.find("p:spPr/a:prstGeom", namespaces=NS) is not None
                else None
            ),
            "custom_path_count": len(custom.findall("a:pathLst/a:path", namespaces=NS)) if custom is not None else 0,
            "placeholder_type": info.placeholder_type or None,
        }
    return {"graphic_data_uri": info.graphic_data_uri, "ooxml_local_name": info.local}


def editability_for(info: ShapeInfo) -> tuple[str, float, list[str]]:
    if info.kind == "picture":
        return "raster_image", 0.25, ["placement/crop is editable; pixels are not native shapes"]
    if info.kind in {"shape", "connector", "table"}:
        return "native_editable", 0.95, []
    if info.kind == "chart":
        return "native_editable", 0.9, ["chart data/style dependencies must remain intact"]
    if info.kind == "group":
        return "editable_container", 0.9, ["descendants remain editable when the group imports safely"]
    if info.kind == "diagram":
        return "complex_native", 0.7, ["SmartArt is native but unsupported by the current importer"]
    return "unknown", 0.1, ["object type is not fully modeled"]


def importability_for(
    info: ShapeInfo,
    dependencies: dict[str, Any],
    animation: dict[str, Any],
    source_suffix: str,
) -> dict[str, Any]:
    reasons: list[str] = []
    fallbacks: list[dict[str, Any]] = []
    if source_suffix.casefold() != ".pptx":
        reasons.append("current importer accepts .pptx only")
    if info.shape_id is None or info.top_level_shape_id is None:
        reasons.append("shape id is missing or non-numeric")
    if dependencies["external_count"]:
        reasons.append("element has external relationships")
    if dependencies["unresolved_count"]:
        reasons.append("element has unresolved relationship dependencies")
    if dependencies.get("truncated"):
        reasons.append("dependency closure exceeded safety limit")
    if info.depth > 0:
        reasons.append("nested object cannot be imported independently")
        fallbacks.append(
            {
                "mode": "import-top-level-owner",
                "top_level_shape_id": info.top_level_shape_id,
                "warning": "copies the whole top-level group, not this nested hit alone",
            }
        )
    if info.kind in {"table", "diagram", "unknown"}:
        reasons.append(f"current importer does not support standalone {info.kind}")

    direct_types = {
        row.get("type")
        for row in dependencies["relationships"]
        if row.get("direct") and row.get("type")
    }
    all_types = {row.get("type") for row in dependencies["relationships"] if row.get("type")}
    if info.kind == "chart":
        if direct_types != {"chart"}:
            reasons.append("native chart must contain exactly one direct chart relationship")
        transitive_types = all_types - {"chart"}
        unsupported = transitive_types - SAFE_CHART_REL_TAILS
        if unsupported:
            reasons.append("unsupported chart closure: " + ", ".join(sorted(unsupported)))
    elif info.kind not in {"table", "diagram", "unknown"}:
        unsupported = direct_types - SAFE_STATIC_REL_TAILS
        if unsupported:
            reasons.append("unsupported direct relationships: " + ", ".join(sorted(unsupported)))

    if info.kind == "group" and info.element.xpath(
        ".//p:graphicFrame | .//p:contentPart", namespaces=NS
    ):
        reasons.append("group contains graphicFrame/contentPart unsupported by import-shape")

    subtree_ids = {
        int(value)
        for value in info.element.xpath(".//p:cNvPr/@id", namespaces=NS)
        if str(value).isdigit()
    }
    for connector in info.element.xpath(".//a:stCxn | .//a:endCxn", namespaces=NS):
        raw = connector.get("id", "")
        if raw.isdigit() and int(raw) not in subtree_ids:
            reasons.append(f"connector references shape {raw} outside selected subtree")
            break

    hard_reasons = list(reasons)
    if animation["targeted"]:
        reasons.append("import-shape does not preserve p:timing for this animated target")
        fallbacks.append({"mode": "import-slide", "preserves_source_timing": True})

    if hard_reasons:
        status = "unsupported"
        mode = "none" if info.depth == 0 else "import-top-level-owner"
        risk = "blocked"
        static_gate = False
    elif animation["targeted"]:
        status = "unsupported"
        mode = "import-slide"
        risk = "blocked"
        static_gate = False
    else:
        status = "supported"
        mode = "import-shape"
        risk = "medium"  # static-only candidates cannot be labelled low
        static_gate = True
    return {
        "status": status,
        "importability": status,
        "mode": mode,
        "scope": "self" if info.depth == 0 else "top-level-owner",
        "risk": risk,
        "level": risk,
        "reasons": reasons,
        "fallbacks": fallbacks,
        "current_importer": "ppt-ooxml-importer/0.2.0-poc",
        "static_gate_passed": static_gate,
        "native_verified": False,
    }


def build_copy_fields(
    source_path: Path,
    page: int,
    info: ShapeInfo,
    importability: dict[str, Any],
    source_sha256: str,
) -> tuple[dict[str, Any], str]:
    inspect_id = info.top_level_shape_id
    inspect_argv = (
        [
            "python3",
            str(IMPORTER_PATH),
            "inspect",
            str(source_path),
            "--slide",
            str(page),
            "--shape-id",
            str(inspect_id),
        ]
        if inspect_id is not None
        else None
    )
    import_argv = None
    if importability["status"] == "supported" and info.depth == 0 and info.shape_id is not None:
        import_argv = [
            "python3",
            str(IMPORTER_PATH),
            "import-shape",
            "--source",
            str(source_path),
            "--slide",
            str(page),
            "--shape-id",
            str(info.shape_id),
            "--target",
            "{target_pptx}",
            "--target-slide",
            "{target_slide}",
            "--output",
            "{output_pptx}",
        ]
    copy_fields = {
        "ready": import_argv is not None,
        "locator": {
            "source": str(source_path),
            "page": page,
            "shape_id": info.shape_id,
            "top_level_shape_id": info.top_level_shape_id,
            "nested_path": list(info.path_ids),
            "shape_path": "/".join(info.path_segments),
        },
        "inspect_command_argv": inspect_argv,
        "inspect_command_display": shlex.join(inspect_argv) if inspect_argv else None,
        "import_command_argv": import_argv,
        "import_command_display": shlex.join(import_argv) if import_argv else None,
        # Canonical aliases expected by the browser/schema.
        "command_argv": import_argv,
        "command_display": shlex.join(import_argv) if import_argv else None,
        "source_sha256_expected": source_sha256,
    }
    display = copy_fields["command_display"] or copy_fields["inspect_command_display"] or ""
    return copy_fields, display


def preview_for(
    catalog_dir: Path,
    deck: dict[str, Any],
    slide_id: str,
) -> tuple[str, str]:
    exact_relative = f"previews/slides/{slide_id}.png"
    exact = catalog_dir / exact_relative
    if exact.is_file():
        return exact_relative, "exact_slide"
    deck_preview = deck.get("deck_preview") or ""
    if deck_preview:
        candidate = (catalog_dir / deck_preview).resolve()
        if candidate.is_file():
            return str(deck_preview), "deck_thumbnail"
    return "", "none"


def visual_record(
    *,
    deck: dict[str, Any],
    source_path: Path,
    source_sha256: str,
    catalog_path: Path,
    catalog_dir: Path,
    slide_row: dict[str, Any],
    slide_root: etree._Element,
    slide_width: int,
    slide_height: int,
    slide_id: str,
    slide_title: str,
    info: ShapeInfo,
    infos: Sequence[ShapeInfo],
    dependencies: dict[str, Any],
    animation: dict[str, Any],
    indexed_at: str,
) -> dict[str, Any]:
    shape_path = "/".join(info.path_segments)
    element_id, occurrence_hash, id_quality = occurrence_identity(
        deck["deck_id"],
        str(slide_row["presentation_sld_id"]),
        slide_row["slide_part"],
        shape_path,
    )
    context, semantic, semantic_reason, semantic_confidence = context_for(
        info, infos, slide_title, slide_width, slide_height
    )
    preview_path, preview_kind = preview_for(catalog_dir, deck, slide_id)
    editability, editable_score, editability_reasons = editability_for(info)
    importability = importability_for(info, dependencies, animation, source_path.suffix)
    copy_fields, copy_command = build_copy_fields(
        source_path, slide_row["page"], info, importability, source_sha256
    )
    exact_hash = sha256_bytes(safe_c14n(info.element))
    flags = {
        "picture": info.kind == "picture",
        "chart": info.kind == "chart",
        "table": info.kind == "table",
        "group": info.kind == "group",
        "connector": info.kind == "connector",
        "custom_geometry": info.geometry_type == "custom",
    }
    auto_tags = [
        info.kind,
        info.geometry_type or "",
        "可编辑" if editability in {"native_editable", "editable_container"} else editability,
        "动画" if animation["targeted"] else "",
        deck.get("collection", ""),
        slide_title,
        info.name,
        context,
    ]
    tags: list[str] = []
    for tag in auto_tags:
        value = text_sample(str(tag).replace("\n", " "), 120)
        if value and value not in tags:
            tags.append(value)
    search_text = text_sample(
        "\n".join(
            value
            for value in (
                deck["relative_path"],
                deck["deck_name"],
                slide_title,
                info.name,
                info.alt_text,
                text_sample(info.text),
                context,
                semantic,
                " ".join(tags),
            )
            if value
        ),
        1600,
    )
    local_box = None
    if info.local_bbox is not None:
        local_box = {
            key: int(round(info.local_bbox[key])) for key in ("x", "y", "cx", "cy")
        }
    bbox = info.slide_bbox
    geometry = {
        "local_bbox_emu": local_box,
        "slide_bbox_emu": (
            {key: bbox[key] for key in ("x", "y", "cx", "cy")} if bbox else None
        ),
        "normalized_bbox": normalized_bbox(bbox, slide_width, slide_height),
        "transform_to_slide": None,
        "rotation_deg": (
            float(info.local_bbox.get("rotation_deg", 0.0)) if info.local_bbox else 0.0
        ),
        "flip_h": bool(info.local_bbox.get("flip_h")) if info.local_bbox else False,
        "flip_v": bool(info.local_bbox.get("flip_v")) if info.local_bbox else False,
        "geometry_status": bbox.get("geometry_status", "unknown") if bbox else "unknown",
    }
    source = {
        "catalog_path": str(catalog_path),
        "catalog_schema": "ppt-template-catalog/v0.3",
        "deck_id": deck["deck_id"],
        "deck_sha256": source_sha256,
        "relative_path": deck["relative_path"],
        "absolute_path": str(source_path),
        "slide_id": slide_id,
        "slide_number": slide_row["page"],
        "template_page": slide_row["page"],
        "presentation_sld_id": str(slide_row["presentation_sld_id"]),
        "presentation_rid": slide_row["presentation_rid"],
        "slide_part": slide_row["slide_part"],
        "slide_part_sha256": sha256_bytes(etree.tostring(slide_root)),
        "shape_id": info.shape_id,
        "shape_name": info.name,
        "shape_path": shape_path,
        "xpath": None,
        "top_level_shape_id": info.top_level_shape_id,
        "top_level_shape_path": info.top_level_shape_path,
        "is_top_level": info.depth == 0,
        "depth": info.depth,
        "z_order_zero_based": info.z_order,
    }
    record = {
        "schema": SCHEMA,
        "record_type": "visual_element",
        "element_id": element_id,
        "occurrence_id": element_id,
        "content_id": None,
        "visual_content_id": None,
        "id_quality": id_quality,
        "aliases": {"previous_element_ids": []},
        "source": source,
        "kind": info.kind,
        "subtype": {
            "ooxml_tag": f"p:{info.local}",
            "geometry": info.geometry_type,
            "graphic_data_uri": info.graphic_data_uri,
            "placeholder_type": info.placeholder_type or None,
        },
        "hierarchy": {
            "parent_element_id": None,
            "ancestor_element_ids": [],
            "child_element_ids": [],
            "direct_child_count": (
                sum(child.tag in SHAPE_TAGS for child in info.element)
                if info.kind == "group"
                else 0
            ),
            "descendant_count": len(info.element.xpath(".//p:cNvPr", namespaces=NS)) - 1,
        },
        "geometry": geometry,
        "content": {
            "name": info.name,
            "alt_text": info.alt_text,
            "decorative": False,
            "plain_text": info.text,
            "text_sample": text_sample(info.text),
            "character_count": len(compact_text(info.text)),
            "has_text": bool(info.text),
            "language_hints": [],
        },
        "style": None,
        "dependencies": dependencies,
        "type_details": type_details(info, dependencies),
        "animation": animation,
        "hashes": {
            "occurrence_key_sha256": occurrence_hash,
            "xml_exact_c14n_sha256": exact_hash,
            "xml_normalized_c14n_sha256": None,
            "dependency_closure_sha256": dependencies["dependency_closure_sha256"],
            "context_closure_sha256": None,
            "component_sha256": None,
            "visual_sha256": None,
            "normalization_profile": NORMALIZATION_PROFILE,
            "hash_status": "partial",
            "blocked_reasons": ["visual context and conservative OOXML normalization deferred in V1"],
        },
        "importability": importability,
        "retrieval": {
            "search_text": search_text,
            "context_text": context,
            "auto_tags": tags,
            "manual_tags": [],
            "semantic_hint": semantic,
            "selection_reason": semantic_reason,
            "candidate_score": semantic_confidence,
            "semantic_label": "",
            "semantic_confidence": semantic_confidence,
            "semantic_method": "context-heuristic-v1",
            "human_confirmed": False,
        },
        "preview": {
            "status": preview_kind,
            "path": preview_path or None,
            "preview_status": preview_kind,
            "slide_preview": preview_path or None,
            "slide_preview_kind": preview_kind,
            "crop_preview": None,
            "crop_status": "not_generated",
        },
        "copy": copy_fields,
        "verification": {
            "structural": "pass",
            "powerpoint": "not_run",
            "wps": "not_run",
            "verified_at": None,
            "evidence": [],
        },
        "provenance": {
            "indexed_at": indexed_at,
            "parser": "ppt-element-catalog",
            "parser_version": PARSER_VERSION,
            "source_policy": "read_only",
        },
        # Flat aliases consumed by the first offline browser and shell tools.
        "deck_id": deck["deck_id"],
        "slide_id": slide_id,
        "source_relative_path": deck["relative_path"],
        "source_path": str(source_path),
        "source_deck": deck["deck_name"],
        "source_page": slide_row["page"],
        "page": slide_row["page"],
        "slide_part": slide_row["slide_part"],
        "shape_id": info.shape_id,
        "name": info.name,
        "top_level": info.depth == 0,
        "is_top_level": info.depth == 0,
        "top_level_shape_id": info.top_level_shape_id,
        "nested_path": list(info.path_ids),
        "nested_path_string": "/".join(
            str(value) if value is not None else "?" for value in info.path_ids
        ),
        "shape_path": shape_path,
        "bbox": geometry["slide_bbox_emu"],
        "text_summary": text_sample(info.text),
        "context_text": context,
        "semantic_hint": semantic,
        "slide_title": slide_title,
        "geometry_type": info.geometry_type,
        "picture": flags["picture"],
        "chart": flags["chart"],
        "table": flags["table"],
        "group": flags["group"],
        "connector": flags["connector"],
        "custom_geometry": flags["custom_geometry"],
        "flags": flags,
        "editability": editability,
        "editability_score": editable_score,
        "editability_reasons": editability_reasons,
        "import_risk": importability,
        "animated": animation["targeted"],
        "preview_path": preview_path,
        "preview_kind": preview_kind,
        "tags": tags,
        "search_text": search_text,
        "copy_command": copy_command,
    }
    return record


def timing_record(
    *,
    deck: dict[str, Any],
    source_path: Path,
    source_sha256: str,
    catalog_path: Path,
    catalog_dir: Path,
    slide_row: dict[str, Any],
    slide_id: str,
    slide_title: str,
    timing_summary: dict[str, Any],
    target_element_ids: list[str],
    indexed_at: str,
) -> dict[str, Any]:
    element_id, occurrence_hash, id_quality = occurrence_identity(
        deck["deck_id"],
        str(slide_row["presentation_sld_id"]),
        slide_row["slide_part"],
        "timing",
    )
    preview_path, preview_kind = preview_for(catalog_dir, deck, slide_id)
    context = text_sample(f"页标题：{slide_title}" if slide_title else deck["deck_name"], 360)
    search_text = text_sample(
        "\n".join(
            value
            for value in (
                deck["relative_path"],
                deck["deck_name"],
                slide_title,
                "动画 timing",
                " ".join(timing_summary["tag_counts"].keys()),
            )
            if value
        ),
        1200,
    )
    source = {
        "catalog_path": str(catalog_path),
        "catalog_schema": "ppt-template-catalog/v0.3",
        "deck_id": deck["deck_id"],
        "deck_sha256": source_sha256,
        "relative_path": deck["relative_path"],
        "absolute_path": str(source_path),
        "slide_id": slide_id,
        "slide_number": slide_row["page"],
        "template_page": slide_row["page"],
        "presentation_sld_id": str(slide_row["presentation_sld_id"]),
        "presentation_rid": slide_row["presentation_rid"],
        "slide_part": slide_row["slide_part"],
        "shape_id": None,
        "shape_name": "timing",
        "shape_path": "timing",
        "top_level_shape_id": None,
        "top_level_shape_path": None,
        "is_top_level": None,
        "depth": None,
        "z_order_zero_based": None,
    }
    return {
        "schema": SCHEMA,
        "record_type": "timing_asset",
        "element_id": element_id,
        "occurrence_id": element_id,
        "content_id": "asset-" + timing_summary["timing_c14n_sha256"][:32],
        "visual_content_id": None,
        "id_quality": id_quality,
        "aliases": {"previous_element_ids": []},
        "source": source,
        "kind": "timing",
        "subtype": {"verified_subset": "not_evaluated"},
        "hierarchy": None,
        "geometry": None,
        "content": {
            "plain_text": "",
            "text_sample": "",
            "character_count": 0,
            "has_text": False,
        },
        "style": None,
        "dependencies": {
            "relationships": [],
            "closure_parts": [],
            "context_parts": [],
            "dependency_closure_sha256": sha256_bytes(b""),
            "context_closure_sha256": None,
            "external_count": 0,
            "unresolved_count": 0,
            "unknown_relationship_count": 0,
        },
        "type_details": {
            "timing_c14n_sha256": timing_summary["timing_c14n_sha256"],
            "timing_normalized_c14n_sha256": None,
            "tag_counts": timing_summary["tag_counts"],
            "cTn_count": timing_summary["tag_counts"].get("cTn", 0),
            "spTgt_count": timing_summary["tag_counts"].get("spTgt", 0),
            "spTgt_unique_ids": timing_summary["target_ids"],
            "target_element_ids": target_element_ids,
            "effect_summaries": [],
        },
        "animation": {
            "present_on_slide": True,
            "targeted": False,
            "direct_target_count": timing_summary["target_reference_count"],
            "timing_asset_id": None,
            "effect_summaries": [],
            "retarget_status": "not_evaluated",
            "unsupported_reasons": timing_summary["unsupported_reasons"],
        },
        "hashes": {
            "occurrence_key_sha256": occurrence_hash,
            "xml_exact_c14n_sha256": timing_summary["timing_c14n_sha256"],
            "xml_normalized_c14n_sha256": None,
            "dependency_closure_sha256": sha256_bytes(b""),
            "context_closure_sha256": None,
            "component_sha256": timing_summary["timing_c14n_sha256"],
            "visual_sha256": None,
            "normalization_profile": "ppt-timing-normalization/v1-lite",
            "hash_status": "partial",
        },
        "importability": {
            "status": "unsupported",
            "mode": "none",
            "scope": "slide-timing",
            "risk": "blocked",
            "reasons": ["explicit shape mapping and timing subset validation are required"],
            "fallbacks": [{"mode": "import-slide", "requires_safe_slide_closure": True}],
            "current_importer": "animation_retarget.py",
            "static_gate_passed": False,
            "native_verified": False,
        },
        "retrieval": {
            "search_text": search_text,
            "context_text": context,
            "auto_tags": ["动画", "timing", slide_title] if slide_title else ["动画", "timing"],
            "manual_tags": [],
            "semantic_hint": slide_title or "动画页",
            "selection_reason": "该页包含 p:timing；按页级动画资产索引",
            "candidate_score": 0.5,
            "semantic_label": "",
            "semantic_confidence": 0.5,
            "semantic_method": "timing-structure-v1",
            "human_confirmed": False,
        },
        "preview": {
            "status": preview_kind,
            "path": preview_path or None,
            "preview_status": preview_kind,
            "slide_preview": preview_path or None,
            "slide_preview_kind": preview_kind,
            "crop_preview": None,
            "crop_status": "not_applicable",
        },
        "copy": {
            "ready": False,
            "command_argv": None,
            "command_display": None,
            "source_sha256_expected": source_sha256,
        },
        "verification": {
            "structural": "pass",
            "powerpoint": "not_run",
            "wps": "not_run",
            "verified_at": None,
            "evidence": [],
        },
        "provenance": {
            "indexed_at": indexed_at,
            "parser": "ppt-element-catalog",
            "parser_version": PARSER_VERSION,
            "source_policy": "read_only",
        },
        # Flat browser aliases.
        "deck_id": deck["deck_id"],
        "slide_id": slide_id,
        "source_relative_path": deck["relative_path"],
        "source_path": str(source_path),
        "source_deck": deck["deck_name"],
        "source_page": slide_row["page"],
        "page": slide_row["page"],
        "slide_part": slide_row["slide_part"],
        "shape_id": None,
        "name": "timing",
        "top_level": None,
        "nested_path": [],
        "bbox": None,
        "text_summary": "",
        "context_text": context,
        "semantic_hint": slide_title or "动画页",
        "slide_title": slide_title,
        "geometry_type": None,
        "picture": False,
        "chart": False,
        "table": False,
        "group": False,
        "connector": False,
        "custom_geometry": False,
        "editability": "timing_asset",
        "import_risk": {"level": "blocked", "status": "unsupported"},
        "animated": True,
        "preview_path": preview_path,
        "preview_kind": preview_kind,
        "tags": ["动画", "timing", slide_title] if slide_title else ["动画", "timing"],
        "search_text": search_text,
        "copy_command": "",
    }


def cache_filename(cache_dir: Path, deck_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", deck_id)
    return cache_dir / f"{safe}.json"


def source_stat_fingerprint(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_size}:{stat.st_mtime_ns}"


def load_cached_result(
    cache_path: Path,
    *,
    fingerprint: str,
    filter_policy: str,
) -> dict[str, Any] | None:
    if not cache_path.is_file():
        return None
    try:
        with cache_path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except (OSError, json.JSONDecodeError):
        return None
    if (
        payload.get("schema") != CACHE_SCHEMA
        or payload.get("parser_version") != PARSER_VERSION
        or payload.get("source_stat_fingerprint") != fingerprint
        or payload.get("filter_policy") != filter_policy
        or not isinstance(payload.get("result"), dict)
    ):
        return None
    result = payload["result"]
    result["cache_status"] = "reused"
    return result


def make_error(
    deck: dict[str, Any], stage: str, exc: BaseException, **extra: Any
) -> dict[str, Any]:
    row = {
        "deck_id": deck.get("deck_id"),
        "source_relative_path": deck.get("relative_path"),
        "source_path": deck.get("absolute_path"),
        "stage": stage,
        "error_type": type(exc).__name__,
        "message": str(exc),
    }
    row.update(extra)
    return row


def index_one_deck(
    deck: dict[str, Any],
    *,
    catalog_path: Path,
    catalog_dir: Path,
    cache_dir: Path,
    incremental: bool,
    include_primitives: bool,
) -> dict[str, Any]:
    source_path = Path(deck["absolute_path"]).expanduser().resolve()
    filter_policy = FILTER_POLICY_ALL if include_primitives else FILTER_POLICY_REUSABLE
    if not source_path.is_file():
        return {
            "deck": {
                **deck,
                "index_status": "error",
                "element_count": 0,
                "slide_count_indexed": 0,
            },
            "elements": [],
            "errors": [make_error(deck, "open", FileNotFoundError(str(source_path)))],
            "cache_status": "miss",
        }
    if source_path.suffix.casefold() not in SUPPORTED_EXTENSIONS:
        return {
            "deck": {
                **deck,
                "index_status": "skipped_unsupported_format",
                "element_count": 0,
                "slide_count_indexed": 0,
            },
            "elements": [],
            "errors": [],
            "cache_status": "not_applicable",
        }
    fingerprint = source_stat_fingerprint(source_path)
    shard = cache_filename(cache_dir, deck["deck_id"])
    if incremental:
        cached = load_cached_result(
            shard, fingerprint=fingerprint, filter_policy=filter_policy
        )
        if cached is not None:
            return cached

    indexed_at = utc_now()
    errors: list[dict[str, Any]] = []
    elements: list[dict[str, Any]] = []
    slide_summaries: list[dict[str, Any]] = []
    all_counts: Counter[str] = Counter()
    selected_counts: Counter[str] = Counter()
    stat_before = source_path.stat()
    try:
        # A verified source hash pins copy commands and detects stale catalog rows.
        source_sha = sha256_file(source_path)
        expected_sha = deck.get("sha256") or ""
        if re.fullmatch(r"[0-9a-f]{64}", expected_sha) and source_sha != expected_sha:
            raise CatalogError(
                f"source SHA-256 differs from page catalog: expected {expected_sha}, got {source_sha}"
            )
        with zipfile.ZipFile(source_path, mode="r") as archive:
            names = [info.filename for info in archive.infolist()]
            duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
            if duplicates:
                raise CatalogError("duplicate ZIP entries: " + ", ".join(duplicates[:10]))
            required = {
                "[Content_Types].xml",
                "ppt/presentation.xml",
                "ppt/_rels/presentation.xml.rels",
            }
            missing = sorted(required - set(names))
            if missing:
                raise CatalogError("missing required OOXML parts: " + ", ".join(missing))
            defaults, overrides = content_types(archive)
            slides, slide_width, slide_height = presentation_slides(archive)
            for slide_row in slides:
                page = slide_row["page"]
                slide_part = slide_row["slide_part"]
                slide_id = f"{deck['deck_id']}-s{page:04d}"
                try:
                    slide_root = read_xml(archive, slide_part)
                    shape_tree = slide_root.find("p:cSld/p:spTree", namespaces=NS)
                    if shape_tree is None:
                        raise CatalogError(f"slide has no p:spTree: {slide_part}")
                    infos, counts, id_values = collect_shapes(
                        shape_tree, include_primitives=include_primitives
                    )
                    numeric_ids = [value for value in id_values if value.isdigit()]
                    invalid_ids = [value for value in id_values if not value.isdigit()]
                    duplicate_ids = [
                        value for value, count in Counter(numeric_ids).items() if count > 1
                    ]
                    if invalid_ids or duplicate_ids:
                        raise CatalogError(
                            "shape ids are not a unique numeric page key; "
                            f"invalid={invalid_ids[:5]} duplicate={duplicate_ids[:5]}"
                        )
                    slide_title = guess_slide_title(infos, slide_height)
                    target_map, timing_summary = animation_targets(slide_root)
                    # Animation targets are reusable assets even when they are
                    # otherwise low-level preset shapes/text.  Promote the
                    # exact target records so timing never points only to an
                    # opaque numeric spid while the default primitive filter is
                    # active.
                    if target_map:
                        for info in infos:
                            if info.shape_id in target_map:
                                info.selected = True
                    timing_asset_id = None
                    if timing_summary["present"]:
                        timing_asset_id, _hash, _quality = occurrence_identity(
                            deck["deck_id"],
                            str(slide_row["presentation_sld_id"]),
                            slide_part,
                            "timing",
                        )
                    page_records: list[dict[str, Any]] = []
                    shape_id_to_element_id: dict[int, str] = {}
                    for info in infos:
                        if not info.selected:
                            continue
                        deps = dependency_closure(
                            archive, slide_part, info.element, defaults, overrides
                        )
                        anim = animation_for_shape(info, target_map, timing_asset_id)
                        record = visual_record(
                            deck=deck,
                            source_path=source_path,
                            source_sha256=source_sha,
                            catalog_path=catalog_path,
                            catalog_dir=catalog_dir,
                            slide_row=slide_row,
                            slide_root=slide_root,
                            slide_width=slide_width,
                            slide_height=slide_height,
                            slide_id=slide_id,
                            slide_title=slide_title,
                            info=info,
                            infos=infos,
                            dependencies=deps,
                            animation=anim,
                            indexed_at=indexed_at,
                        )
                        page_records.append(record)
                        if info.shape_id is not None:
                            shape_id_to_element_id[info.shape_id] = record["element_id"]
                        selected_counts[record["kind"]] += 1
                    if timing_summary["present"]:
                        timing_targets = [
                            shape_id_to_element_id[shape_id]
                            for shape_id in timing_summary["target_ids"]
                            if shape_id in shape_id_to_element_id
                        ]
                        page_records.append(
                            timing_record(
                                deck=deck,
                                source_path=source_path,
                                source_sha256=source_sha,
                                catalog_path=catalog_path,
                                catalog_dir=catalog_dir,
                                slide_row=slide_row,
                                slide_id=slide_id,
                                slide_title=slide_title,
                                timing_summary=timing_summary,
                                target_element_ids=timing_targets,
                                indexed_at=indexed_at,
                            )
                        )
                        selected_counts["timing"] += 1
                    elements.extend(page_records)
                    all_counts.update(counts)
                    slide_summaries.append(
                        {
                            "page": page,
                            "slide_id": slide_id,
                            "slide_part": slide_part,
                            "slide_title": slide_title,
                            "all_object_counts": dict(sorted(counts.items())),
                            "indexed_element_count": len(page_records),
                            "timing_present": timing_summary["present"],
                            "animation_target_ids": timing_summary["target_ids"],
                            "index_status": "indexed",
                        }
                    )
                except (CatalogError, etree.XMLSyntaxError, KeyError, ValueError, OSError) as exc:
                    errors.append(
                        make_error(
                            deck,
                            "slide",
                            exc,
                            page=page,
                            slide_part=slide_part,
                        )
                    )
                    slide_summaries.append(
                        {
                            "page": page,
                            "slide_id": slide_id,
                            "slide_part": slide_part,
                            "index_status": "error",
                        }
                    )
        stat_after = source_path.stat()
        if (stat_before.st_size, stat_before.st_mtime_ns) != (
            stat_after.st_size,
            stat_after.st_mtime_ns,
        ):
            raise CatalogError("source deck changed during indexing")
        deck_summary = {
            **deck,
            "absolute_path": str(source_path),
            "sha256_verified": source_sha,
            "source_stat_fingerprint": fingerprint,
            "index_status": "partial_error" if errors else "indexed",
            "slide_count_indexed": sum(
                row.get("index_status") == "indexed" for row in slide_summaries
            ),
            "slide_count_error": sum(row.get("index_status") == "error" for row in slide_summaries),
            "element_count": len(elements),
            "all_object_counts": dict(sorted(all_counts.items())),
            "selected_kind_counts": dict(sorted(selected_counts.items())),
            "filter_policy": filter_policy,
            "slide_summaries": slide_summaries,
        }
        result = {
            "deck": deck_summary,
            "elements": elements,
            "errors": errors,
            "cache_status": "parsed",
        }
    except (CatalogError, zipfile.BadZipFile, zipfile.LargeZipFile, OSError, EOFError) as exc:
        result = {
            "deck": {
                **deck,
                "absolute_path": str(source_path),
                "source_stat_fingerprint": fingerprint,
                "index_status": "error",
                "slide_count_indexed": 0,
                "slide_count_error": 0,
                "element_count": 0,
                "all_object_counts": {},
                "selected_kind_counts": {},
                "filter_policy": filter_policy,
                "slide_summaries": [],
            },
            "elements": [],
            "errors": [make_error(deck, "deck", exc)],
            "cache_status": "parsed_error",
        }
    result["_cache_meta"] = {
        "path": str(shard),
        "fingerprint": fingerprint,
        "filter_policy": filter_policy,
    }
    return result


def ordered_parallel_results(
    decks: Sequence[dict[str, Any]],
    *,
    workers: int,
    worker_kwargs: dict[str, Any],
) -> Iterator[dict[str, Any]]:
    if workers == 1:
        for deck in decks:
            yield index_one_deck(deck, **worker_kwargs)
        return
    # Bounded submission keeps memory predictable even when one 500-slide deck
    # precedes many tiny icon decks.  Results are still emitted in catalog order.
    iterator = iter(decks)
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ppt-element") as pool:
        pending: deque[Future[dict[str, Any]]] = deque()
        for _ in range(min(len(decks), workers * 2)):
            try:
                pending.append(pool.submit(index_one_deck, next(iterator), **worker_kwargs))
            except StopIteration:
                break
        while pending:
            future = pending.popleft()
            yield future.result()
            try:
                pending.append(pool.submit(index_one_deck, next(iterator), **worker_kwargs))
            except StopIteration:
                pass


def write_cache(result: dict[str, Any], *, no_cache_write: bool) -> None:
    meta = result.pop("_cache_meta", None)
    if no_cache_write or not meta or result.get("cache_status") == "reused":
        return
    payload = {
        "schema": CACHE_SCHEMA,
        "parser_version": PARSER_VERSION,
        "source_stat_fingerprint": meta["fingerprint"],
        "filter_policy": meta["filter_policy"],
        "result": result,
    }
    atomic_write_json(Path(meta["path"]), payload, indent=None)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    catalog_path = args.catalog.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = (
        args.cache_dir.expanduser().resolve()
        if args.cache_dir
        else output_dir / ".cache" / "decks"
    )
    cache_dir.mkdir(parents=True, exist_ok=True)

    rows, catalog_mode = catalog_decks(catalog_path)
    decks = [normalized_deck_row(row) for row in rows]
    if args.limit:
        decks = decks[: args.limit]
    filter_policy = FILTER_POLICY_ALL if args.include_primitives else FILTER_POLICY_REUSABLE
    started_at = utc_now()

    element_tmp = output_dir / ".elements.jsonl.tmp"
    deck_tmp = output_dir / ".decks.jsonl.tmp"
    errors: list[dict[str, Any]] = []
    state_rows: list[dict[str, Any]] = []
    element_ids: set[str] = set()
    element_count = 0
    kind_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    cache_counts: Counter[str] = Counter()

    worker_kwargs = {
        "catalog_path": catalog_path,
        "catalog_dir": catalog_path.parent,
        "cache_dir": cache_dir,
        "incremental": args.incremental,
        "include_primitives": args.include_primitives,
    }
    try:
        with element_tmp.open("w", encoding="utf-8", newline="\n") as element_stream, deck_tmp.open(
            "w", encoding="utf-8", newline="\n"
        ) as deck_stream:
            for index, result in enumerate(
                ordered_parallel_results(decks, workers=args.workers, worker_kwargs=worker_kwargs),
                start=1,
            ):
                write_cache(result, no_cache_write=args.no_cache_write)
                deck_summary = result["deck"]
                deck_stream.write(json.dumps(deck_summary, ensure_ascii=False) + "\n")
                for element in result["elements"]:
                    element_id = element["element_id"]
                    if element_id in element_ids:
                        raise CatalogError(f"duplicate element_id in build: {element_id}")
                    element_ids.add(element_id)
                    element_stream.write(json.dumps(element, ensure_ascii=False) + "\n")
                    element_count += 1
                    kind_counts[element["kind"]] += 1
                errors.extend(result["errors"])
                status_counts[deck_summary.get("index_status", "unknown")] += 1
                cache_counts[result.get("cache_status", "unknown")] += 1
                state_rows.append(
                    {
                        "deck_id": deck_summary.get("deck_id"),
                        "source_stat_fingerprint": deck_summary.get("source_stat_fingerprint"),
                        "sha256_verified": deck_summary.get("sha256_verified"),
                        "index_status": deck_summary.get("index_status"),
                        "element_count": deck_summary.get("element_count", 0),
                        "cache_status": result.get("cache_status"),
                    }
                )
                if not args.quiet:
                    print(
                        f"[{index}/{len(decks)}] {deck_summary.get('index_status')} "
                        f"{deck_summary.get('element_count', 0)} elements — "
                        f"{deck_summary.get('relative_path')}",
                        file=sys.stderr,
                        flush=True,
                    )
            element_stream.flush()
            os.fsync(element_stream.fileno())
            deck_stream.flush()
            os.fsync(deck_stream.fileno())
        os.replace(element_tmp, output_dir / "elements.jsonl")
        os.replace(deck_tmp, output_dir / "decks.jsonl")
    except BaseException:
        for temporary in (element_tmp, deck_tmp):
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        raise

    # errors.json is the explicit user requirement; JSONL is emitted as a
    # streaming/browser convenience and mirrors the same rows exactly.
    atomic_write_json(output_dir / "errors.json", errors)
    atomic_write_text(
        output_dir / "errors.jsonl",
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in errors),
    )
    state = {
        "schema": "ppt-element-catalog/state-v1",
        "parser_version": PARSER_VERSION,
        "catalog": str(catalog_path),
        "filter_policy": filter_policy,
        "incremental": args.incremental,
        "decks": state_rows,
    }
    atomic_write_json(output_dir / "state.json", state)
    summary = {
        "schema": SUMMARY_SCHEMA,
        "parser": "ppt-element-catalog",
        "parser_version": PARSER_VERSION,
        "generated_at": utc_now(),
        "started_at": started_at,
        "source_policy": "read_only",
        "catalog": str(catalog_path),
        "catalog_output_dir": str(catalog_path.parent),
        "catalog_load_mode": catalog_mode,
        "output_dir": str(output_dir),
        "options": {
            "limit": args.limit,
            "incremental": args.incremental,
            "cache_dir": str(cache_dir),
            "include_primitives": args.include_primitives,
            "workers": args.workers,
        },
        "selection_policy": {
            "name": filter_policy,
            "default_records": [
                "top-level group",
                "top-level picture",
                "top-level chart/table/diagram/complex graphicFrame",
                "top-level connector",
                "top-level custom geometry",
                "nested group",
                "visual element directly targeted by p:timing",
                "slide timing asset",
            ],
            "not_emitted_by_default": [
                "primitive preset geometry",
                "plain text box",
                "nested primitive/picture",
            ],
            "primitive_and_text_counts_location": "decks.jsonl.slide_summaries",
        },
        "counts": {
            "selected_decks": len(decks),
            "deck_status": dict(sorted(status_counts.items())),
            "cache_status": dict(sorted(cache_counts.items())),
            "elements": element_count,
            "kinds": dict(sorted(kind_counts.items())),
            "errors": len(errors),
        },
        "outputs": {
            "elements": "elements.jsonl",
            "decks": "decks.jsonl",
            "errors": "errors.json",
            "errors_jsonl": "errors.jsonl",
            "state": "state.json",
        },
        "limitations": [
            "V1 records exact OOXML hashes but defers conservative cross-deck normalized content IDs.",
            "Nested rotation/flip geometry is an axis-aligned approximation and is labelled as such.",
            "Static importability is not PowerPoint/WPS native acceptance; risk never becomes low automatically.",
            "Automatic semantic_hint is retrieval context, not a human-confirmed label.",
        ],
    }
    atomic_write_json(output_dir / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (CatalogError, OSError, json.JSONDecodeError) as exc:
        print(
            json.dumps(
                {
                    "status": "FAIL_CLOSED",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        raise SystemExit(2)
