#!/usr/bin/env python3
"""Fail-closed structural validator for the PPT OOXML importer PoC.

The validator is intentionally independent from the importer implementation.  It
checks the produced OPC package, compares package/slide metrics with an expected
JSON case, verifies the immutable source locks, and optionally checks a loose
provenance sidecar contract.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import posixpath
import re
import sys
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
PRESENTATION_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"

DRAWING_OBJECTS = {
    "sp": "shape",
    "pic": "picture",
    "graphicFrame": "graphic_frame",
    "grpSp": "group",
    "cxnSp": "connector",
    "contentPart": "content_part",
}

ANIMATION_EFFECT_NODES = {
    "set",
    "anim",
    "animEffect",
    "animMotion",
    "animScale",
    "animRot",
    "animClr",
    "cmd",
    "audio",
    "video",
}

REL_ATTR_LOCAL_NAMES = {"id", "embed", "link"}


def local_name(value: str) -> str:
    return value.rsplit("}", 1)[-1]


def namespace(value: str) -> str:
    if value.startswith("{") and "}" in value:
        return value[1:].split("}", 1)[0]
    return ""


def is_presentation_main_tag(node: ET.Element, name: str) -> bool:
    """Exclude p14/p15 extension elements that reuse names such as sldId."""
    ns = namespace(node.tag)
    return local_name(node.tag) == name and (
        ns == PRESENTATION_NS or "purl.oclc.org/ooxml/presentationml" in ns
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def relationship_part_for(source_part: str | None) -> str:
    if not source_part:
        return "_rels/.rels"
    directory, base = posixpath.split(source_part)
    return posixpath.join(directory, "_rels", base + ".rels")


def source_part_for_relationship_part(rels_part: str) -> str | None:
    if rels_part == "_rels/.rels":
        return None
    directory, base = posixpath.split(rels_part)
    if posixpath.basename(directory) != "_rels" or not base.endswith(".rels"):
        raise ValueError(f"invalid relationship-part path: {rels_part}")
    return posixpath.join(posixpath.dirname(directory), base[:-5])


def resolve_internal_target(source_part: str | None, target: str) -> str:
    parsed = urlsplit(target)
    target_path = unquote(parsed.path)
    if target_path.startswith("/"):
        return posixpath.normpath(target_path.lstrip("/"))
    base = posixpath.dirname(source_part) if source_part else ""
    return posixpath.normpath(posixpath.join(base, target_path))


def xml_root(data: bytes, part: str, result: "ValidationResult") -> ET.Element | None:
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        result.error(f"XML parse failed: {part}: {exc}")
        return None


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    provenance_path: str | None = None

    def check(self, condition: bool, message: str) -> None:
        if condition:
            self.checks.append(message)
        else:
            self.errors.append(message)

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    @property
    def ok(self) -> bool:
        return not self.errors


class PackageInspector:
    def __init__(self, path: Path, result: ValidationResult):
        self.path = path
        self.result = result
        self.zf: ZipFile | None = None
        self.names: list[str] = []
        self.name_set: set[str] = set()
        self.relationships: dict[str | None, dict[str, dict[str, str]]] = {}
        self.content_types: dict[str, str] = {}
        self.default_content_types: dict[str, str] = {}
        self.presentation_part: str | None = None
        self.slide_parts: list[str] = []

    def __enter__(self) -> "PackageInspector":
        try:
            self.zf = ZipFile(self.path)
        except (OSError, BadZipFile) as exc:
            self.result.error(f"cannot open PPTX as ZIP: {self.path}: {exc}")
            return self
        self.names = [info.filename for info in self.zf.infolist() if not info.is_dir()]
        self.name_set = set(self.names)
        return self

    def __exit__(self, *_: Any) -> None:
        if self.zf is not None:
            self.zf.close()

    def read(self, part: str) -> bytes:
        assert self.zf is not None
        return self.zf.read(part)

    def parse_relationships(self) -> None:
        assert self.zf is not None
        for rels_part in sorted(name for name in self.name_set if name.endswith(".rels")):
            try:
                source = source_part_for_relationship_part(rels_part)
            except ValueError as exc:
                self.result.error(str(exc))
                continue
            if source is not None and source not in self.name_set:
                self.result.error(
                    f"relationship part has no source part: {rels_part} -> {source}"
                )
            root = xml_root(self.read(rels_part), rels_part, self.result)
            if root is None:
                continue
            rel_map: dict[str, dict[str, str]] = {}
            for rel in root:
                if local_name(rel.tag) != "Relationship":
                    continue
                attrs = dict(rel.attrib)
                rid = attrs.get("Id")
                if not rid:
                    self.result.error(f"relationship without Id: {rels_part}")
                    continue
                if rid in rel_map:
                    self.result.error(f"duplicate relationship Id {rid}: {rels_part}")
                    continue
                rel_map[rid] = attrs
                if attrs.get("TargetMode", "Internal") == "External":
                    continue
                target = attrs.get("Target")
                if not target:
                    self.result.error(f"internal relationship {rels_part}#{rid} has no target")
                    continue
                resolved = resolve_internal_target(source, target)
                attrs["_resolved_target"] = resolved
                if resolved.startswith("../") or resolved == "..":
                    self.result.error(
                        f"relationship escapes package root: {rels_part}#{rid} -> {target}"
                    )
                elif resolved not in self.name_set:
                    self.result.error(
                        f"missing internal relationship target: {rels_part}#{rid} -> {resolved}"
                    )
            self.relationships[source] = rel_map

    def parse_content_types(self) -> None:
        if "[Content_Types].xml" not in self.name_set:
            self.result.error("missing [Content_Types].xml")
            return
        root = xml_root(self.read("[Content_Types].xml"), "[Content_Types].xml", self.result)
        if root is None:
            return
        for entry in root:
            kind = local_name(entry.tag)
            if kind == "Default":
                ext = entry.attrib.get("Extension", "").lower()
                content_type = entry.attrib.get("ContentType", "")
                if ext in self.default_content_types and self.default_content_types[ext] != content_type:
                    self.result.error(f"conflicting ContentType Default for .{ext}")
                self.default_content_types[ext] = content_type
            elif kind == "Override":
                part = unquote(entry.attrib.get("PartName", "").lstrip("/"))
                content_type = entry.attrib.get("ContentType", "")
                if part in self.content_types and self.content_types[part] != content_type:
                    self.result.error(f"conflicting ContentType Override for {part}")
                self.content_types[part] = content_type
                if part not in self.name_set:
                    self.result.error(f"ContentType Override names missing part: {part}")

        for part in sorted(self.name_set):
            if part == "[Content_Types].xml":
                continue
            if part in self.content_types:
                continue
            ext = posixpath.basename(part).rsplit(".", 1)[-1].lower() if "." in part else ""
            if ext not in self.default_content_types:
                self.result.error(f"part has no ContentType mapping: {part}")

    def content_type_for(self, part: str) -> str | None:
        if part in self.content_types:
            return self.content_types[part]
        ext = posixpath.basename(part).rsplit(".", 1)[-1].lower() if "." in part else ""
        return self.default_content_types.get(ext)

    def verify_xml_relationship_references(self) -> None:
        for part in sorted(self.name_set):
            if part.endswith(".rels") or part == "[Content_Types].xml":
                continue
            content_type = self.content_type_for(part) or ""
            if not (part.endswith(".xml") or content_type.endswith("+xml") or content_type.endswith("/xml")):
                continue
            root = xml_root(self.read(part), part, self.result)
            if root is None:
                continue
            rel_map = self.relationships.get(part, {})
            for node in root.iter():
                for attr, value in node.attrib.items():
                    attr_ns = namespace(attr)
                    if local_name(attr) not in REL_ATTR_LOCAL_NAMES:
                        continue
                    if not attr_ns.endswith("/relationships"):
                        continue
                    if value and value not in rel_map:
                        self.result.error(
                            f"XML references missing relationship: {part} {local_name(node.tag)}@{local_name(attr)}={value}"
                        )

    def locate_presentation_and_slides(self) -> None:
        root_rels = self.relationships.get(None, {})
        candidates = []
        for rel in root_rels.values():
            if rel.get("TargetMode", "Internal") == "External":
                continue
            if rel.get("Type", "").rstrip("/").endswith("/officeDocument"):
                candidates.append(rel.get("_resolved_target"))
        if len(candidates) != 1:
            self.result.error(f"expected one package officeDocument relationship, found {len(candidates)}")
            if "ppt/presentation.xml" in self.name_set:
                self.presentation_part = "ppt/presentation.xml"
            return
        self.presentation_part = candidates[0]
        if not self.presentation_part or self.presentation_part not in self.name_set:
            return
        root = xml_root(self.read(self.presentation_part), self.presentation_part, self.result)
        if root is None:
            return
        rel_map = self.relationships.get(self.presentation_part, {})
        slide_parts: list[str] = []
        for node in root.iter():
            if not is_presentation_main_tag(node, "sldId"):
                continue
            rid = relationship_id(node)
            rel = rel_map.get(rid or "")
            if rel is None:
                self.result.error(f"presentation sldId references missing relationship: {rid}")
                continue
            part = rel.get("_resolved_target")
            if part:
                slide_parts.append(part)
        self.slide_parts = slide_parts

    def reachable_parts(self) -> set[str]:
        reachable: set[str] = set()
        queue: deque[str | None] = deque([None])
        visited_sources: set[str | None] = set()
        while queue:
            source = queue.popleft()
            if source in visited_sources:
                continue
            visited_sources.add(source)
            for rel in self.relationships.get(source, {}).values():
                if rel.get("TargetMode", "Internal") == "External":
                    continue
                target = rel.get("_resolved_target")
                if not target or target not in self.name_set:
                    continue
                if target not in reachable:
                    reachable.add(target)
                    queue.append(target)
        return reachable

    def package_metrics(self) -> dict[str, Any]:
        self.locate_presentation_and_slides()
        actual_slide_parts = sorted(
            part
            for part in self.name_set
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", part)
        )
        referenced = set(self.slide_parts)
        orphan_slides = sorted(set(actual_slide_parts) - referenced)
        unreachable = sorted(
            part
            for part in self.name_set - self.reachable_parts()
            if part != "[Content_Types].xml" and not part.endswith(".rels")
        )

        top_counts: Counter[str] = Counter()
        all_counts: Counter[str] = Counter()
        chart_refs = 0
        chart_parts: set[str] = set()
        timing_slide_count = 0
        transition_slide_count = 0
        animation_nodes: Counter[str] = Counter()
        animation_target_refs = 0

        for part in self.slide_parts:
            if part not in self.name_set:
                continue
            root = xml_root(self.read(part), part, self.result)
            if root is None:
                continue
            sp_tree = next((node for node in root.iter() if local_name(node.tag) == "spTree"), None)
            if sp_tree is not None:
                for child in list(sp_tree):
                    kind = DRAWING_OBJECTS.get(local_name(child.tag))
                    if kind:
                        top_counts[kind] += 1
                for node in sp_tree.iter():
                    kind = DRAWING_OBJECTS.get(local_name(node.tag))
                    if kind:
                        all_counts[kind] += 1

            slide_rels = self.relationships.get(part, {})
            for node in root.iter():
                if local_name(node.tag) == "chart" and "/chart" in namespace(node.tag):
                    chart_refs += 1
                    rid = relationship_id(node)
                    rel = slide_rels.get(rid or "")
                    if rel and rel.get("_resolved_target"):
                        chart_parts.add(rel["_resolved_target"])

            timing = next((node for node in root if local_name(node.tag) == "timing"), None)
            if timing is not None:
                timing_slide_count += 1
                for node in timing.iter():
                    name = local_name(node.tag)
                    animation_nodes[name] += 1
                    if name == "spTgt":
                        animation_target_refs += 1
            if any(local_name(node.tag) == "transition" for node in root):
                transition_slide_count += 1

        external_rel_count = sum(
            1
            for rels in self.relationships.values()
            for rel in rels.values()
            if rel.get("TargetMode") == "External"
        )
        effect_counts = {
            name: animation_nodes.get(name, 0)
            for name in sorted(ANIMATION_EFFECT_NODES)
            if animation_nodes.get(name, 0)
        }
        return {
            "visible_slide_count": len(self.slide_parts),
            "slide_part_count": len(actual_slide_parts),
            "orphan_slide_part_count": len(orphan_slides),
            "orphan_slide_parts": orphan_slides,
            "objects": {
                "top_level_total": sum(top_counts.values()),
                "all_total": sum(all_counts.values()),
                "top_level_by_type": dict(sorted(top_counts.items())),
                "all_by_type": dict(sorted(all_counts.items())),
            },
            "charts": {
                "chart_reference_count": chart_refs,
                "unique_chart_part_count": len(chart_parts),
                "chart_parts": sorted(chart_parts),
            },
            "animations": {
                "timing_slide_count": timing_slide_count,
                "transition_slide_count": transition_slide_count,
                "target_ref_count": animation_target_refs,
                "effect_node_count": sum(animation_nodes.get(name, 0) for name in ANIMATION_EFFECT_NODES),
                "effect_node_counts": effect_counts,
                "all_timing_node_counts": dict(sorted(animation_nodes.items())),
            },
            "package": {
                "member_count": len(self.names),
                "unique_member_count": len(self.name_set),
                "duplicate_member_count": len(self.names) - len(self.name_set),
                "external_relationship_count": external_rel_count,
                "unreachable_part_count": len(unreachable),
                "unreachable_parts": unreachable,
            },
        }

    def validate_package(self) -> dict[str, Any]:
        if self.zf is None:
            return {}
        duplicates = sorted(name for name, count in Counter(self.names).items() if count > 1)
        self.result.check(not duplicates, f"ZIP has no duplicate members; duplicates={duplicates[:20]}")
        try:
            first_bad = self.zf.testzip()
        except Exception as exc:  # encrypted/corrupt data must fail closed
            self.result.error(f"ZIP CRC validation raised {type(exc).__name__}: {exc}")
        else:
            self.result.check(first_bad is None, f"ZIP CRC check passed; first_bad={first_bad}")
        self.parse_relationships()
        self.parse_content_types()
        self.verify_xml_relationship_references()
        metrics = self.package_metrics()
        return metrics


def relationship_id(node: ET.Element) -> str | None:
    for attr, value in node.attrib.items():
        if local_name(attr) in REL_ATTR_LOCAL_NAMES and namespace(attr).endswith("/relationships"):
            return value
    return None


def c_nv_pr(node: ET.Element) -> ET.Element | None:
    for candidate in node.iter():
        if local_name(candidate.tag) == "cNvPr":
            return candidate
    return None


def drawing_children(node: ET.Element) -> list[ET.Element]:
    return [child for child in list(node) if local_name(child.tag) in DRAWING_OBJECTS]


def find_top_level_element(slide_root: ET.Element, expected: dict[str, Any]) -> tuple[ET.Element | None, int | None]:
    sp_tree = next((node for node in slide_root.iter() if local_name(node.tag) == "spTree"), None)
    if sp_tree is None:
        return None, None
    expected_id = str(expected.get("cNvPr_id", ""))
    kind = expected.get("kind", "")
    wanted_tag = {
        "group": "grpSp",
        "chart_graphicFrame": "graphicFrame",
        "graphicFrame": "graphicFrame",
        "shape": "sp",
        "picture": "pic",
    }.get(kind)
    objects = drawing_children(sp_tree)
    for index, node in enumerate(objects):
        if wanted_tag and local_name(node.tag) != wanted_tag:
            continue
        meta = c_nv_pr(node)
        if meta is not None and meta.attrib.get("id") == expected_id:
            return node, index
    return None, None


def element_bbox(node: ET.Element) -> dict[str, int] | None:
    xfrm = None
    for candidate in node.iter():
        if local_name(candidate.tag) == "xfrm":
            xfrm = candidate
            break
    if xfrm is None:
        return None
    off = next((child for child in xfrm if local_name(child.tag) == "off"), None)
    ext = next((child for child in xfrm if local_name(child.tag) == "ext"), None)
    if off is None or ext is None:
        return None
    try:
        return {
            "x": int(off.attrib["x"]),
            "y": int(off.attrib["y"]),
            "cx": int(ext.attrib["cx"]),
            "cy": int(ext.attrib["cy"]),
        }
    except (KeyError, ValueError):
        return None


def source_slide_locator(inspector: PackageInspector, ordinal: int) -> tuple[str | None, str | None, str | None]:
    inspector.locate_presentation_and_slides()
    if inspector.presentation_part is None or ordinal < 1:
        return None, None, None
    root = ET.fromstring(inspector.read(inspector.presentation_part))
    rel_map = inspector.relationships.get(inspector.presentation_part, {})
    sld_nodes = [node for node in root.iter() if is_presentation_main_tag(node, "sldId")]
    if ordinal > len(sld_nodes):
        return None, None, None
    node = sld_nodes[ordinal - 1]
    rid = relationship_id(node)
    part = rel_map.get(rid or "", {}).get("_resolved_target")
    return part, rid, node.attrib.get("id")


def type_suffix(value: str) -> str:
    return value.rstrip("/").rsplit("/", 1)[-1]


def verify_dependency(
    inspector: PackageInspector,
    source: dict[str, Any],
    dependency: dict[str, Any],
    result: ValidationResult,
) -> None:
    from_part = dependency.get("from") or source["slide_part"]
    rid = dependency.get("source_rId")
    part = dependency.get("part")
    rel = inspector.relationships.get(from_part, {}).get(rid)
    prefix = f"source {source['source_key']} dependency {from_part}#{rid}"
    result.check(rel is not None, f"{prefix} relationship exists")
    if rel is None:
        return
    result.check(rel.get("TargetMode", "Internal") != "External", f"{prefix} is internal")
    result.check(rel.get("_resolved_target") == part, f"{prefix} resolves to {part}")
    if dependency.get("rel_type"):
        result.check(
            type_suffix(rel.get("Type", "")) == dependency["rel_type"],
            f"{prefix} type is {dependency['rel_type']}",
        )
    if part not in inspector.name_set:
        result.error(f"{prefix} missing part {part}")
        return
    data = inspector.read(part)
    if dependency.get("sha256"):
        result.check(sha256_bytes(data) == dependency["sha256"], f"{prefix} SHA-256 matches")
    if "bytes" in dependency:
        result.check(len(data) == int(dependency["bytes"]), f"{prefix} byte size matches")
    if dependency.get("content_type"):
        result.check(
            inspector.content_type_for(part) == dependency["content_type"],
            f"{prefix} ContentType matches",
        )


def chart_types_and_series(chart_root: ET.Element) -> tuple[list[str], int]:
    chart_types: list[str] = []
    series = 0
    for node in chart_root.iter():
        name = local_name(node.tag)
        if name not in {"barChart", "lineChart", "areaChart", "pieChart", "doughnutChart", "scatterChart", "radarChart", "bubbleChart"}:
            continue
        direct = {local_name(child.tag): child.attrib.get("val") for child in list(node)}
        if name == "barChart":
            chart_types.append(f"barChart:{direct.get('barDir', '')}:{direct.get('grouping', '')}")
        elif name == "lineChart":
            chart_types.append(f"lineChart:{direct.get('grouping', '')}")
        else:
            chart_types.append(name)
        series += sum(1 for child in list(node) if local_name(child.tag) == "ser")
    return chart_types, series


def verify_timing_targets(slide_root: ET.Element, expected: list[dict[str, Any]], result: ValidationResult, key: str) -> None:
    parent = {child: node for node in slide_root.iter() for child in node}
    for item in expected:
        shape_id = str(item.get("target_cNvPr_id"))
        kind = item.get("kind")
        candidates = []
        for target in slide_root.iter():
            if local_name(target.tag) != "spTgt" or target.attrib.get("spid") != shape_id:
                continue
            current = target
            while current in parent:
                current = parent[current]
                if local_name(current.tag) == kind:
                    candidates.append(current)
                    break
        result.check(bool(candidates), f"source {key} timing target {shape_id}/{kind} exists")
        if not candidates:
            continue
        node = candidates[0]
        if item.get("transition") is not None:
            result.check(node.attrib.get("transition") == item["transition"], f"source {key} {kind} transition matches")
        if item.get("filter") is not None:
            result.check(node.attrib.get("filter") == item["filter"], f"source {key} {kind} filter matches")
        if item.get("duration_raw") is not None:
            ctn = next((desc for desc in node.iter() if local_name(desc.tag) == "cTn"), None)
            result.check(
                ctn is not None and ctn.attrib.get("dur") == str(item["duration_raw"]),
                f"source {key} {kind} duration matches",
            )


def verify_source_lock(source: dict[str, Any], result: ValidationResult) -> None:
    path = Path(source["deck_path"])
    key = source["source_key"]
    result.check(path.is_absolute(), f"source {key} path is absolute")
    result.check(path.is_file(), f"source {key} exists: {path}")
    if not path.is_file():
        return
    if "deck_size_bytes" in source:
        result.check(path.stat().st_size == int(source["deck_size_bytes"]), f"source {key} byte size matches")
    result.check(sha256_file(path) == source["deck_sha256"], f"source {key} deck SHA-256 matches")

    with PackageInspector(path, result) as inspector:
        if inspector.zf is None:
            return
        inspector.parse_relationships()
        inspector.parse_content_types()
        part, rid, sld_id = source_slide_locator(inspector, int(source["slide_ordinal"]))
        result.check(part == source["slide_part"], f"source {key} slide ordinal resolves to expected part")
        result.check(rid == source["presentation_relationship_id"], f"source {key} presentation relationship matches")
        result.check(str(sld_id) == str(source["p_sldId"]), f"source {key} p:sldId matches")
        if source["slide_part"] not in inspector.name_set:
            result.error(f"source {key} missing slide part {source['slide_part']}")
            return
        slide_data = inspector.read(source["slide_part"])
        result.check(sha256_bytes(slide_data) == source["slide_part_sha256"], f"source {key} slide SHA-256 matches")
        slide_root = xml_root(slide_data, source["slide_part"], result)
        if slide_root is None:
            return
        expected_element = source["element"]
        element, z_order = find_top_level_element(slide_root, expected_element)
        result.check(element is not None, f"source {key} target element exists at top level")
        if element is not None:
            meta = c_nv_pr(element)
            result.check(meta is not None and meta.attrib.get("name") == expected_element["cNvPr_name"], f"source {key} element name matches")
            if expected_element.get("creation_id"):
                creation = next((node for node in meta.iter() if local_name(node.tag) == "creationId"), None) if meta is not None else None
                result.check(
                    creation is not None and creation.attrib.get("id") == expected_element["creation_id"],
                    f"source {key} creationId matches",
                )
            if "z_order_zero_based" in expected_element:
                result.check(z_order == int(expected_element["z_order_zero_based"]), f"source {key} z-order matches")
            if expected_element.get("bbox_emu"):
                result.check(element_bbox(element) == expected_element["bbox_emu"], f"source {key} bbox matches")
            if "direct_child_count" in expected_element:
                children = drawing_children(element)
                result.check(len(children) == int(expected_element["direct_child_count"]), f"source {key} direct child count matches")
                counts = Counter(local_name(child.tag) for child in children)
                result.check(dict(counts) == expected_element.get("child_type_counts", {}), f"source {key} child type counts match")
                for child_expected in expected_element.get("children", []):
                    found = False
                    for child in children:
                        child_meta = c_nv_pr(child)
                        if child_meta is None:
                            continue
                        if child_meta.attrib.get("id") == str(child_expected["cNvPr_id"]):
                            found = (
                                local_name(child.tag) == child_expected["kind"]
                                and child_meta.attrib.get("name") == child_expected["cNvPr_name"]
                            )
                            if found and child_expected.get("rId"):
                                found = any(
                                    relationship_id(desc) == child_expected["rId"]
                                    for desc in child.iter()
                                )
                            break
                    result.check(found, f"source {key} child {child_expected['cNvPr_id']} matches")

            if expected_element.get("chart_rId"):
                chart_node = next((node for node in element.iter() if local_name(node.tag) == "chart"), None)
                result.check(
                    chart_node is not None and relationship_id(chart_node) == expected_element["chart_rId"],
                    f"source {key} chart relationship matches",
                )
                chart_part = expected_element.get("chart_part")
                if chart_part in inspector.name_set:
                    chart_root = ET.fromstring(inspector.read(chart_part))
                    types, series = chart_types_and_series(chart_root)
                    if expected_element.get("chart_types"):
                        result.check(types == expected_element["chart_types"], f"source {key} chart types match")
                    if "series_count" in expected_element:
                        result.check(series == int(expected_element["series_count"]), f"source {key} chart series count matches")

        for dependency in source.get("relationship_dependencies", []):
            verify_dependency(inspector, source, dependency, result)
        for dependency in source.get("context_dependencies", []):
            part = dependency["part"]
            result.check(part in inspector.name_set, f"source {key} context part exists: {part}")
            if part in inspector.name_set and dependency.get("sha256"):
                result.check(
                    sha256_bytes(inspector.read(part)) == dependency["sha256"],
                    f"source {key} context SHA-256 matches: {part}",
                )
        verify_timing_targets(slide_root, source.get("timing_targets", []), result, key)


def compare_expected(actual: Any, expected: Any, result: ValidationResult, path: str = "metrics") -> None:
    if isinstance(expected, dict):
        operators = {key for key in expected if key.startswith("$")}
        if operators:
            if "$eq" in expected:
                result.check(actual == expected["$eq"], f"{path} == {expected['$eq']!r}; actual={actual!r}")
            if "$gte" in expected:
                result.check(actual >= expected["$gte"], f"{path} >= {expected['$gte']!r}; actual={actual!r}")
            if "$lte" in expected:
                result.check(actual <= expected["$lte"], f"{path} <= {expected['$lte']!r}; actual={actual!r}")
            if "$contains" in expected:
                wanted = expected["$contains"]
                result.check(all(item in actual for item in wanted), f"{path} contains {wanted!r}")
            return
        if not isinstance(actual, dict):
            result.error(f"{path} expected object, actual={actual!r}")
            return
        for key, value in expected.items():
            if key not in actual:
                result.error(f"{path}.{key} missing; expected={value!r}")
            else:
                compare_expected(actual[key], value, result, f"{path}.{key}")
        return
    if isinstance(expected, list):
        result.check(actual == expected, f"{path} exact list match; actual={actual!r}")
        return
    result.check(actual == expected, f"{path} == {expected!r}; actual={actual!r}")


def normalize_path(value: Any) -> str:
    return os.path.normpath(os.path.expanduser(str(value)))


def normalize_provenance_entry(entry: dict[str, Any]) -> dict[str, Any]:
    aliases = {
        "source_path": ("source_path", "deck_path", "path"),
        "source_sha256": ("source_sha256", "deck_sha256", "sha256"),
        "slide_ordinal": ("slide_ordinal", "slide", "page", "source_slide"),
        "shape_id": ("shape_id", "cNvPr_id", "shape", "source_shape_id"),
        "mode": ("mode", "import_mode"),
    }
    out: dict[str, Any] = {}
    for canonical, names in aliases.items():
        for name in names:
            if name in entry:
                out[canonical] = entry[name]
                break
    if "source_path" in out:
        out["source_path"] = normalize_path(out["source_path"])
    if "source_sha256" in out:
        out["source_sha256"] = str(out["source_sha256"]).lower()
    if "slide_ordinal" in out:
        try:
            out["slide_ordinal"] = int(out["slide_ordinal"])
        except (TypeError, ValueError):
            pass
    if out.get("shape_id") in ("", "null", "None"):
        out["shape_id"] = None
    elif "shape_id" in out and out["shape_id"] is not None:
        out["shape_id"] = str(out["shape_id"])
    if "mode" in out:
        out["mode"] = str(out["mode"]).strip().lower()
    return out


def load_provenance(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".tsv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [normalize_provenance_entry(dict(row)) for row in csv.DictReader(handle, delimiter="\t")]
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        entries = None
        for key in ("imports", "entries", "provenance"):
            if isinstance(data.get(key), list):
                entries = data[key]
                break
        if entries is None:
            entries = [data]
    else:
        raise ValueError("provenance must be a JSON object/list or TSV")
    return [normalize_provenance_entry(entry) for entry in entries if isinstance(entry, dict)]


def auto_provenance_path(pptx: Path) -> Path | None:
    candidates = [
        Path(str(pptx) + ".provenance.json"),
        pptx.with_suffix(".provenance.json"),
        pptx.with_name(pptx.stem + ".provenance.tsv"),
        pptx.parent / "provenance.json",
        pptx.parent / "provenance.tsv",
    ]
    return next((path for path in candidates if path.is_file()), None)


def verify_provenance(
    pptx: Path,
    expected: dict[str, Any],
    explicit_path: Path | None,
    result: ValidationResult,
) -> None:
    required = bool(expected.get("required"))
    expected_entries = [normalize_provenance_entry(entry) for entry in expected.get("imports", [])]
    path = explicit_path or auto_provenance_path(pptx)
    if path is None:
        if required:
            result.error("required provenance sidecar not found; pass --provenance")
        return
    result.provenance_path = str(path)
    try:
        actual_entries = load_provenance(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        result.error(f"cannot parse provenance sidecar {path}: {exc}")
        return
    required_fields = {"source_path", "source_sha256", "slide_ordinal", "shape_id", "mode"}
    for index, entry in enumerate(actual_entries):
        missing = required_fields - entry.keys()
        if missing:
            result.error(f"provenance entry {index} missing fields: {sorted(missing)}")
    unmatched = list(actual_entries)
    for expected_entry in expected_entries:
        match_index = next(
            (
                index
                for index, actual_entry in enumerate(unmatched)
                if all(actual_entry.get(key) == value for key, value in expected_entry.items())
            ),
            None,
        )
        result.check(match_index is not None, f"provenance contains {expected_entry}")
        if match_index is not None:
            unmatched.pop(match_index)


def load_expectations(path: Path, case_name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expectation root must be an object")
    cases = data.get("cases")
    if not isinstance(cases, dict) or case_name not in cases:
        available = ", ".join(sorted(cases)) if isinstance(cases, dict) else "none"
        raise ValueError(f"unknown case {case_name!r}; available: {available}")
    return data, cases[case_name]


def report_payload(result: ValidationResult, pptx: Path, case_name: str) -> dict[str, Any]:
    return {
        "status": "PASS" if result.ok else "FAIL",
        "pptx": str(pptx),
        "case": case_name,
        "provenance": result.provenance_path,
        "error_count": len(result.errors),
        "warning_count": len(result.warnings),
        "errors": result.errors,
        "warnings": result.warnings,
        "metrics": result.metrics,
        "checks_passed": len(result.checks),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pptx", required=True, type=Path, help="imported PPTX to validate")
    parser.add_argument(
        "--expect",
        type=Path,
        default=Path(__file__).with_name("poc-sources.json"),
        help="expected-value/source-lock JSON",
    )
    parser.add_argument("--case", default="combined_fixture", help="case name in expected JSON")
    parser.add_argument("--provenance", type=Path, help="JSON or TSV provenance sidecar")
    parser.add_argument("--skip-source-lock", action="store_true", help="skip immutable source file checks")
    parser.add_argument("--report-json", type=Path, help="optional path for machine-readable report")
    args = parser.parse_args(argv)

    result = ValidationResult()
    if not args.pptx.is_file():
        result.error(f"PPTX does not exist: {args.pptx}")
        data = case = None
    else:
        try:
            data, case = load_expectations(args.expect, args.case)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            result.error(f"cannot load expectations: {exc}")
            data = case = None

    if data is not None and case is not None:
        if not args.skip_source_lock:
            source_by_key = {source["source_key"]: source for source in data.get("sources", [])}
            for source_key in case.get("required_source_keys", source_by_key):
                source = source_by_key.get(source_key)
                if source is None:
                    result.error(f"case references unknown source_key: {source_key}")
                else:
                    verify_source_lock(source, result)

        with PackageInspector(args.pptx, result) as inspector:
            result.metrics = inspector.validate_package()
        compare_expected(result.metrics, case.get("output_expectation", {}), result)
        verify_provenance(
            args.pptx,
            case.get("provenance", {}),
            args.provenance,
            result,
        )

    payload = report_payload(result, args.pptx, args.case)
    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
