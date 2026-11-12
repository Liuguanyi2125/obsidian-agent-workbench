#!/usr/bin/env python3
"""Fail-closed PowerPoint timing-tree retargeter.

This PoC copies one complete ``p:timing`` element from a donor slide into a
target slide and changes only explicit ``p:spTgt/@spid`` references according
to a caller-supplied JSON object.  It does not edit either input deck and never
overwrites an existing output.

The supported timing subset is deliberately narrow: the shape animation tree
used by the local 紫金版 P432 donor (set, animEffect, animMotion, and its
internal sequence navigation conditions).  Interactive shape triggers,
commands, sounds, media, chart/diagram/ink targets, relationship-bearing
timing nodes, and unknown timing elements fail closed.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import posixpath
import sys
import tempfile
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from lxml import etree


VERSION = "0.2.0-poc"

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

NS = {"p": P_NS, "r": R_NS, "rel": REL_NS, "ct": CT_NS}

REL_BASE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
RT_SLIDE = REL_BASE + "slide"

MEDIA_REL_TAILS = {"audio", "video", "media", "sound", "soundFile", "videoFile"}
MEDIA_EXTENSIONS = {
    ".aac",
    ".aiff",
    ".avi",
    ".m4a",
    ".m4v",
    ".mov",
    ".mp3",
    ".mp4",
    ".mpeg",
    ".mpg",
    ".wav",
    ".wma",
    ".wmv",
}

SUPPORTED_SHAPE_TAGS = {
    f"{{{P_NS}}}sp",
    f"{{{P_NS}}}pic",
    f"{{{P_NS}}}cxnSp",
    f"{{{P_NS}}}grpSp",
}

# Exact element vocabulary exercised by the verified P432 timing donor.
ALLOWED_TIMING_LOCALS = {
    "timing",
    "tnLst",
    "par",
    "cTn",
    "childTnLst",
    "seq",
    "stCondLst",
    "cond",
    "tn",
    "set",
    "cBhvr",
    "tgtEl",
    "spTgt",
    "attrNameLst",
    "attrName",
    "to",
    "strVal",
    "animEffect",
    "animMotion",
    "rCtr",
    "prevCondLst",
    "sldTgt",
    "nextCondLst",
}

BLOCKED_TIMING_LOCALS = {
    "audio",
    "video",
    "mediaNode",
    "cMediaNode",
    "sndAc",
    "stSnd",
    "endSnd",
    "sndTgt",
    "cmd",
    "inkTgt",
    "graphicEl",
    "oleChartEl",
    "bldLst",
    "bldP",
    "bldDgm",
    "bldGraphic",
}


class RetargetError(RuntimeError):
    """Expected, user-actionable retargeting failure."""


class UnsupportedFeatureError(RetargetError):
    """The donor/target depends on an intentionally unsupported feature."""


@dataclass(frozen=True)
class Relationship:
    rid: str
    rel_type: str
    target: str
    target_mode: str | None

    @property
    def external(self) -> bool:
        return self.target_mode == "External"

    @property
    def tail(self) -> str:
        return self.rel_type.rsplit("/", 1)[-1]


@dataclass
class PackageData:
    path: Path
    entries: dict[str, bytes]
    order: list[str]
    sha256: str


@dataclass(frozen=True)
class MappingPlan:
    path: Path
    sha256: str
    schema: str
    mapping: dict[int, int]
    semantic_order: list[dict[str, object]]
    donor: dict[str, object]
    target: dict[str, object]


def xml_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        huge_tree=False,
        remove_blank_text=False,
    )


def parse_xml(payload: bytes, label: str) -> etree._Element:
    try:
        return etree.fromstring(payload, parser=xml_parser())
    except etree.XMLSyntaxError as exc:
        raise RetargetError(f"invalid XML in {label}: {exc}") from exc


def xml_bytes(root: etree._Element) -> bytes:
    return etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True,
        standalone=True,
    )


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_ascii_decimal(value: object) -> bool:
    return (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
    )


def canonical_hash(element: etree._Element) -> str:
    return sha256_bytes(etree.tostring(element, method="c14n"))


def normalized_timing_hash(element: etree._Element) -> str:
    """Hash timing semantics without unused namespaces inherited from p:sld."""
    return canonical_hash(copy.deepcopy(element))


def rels_path(part: str) -> str:
    if not part:
        return "_rels/.rels"
    directory, filename = posixpath.split(part)
    return posixpath.join(directory, "_rels", filename + ".rels")


def source_part_for_rels(relationship_part: str) -> str:
    if relationship_part == "_rels/.rels":
        return ""
    directory, filename = posixpath.split(relationship_part)
    if posixpath.basename(directory) != "_rels" or not filename.endswith(".rels"):
        raise RetargetError(f"invalid relationship part: {relationship_part}")
    return posixpath.join(posixpath.dirname(directory), filename[:-5])


def resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def package_extension(part: str) -> str:
    if part.endswith(".rels"):
        return "rels"
    return posixpath.splitext(part)[1].lstrip(".").lower()


def load_package(path: Path) -> PackageData:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise RetargetError(f"file does not exist: {path}")
    if path.suffix.lower() != ".pptx":
        raise UnsupportedFeatureError(f"only .pptx is supported: {path.name}")

    entries: dict[str, bytes] = {}
    order: list[str] = []
    try:
        with zipfile.ZipFile(path) as archive:
            names = [info.filename for info in archive.infolist()]
            duplicates = sorted(
                name for name, count in Counter(names).items() if count > 1
            )
            if duplicates:
                raise RetargetError(
                    "duplicate ZIP entries are not accepted: "
                    + ", ".join(duplicates[:10])
                )
            bad_member = archive.testzip()
            if bad_member is not None:
                raise RetargetError(f"ZIP CRC failure: {bad_member}")
            for info in archive.infolist():
                order.append(info.filename)
                entries[info.filename] = archive.read(info)
    except zipfile.BadZipFile as exc:
        raise RetargetError(f"invalid PPTX ZIP: {path}") from exc

    required = {
        "[Content_Types].xml",
        "_rels/.rels",
        "ppt/presentation.xml",
        "ppt/_rels/presentation.xml.rels",
    }
    missing = sorted(required - entries.keys())
    if missing:
        raise RetargetError(f"incomplete PPTX package; missing: {missing}")

    unsafe_parts = sorted(
        name
        for name in entries
        if name.lower().startswith("_xmlsignatures/")
        or name.lower().endswith("/vbaproject.bin")
        or name.lower().endswith("/vbaprojectsignature.bin")
        or name.lower().endswith("/vbadata.xml")
    )
    if unsafe_parts:
        raise UnsupportedFeatureError(
            "signed or VBA-bearing packages are not retargeted: "
            + ", ".join(unsafe_parts[:10])
        )
    return PackageData(path, entries, order, sha256_file(path))


def relationships(entries: dict[str, bytes], source_part: str) -> list[Relationship]:
    relationship_part = rels_path(source_part)
    payload = entries.get(relationship_part)
    if payload is None:
        return []
    root = parse_xml(payload, relationship_part)
    rows: list[Relationship] = []
    for node in root.findall(f"{{{REL_NS}}}Relationship"):
        rows.append(
            Relationship(
                node.get("Id", ""),
                node.get("Type", ""),
                node.get("Target", ""),
                node.get("TargetMode"),
            )
        )
    duplicate_ids = sorted(
        rid for rid, count in Counter(row.rid for row in rows).items() if count > 1
    )
    if duplicate_ids:
        raise RetargetError(
            f"duplicate relationship ids in {relationship_part}: {duplicate_ids}"
        )
    return rows


def relationship_map(entries: dict[str, bytes], source_part: str) -> dict[str, Relationship]:
    return {row.rid: row for row in relationships(entries, source_part)}


def presentation_root(entries: dict[str, bytes]) -> etree._Element:
    return parse_xml(entries["ppt/presentation.xml"], "ppt/presentation.xml")


def presentation_slides(entries: dict[str, bytes]) -> list[str]:
    root = presentation_root(entries)
    rel_by_id = relationship_map(entries, "ppt/presentation.xml")
    slide_list = root.find("p:sldIdLst", namespaces=NS)
    if slide_list is None:
        return []
    parts: list[str] = []
    for index, node in enumerate(slide_list.findall("p:sldId", namespaces=NS), 1):
        rid = node.get(f"{{{R_NS}}}id", "")
        rel = rel_by_id.get(rid)
        if rel is None or rel.external or rel.rel_type != RT_SLIDE:
            raise RetargetError(
                f"presentation slide {index} has invalid relationship {rid}"
            )
        part = resolve_target("ppt/presentation.xml", rel.target)
        if part not in entries:
            raise RetargetError(f"presentation slide {index} is missing {part}")
        parts.append(part)
    return parts


def slide_part(entries: dict[str, bytes], slide_number: int) -> str:
    parts = presentation_slides(entries)
    if slide_number < 1 or slide_number > len(parts):
        raise RetargetError(f"slide {slide_number} out of range 1..{len(parts)}")
    return parts[slide_number - 1]


def slide_size(entries: dict[str, bytes]) -> tuple[int, int]:
    size = presentation_root(entries).find("p:sldSz", namespaces=NS)
    if size is None:
        return 12192000, 6858000
    return int(size.get("cx", "12192000")), int(size.get("cy", "6858000"))


def ensure_compatible_slide_size(source: PackageData, target: PackageData) -> None:
    source_size = slide_size(source.entries)
    target_size = slide_size(target.entries)
    if any(
        abs(source_axis - target_axis) > 1
        for source_axis, target_axis in zip(source_size, target_size)
    ):
        raise UnsupportedFeatureError(
            "slide-size conversion is not implemented; "
            f"source={source_size}, target={target_size}"
        )


def validate_package(entries: dict[str, bytes]) -> dict[str, int]:
    errors: list[str] = []
    relationship_count = 0
    external_count = 0
    for relationship_part in sorted(name for name in entries if name.endswith(".rels")):
        try:
            source_part = source_part_for_rels(relationship_part)
        except RetargetError as exc:
            errors.append(str(exc))
            continue
        if source_part and source_part not in entries:
            errors.append(
                f"orphan relationship part {relationship_part}; source missing {source_part}"
            )
            continue
        try:
            rows = relationships(entries, source_part)
        except RetargetError as exc:
            errors.append(str(exc))
            continue
        relationship_count += len(rows)
        for rel in rows:
            if rel.external:
                external_count += 1
                continue
            target = resolve_target(source_part, rel.target)
            if target not in entries:
                errors.append(
                    f"unresolved relationship: {source_part} {rel.rid} -> {target}"
                )

    content_types = parse_xml(entries["[Content_Types].xml"], "[Content_Types].xml")
    defaults = {
        node.get("Extension", "").lower()
        for node in content_types.findall(f"{{{CT_NS}}}Default")
    }
    overrides = {
        node.get("PartName", "").lstrip("/")
        for node in content_types.findall(f"{{{CT_NS}}}Override")
    }
    for part in sorted(entries):
        if part == "[Content_Types].xml" or part.endswith("/"):
            continue
        if part not in overrides and package_extension(part) not in defaults:
            errors.append(f"no content type for part: {part}")
    for part in sorted(overrides):
        if part not in entries:
            errors.append(f"content-type override points to missing part: {part}")

    try:
        visible_slides = len(presentation_slides(entries))
    except RetargetError as exc:
        errors.append(str(exc))
        visible_slides = 0
    if errors:
        raise RetargetError("package validation failed:\n" + "\n".join(errors[:50]))
    return {
        "entries": len(entries),
        "relationships": relationship_count,
        "external_relationships": external_count,
        "visible_slides": visible_slides,
    }


def reject_external_relationships(validation: dict[str, int], role: str) -> None:
    count = validation["external_relationships"]
    if count:
        raise UnsupportedFeatureError(
            f"{role} package has {count} external relationship(s); none are allowed"
        )


def reject_slide_media_relationships(
    entries: dict[str, bytes], slide_part_name: str, role: str
) -> None:
    for rel in relationships(entries, slide_part_name):
        target_suffix = posixpath.splitext(rel.target.lower())[1]
        if rel.tail in MEDIA_REL_TAILS or target_suffix in MEDIA_EXTENSIONS:
            raise UnsupportedFeatureError(
                f"{role} slide has unsupported media relationship: "
                f"{rel.rid} ({rel.tail}) -> {rel.target}"
            )


def slide_root(entries: dict[str, bytes], part: str) -> etree._Element:
    return parse_xml(entries[part], part)


def animatable_shape_ids(root: etree._Element) -> set[int]:
    shape_tree = root.find("p:cSld/p:spTree", namespaces=NS)
    if shape_tree is None:
        raise RetargetError("slide has no p:cSld/p:spTree")
    all_values: list[int] = []
    for child in shape_tree:
        if not isinstance(child.tag, str):
            continue
        for node in child.xpath(".//p:cNvPr", namespaces=NS):
            raw = node.get("id", "")
            if not is_ascii_decimal(raw):
                raise UnsupportedFeatureError(f"non-numeric shape id: {raw!r}")
            all_values.append(int(raw))
    duplicates = sorted(
        value for value, count in Counter(all_values).items() if count > 1
    )
    if duplicates:
        raise UnsupportedFeatureError(f"slide contains duplicate shape ids: {duplicates}")

    own_cnvpr_paths = {
        f"{{{P_NS}}}sp": "p:nvSpPr/p:cNvPr",
        f"{{{P_NS}}}pic": "p:nvPicPr/p:cNvPr",
        f"{{{P_NS}}}cxnSp": "p:nvCxnSpPr/p:cNvPr",
        f"{{{P_NS}}}grpSp": "p:nvGrpSpPr/p:cNvPr",
    }
    values: set[int] = set()

    def collect(shape: etree._Element) -> None:
        path = own_cnvpr_paths.get(shape.tag)
        if path is None:
            return
        own_cnvpr = shape.find(path, namespaces=NS)
        if own_cnvpr is None:
            raise UnsupportedFeatureError(
                f"shape has no non-visual id: p:{etree.QName(shape).localname}"
            )
        own_id = int(own_cnvpr.get("id", "0"))
        has_unsupported_descendant = bool(
            shape.xpath(".//p:graphicFrame | .//p:contentPart", namespaces=NS)
        )
        if not has_unsupported_descendant:
            values.add(own_id)
        if shape.tag == f"{{{P_NS}}}grpSp":
            for child in shape:
                if isinstance(child.tag, str) and child.tag in SUPPORTED_SHAPE_TAGS:
                    collect(child)

    for child in shape_tree:
        if isinstance(child.tag, str) and child.tag in SUPPORTED_SHAPE_TAGS:
            collect(child)
    return values


def direct_timing(root: etree._Element) -> etree._Element | None:
    return root.find("p:timing", namespaces=NS)


def timing_tag_counts(timing: etree._Element) -> dict[str, int]:
    return dict(Counter(etree.QName(node).localname for node in timing.iter()))


def validate_nav_slide_target(cond: etree._Element, event: str) -> None:
    expected_parent = "prevCondLst" if event == "onPrev" else "nextCondLst"
    parent = cond.getparent()
    if parent is None or etree.QName(parent).localname != expected_parent:
        raise UnsupportedFeatureError(
            f"{event} condition is not inside p:{expected_parent}"
        )
    children = list(cond)
    if len(children) != 1 or etree.QName(children[0]).localname != "tgtEl":
        raise UnsupportedFeatureError(
            f"{event} condition must target the current slide only"
        )
    targets = list(children[0])
    if len(targets) != 1 or etree.QName(targets[0]).localname != "sldTgt":
        raise UnsupportedFeatureError(
            f"{event} condition has an unsupported trigger target"
        )


def analyze_timing(timing: etree._Element, source_shape_ids: set[int]) -> dict[str, object]:
    if timing.tag != f"{{{P_NS}}}timing":
        raise UnsupportedFeatureError("selected timing root is not p:timing")

    for node in timing.iter():
        if not isinstance(node.tag, str):
            raise UnsupportedFeatureError(
                "timing comments or processing instructions are not supported"
            )
        qname = etree.QName(node)
        if qname.namespace != P_NS:
            raise UnsupportedFeatureError(
                f"timing contains unsupported namespace element: {qname}"
            )
        if qname.localname in BLOCKED_TIMING_LOCALS:
            raise UnsupportedFeatureError(
                f"timing contains blocked {qname.localname} node"
            )
        if qname.localname not in ALLOWED_TIMING_LOCALS:
            raise UnsupportedFeatureError(
                f"timing element is outside the verified subset: {qname.localname}"
            )
        for attr_name in node.attrib:
            attr_qname = etree.QName(attr_name)
            if attr_qname.namespace == R_NS:
                raise UnsupportedFeatureError(
                    f"timing contains relationship-bearing attribute: "
                    f"{qname.localname}/r:{attr_qname.localname}"
                )
            if attr_qname.localname == "spid" and qname.localname != "spTgt":
                raise UnsupportedFeatureError(
                    f"unsupported shape target attribute on p:{qname.localname}"
                )

    ctn_ids: list[int] = []
    for node in timing.xpath(".//p:cTn", namespaces=NS):
        raw = node.get("id", "")
        if not is_ascii_decimal(raw):
            raise UnsupportedFeatureError(f"non-numeric cTn id: {raw!r}")
        ctn_ids.append(int(raw))
    duplicate_ctn = sorted(
        value for value, count in Counter(ctn_ids).items() if count > 1
    )
    if duplicate_ctn:
        raise UnsupportedFeatureError(f"duplicate cTn ids: {duplicate_ctn}")
    ctn_id_set = set(ctn_ids)

    sp_targets: list[int] = []
    for node in timing.xpath(".//p:spTgt", namespaces=NS):
        raw = node.get("spid", "")
        if not is_ascii_decimal(raw):
            raise UnsupportedFeatureError(f"non-numeric spTgt id: {raw!r}")
        value = int(raw)
        if value not in source_shape_ids:
            raise UnsupportedFeatureError(
                f"source timing targets missing source shape id {value}"
            )
        sp_targets.append(value)
    if not sp_targets:
        raise UnsupportedFeatureError("source timing has no p:spTgt targets")

    event_counts: Counter[str] = Counter()
    for cond in timing.xpath(".//p:cond", namespaces=NS):
        event = cond.get("evt")
        children = list(cond)
        if event is None:
            if children:
                raise UnsupportedFeatureError(
                    "condition without evt contains an unsupported trigger target"
                )
            continue
        event_counts[event] += 1
        if event == "onBegin":
            if len(children) != 1 or etree.QName(children[0]).localname != "tn":
                raise UnsupportedFeatureError(
                    "onBegin condition must reference one internal timing node"
                )
            raw = children[0].get("val", "")
            if not is_ascii_decimal(raw) or int(raw) not in ctn_id_set:
                raise UnsupportedFeatureError(
                    f"onBegin condition references unknown timing node {raw!r}"
                )
        elif event in {"onPrev", "onNext"}:
            validate_nav_slide_target(cond, event)
        else:
            raise UnsupportedFeatureError(
                f"interactive/unsupported trigger event is not allowed: {event}"
            )

    for timing_ref in timing.xpath(".//p:tn", namespaces=NS):
        parent = timing_ref.getparent()
        if (
            parent is None
            or etree.QName(parent).localname != "cond"
            or parent.get("evt") != "onBegin"
        ):
            raise UnsupportedFeatureError(
                "p:tn is allowed only as an internal onBegin timing-node reference"
            )

    for target in timing.xpath(".//p:tgtEl", namespaces=NS):
        children = list(target)
        if len(children) != 1:
            raise UnsupportedFeatureError(
                "p:tgtEl must contain exactly one verified target"
            )
        local = etree.QName(children[0]).localname
        if local == "spTgt":
            continue
        if local == "sldTgt":
            cond = target.getparent()
            if cond is None or etree.QName(cond).localname != "cond":
                raise UnsupportedFeatureError("p:sldTgt is outside a navigation condition")
            event = cond.get("evt", "")
            if event not in {"onPrev", "onNext"}:
                raise UnsupportedFeatureError(
                    f"p:sldTgt is used by unsupported event {event!r}"
                )
            continue
        raise UnsupportedFeatureError(f"unsupported timing target element: p:{local}")

    for behavior in timing.xpath(".//p:cBhvr", namespaces=NS):
        targets = behavior.findall("p:tgtEl", namespaces=NS)
        if len(targets) != 1:
            raise UnsupportedFeatureError(
                "each p:cBhvr must contain exactly one p:tgtEl"
            )
        child = list(targets[0])
        if len(child) != 1 or etree.QName(child[0]).localname != "spTgt":
            raise UnsupportedFeatureError("p:cBhvr target must be p:spTgt")

    return {
        "timing_c14n_sha256": canonical_hash(timing),
        "timing_normalized_c14n_sha256": normalized_timing_hash(timing),
        "tag_counts": timing_tag_counts(timing),
        "cTn_count": len(ctn_ids),
        "spTgt_count": len(sp_targets),
        "spTgt_unique_ids": sorted(set(sp_targets)),
        "condition_events": dict(sorted(event_counts.items())),
        "verified_subset": "shape-set-effect-motion-with-internal-sequence-navigation",
    }


def duplicate_rejecting_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise RetargetError(f"mapping JSON contains duplicate key: {key!r}")
        result[key] = value
    return result


def parse_shape_id(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise RetargetError(f"{label} is not an integer: {value!r}")
    value_text = str(value)
    if not is_ascii_decimal(value_text) or int(value_text) <= 0:
        raise RetargetError(f"{label} is not a positive integer: {value!r}")
    return int(value_text)


def parse_mapping_object(raw: object) -> dict[int, int]:
    if not isinstance(raw, dict):
        raise RetargetError(
            "shape_id_mapping must be an object: old_shape_id -> new_shape_id"
        )
    mapping: dict[int, int] = {}
    for raw_key, raw_value in raw.items():
        if not is_ascii_decimal(raw_key):
            raise RetargetError(f"mapping key is not a numeric string: {raw_key!r}")
        old_id = int(raw_key)
        new_id = parse_shape_id(raw_value, "mapping value")
        if old_id in mapping:
            raise RetargetError(f"mapping normalizes to duplicate old id: {old_id}")
        if old_id <= 0:
            raise RetargetError("shape ids must be positive integers")
        mapping[old_id] = new_id
    duplicate_targets = sorted(
        value for value, count in Counter(mapping.values()).items() if count > 1
    )
    if duplicate_targets:
        raise UnsupportedFeatureError(
            f"mapping must be one-to-one; duplicate target ids: {duplicate_targets}"
        )
    return mapping


def parse_semantic_order(
    raw: object, mapping: dict[int, int]
) -> list[dict[str, object]]:
    if not isinstance(raw, list) or not raw:
        raise RetargetError(
            "rich mapping sidecar requires a non-empty semantic_order array"
        )
    normalized: list[dict[str, object]] = []
    pairs: list[tuple[int, int]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise RetargetError(f"semantic_order[{index}] must be an object")
        order = item.get("order")
        if isinstance(order, bool) or not isinstance(order, int) or order != index:
            raise RetargetError(
                "semantic_order order values must be contiguous and match array "
                f"position; index={index}, order={order!r}"
            )
        role = item.get("role")
        if not isinstance(role, str) or not role.strip():
            raise RetargetError(f"semantic_order[{index}].role must be non-empty")
        donor_id = parse_shape_id(
            item.get("donor_shape_id"),
            f"semantic_order[{index}].donor_shape_id",
        )
        target_id = parse_shape_id(
            item.get("target_shape_id"),
            f"semantic_order[{index}].target_shape_id",
        )
        if mapping.get(donor_id) != target_id:
            raise RetargetError(
                "semantic_order pair disagrees with shape_id_mapping: "
                f"{donor_id} -> {target_id}"
            )
        pairs.append((donor_id, target_id))
        normalized.append(copy.deepcopy(item))

    duplicate_donors = sorted(
        value
        for value, count in Counter(pair[0] for pair in pairs).items()
        if count > 1
    )
    duplicate_targets = sorted(
        value
        for value, count in Counter(pair[1] for pair in pairs).items()
        if count > 1
    )
    if duplicate_donors or duplicate_targets:
        raise RetargetError(
            "semantic_order must list each donor and target exactly once; "
            f"duplicate_donors={duplicate_donors}, "
            f"duplicate_targets={duplicate_targets}"
        )
    if set(pairs) != set(mapping.items()) or len(pairs) != len(mapping):
        raise RetargetError(
            "semantic_order pairs must exactly cover shape_id_mapping"
        )
    return normalized


def load_mapping(path: Path) -> MappingPlan:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise RetargetError(f"mapping file does not exist: {path}")
    try:
        payload = path.read_bytes()
        raw = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=duplicate_rejecting_object,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RetargetError(f"invalid mapping JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise RetargetError("mapping JSON must be an object: old_shape_id -> new_shape_id")
    if "shape_id_mapping" in raw:
        schema = raw.get("schema")
        if schema != "ppt-animation-retarget/semantic-map-v1":
            raise UnsupportedFeatureError(
                "unsupported rich mapping schema: " + repr(schema)
            )
        mapping = parse_mapping_object(raw["shape_id_mapping"])
        semantic_order = parse_semantic_order(raw.get("semantic_order"), mapping)
        donor = raw.get("donor")
        target = raw.get("target")
        if not isinstance(donor, dict) or not isinstance(target, dict):
            raise RetargetError("rich mapping sidecar requires donor and target objects")
    else:
        schema = "ppt-animation-retarget/flat-map-v1"
        mapping = parse_mapping_object(raw)
        semantic_order = []
        donor = {}
        target = {}
    return MappingPlan(
        path=path,
        sha256=sha256_bytes(payload),
        schema=schema,
        mapping=mapping,
        semantic_order=semantic_order,
        donor=copy.deepcopy(donor),
        target=copy.deepcopy(target),
    )


def validate_mapping(
    mapping: dict[int, int],
    source_target_ids: set[int],
    target_shape_ids: set[int],
) -> None:
    mapping_keys = set(mapping)
    missing = sorted(source_target_ids - mapping_keys)
    extra = sorted(mapping_keys - source_target_ids)
    if missing or extra:
        raise RetargetError(
            f"mapping keys must exactly match donor spTgt ids; missing={missing}, extra={extra}"
        )
    missing_targets = sorted(set(mapping.values()) - target_shape_ids)
    if missing_targets:
        raise RetargetError(
            f"mapping targets are not present on target slide: {missing_targets}"
        )


def shape_names_by_id(root: etree._Element) -> dict[int, str]:
    names: dict[int, str] = {}
    for node in root.xpath(".//p:cNvPr", namespaces=NS):
        raw = node.get("id", "")
        if not is_ascii_decimal(raw):
            raise UnsupportedFeatureError(f"non-numeric shape id: {raw!r}")
        shape_id = int(raw)
        if shape_id in names:
            raise UnsupportedFeatureError(f"duplicate shape id: {shape_id}")
        names[shape_id] = node.get("name", "")
    return names


def validate_mapping_context(
    plan: MappingPlan,
    source: PackageData,
    source_slide: int,
    source_root: etree._Element,
    target: PackageData,
    target_slide: int,
    target_root: etree._Element,
) -> None:
    if not plan.semantic_order:
        return
    for role, declared, package, slide_number in (
        ("donor", plan.donor, source, source_slide),
        ("target", plan.target, target, target_slide),
    ):
        declared_hash = declared.get("sha256")
        declared_slide = declared.get("slide")
        if declared_hash != package.sha256:
            raise RetargetError(
                f"{role} SHA-256 disagrees with rich mapping sidecar: "
                f"declared={declared_hash!r}, actual={package.sha256}"
            )
        if (
            isinstance(declared_slide, bool)
            or not isinstance(declared_slide, int)
            or declared_slide != slide_number
        ):
            raise RetargetError(
                f"{role} slide disagrees with rich mapping sidecar: "
                f"declared={declared_slide!r}, requested={slide_number}"
            )

    source_names = shape_names_by_id(source_root)
    target_names = shape_names_by_id(target_root)
    for index, item in enumerate(plan.semantic_order):
        donor_id = int(item["donor_shape_id"])
        target_id = int(item["target_shape_id"])
        donor_name = item.get("donor_shape_name")
        target_name = item.get("target_name")
        if not isinstance(donor_name, str) or not donor_name:
            raise RetargetError(
                f"semantic_order[{index}] requires donor_shape_name"
            )
        if not isinstance(target_name, str) or not target_name:
            raise RetargetError(f"semantic_order[{index}] requires target_name")
        if source_names.get(donor_id) != donor_name:
            raise RetargetError(
                f"semantic_order[{index}] donor id/name mismatch: "
                f"id={donor_id}, declared={donor_name!r}, "
                f"actual={source_names.get(donor_id)!r}"
            )
        if target_names.get(target_id) != target_name:
            raise RetargetError(
                f"semantic_order[{index}] target id/name mismatch: "
                f"id={target_id}, declared={target_name!r}, "
                f"actual={target_names.get(target_id)!r}"
            )


def remap_sp_targets(timing: etree._Element, mapping: dict[int, int]) -> list[int]:
    remapped: list[int] = []
    for node in timing.xpath(".//p:spTgt", namespaces=NS):
        raw = node.get("spid", "")
        if not is_ascii_decimal(raw) or int(raw) not in mapping:
            raise RetargetError(f"unmapped spTgt encountered during rewrite: {raw!r}")
        new_id = mapping[int(raw)]
        node.set("spid", str(new_id))
        remapped.append(new_id)
    return remapped


def reverse_retargeted_hash(timing: etree._Element, mapping: dict[int, int]) -> str:
    reverse = {new_id: old_id for old_id, new_id in mapping.items()}
    restored = copy.deepcopy(timing)
    for node in restored.xpath(".//p:spTgt", namespaces=NS):
        raw = node.get("spid", "")
        if not is_ascii_decimal(raw) or int(raw) not in reverse:
            raise RetargetError(f"cannot reverse retargeted spTgt {raw!r}")
        node.set("spid", str(reverse[int(raw)]))
    return normalized_timing_hash(restored)


def insert_timing(slide: etree._Element, timing: etree._Element) -> None:
    if direct_timing(slide) is not None:
        raise UnsupportedFeatureError("target slide already has p:timing")
    for index, child in enumerate(slide):
        if etree.QName(child).localname == "extLst":
            slide.insert(index, timing)
            return
    slide.append(timing)


def ensure_new_output(source: Path, target: Path, output: Path) -> Path:
    output = output.expanduser().resolve()
    if output.exists():
        raise RetargetError(f"output already exists; refusing overwrite: {output}")
    if output in {source.resolve(), target.resolve()}:
        raise RetargetError("output must differ from source and target")
    return output


def write_verified_output(
    entries: dict[str, bytes],
    order: list[str],
    output: Path,
    verifier: Callable[[PackageData], dict[str, object]],
) -> tuple[dict[str, object], str]:
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.stem}.",
            suffix=".pptx",
            dir=output.parent,
            delete=False,
        ) as stream:
            temp_path = Path(stream.name)
        written: set[str] = set()
        with zipfile.ZipFile(
            temp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as archive:
            for name in order:
                if name in entries and name not in written:
                    archive.writestr(name, entries[name])
                    written.add(name)
            for name in sorted(entries.keys() - written):
                archive.writestr(name, entries[name])
                written.add(name)
        temp_package = load_package(temp_path)
        evidence = verifier(temp_package)
        output_sha256 = temp_package.sha256
        try:
            os.link(temp_path, output, follow_symlinks=False)
        except FileExistsError as exc:
            raise RetargetError(
                f"output appeared during write; refusing overwrite: {output}"
            ) from exc
        temp_path.unlink()
        temp_path = None
        return evidence, output_sha256
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def cmd_analyze(args: argparse.Namespace) -> int:
    source = load_package(args.source)
    validation = validate_package(source.entries)
    reject_external_relationships(validation, "source")
    part = slide_part(source.entries, args.slide)
    reject_slide_media_relationships(source.entries, part, "source")
    root = slide_root(source.entries, part)
    timing = direct_timing(root)
    if timing is None:
        raise UnsupportedFeatureError("source slide has no p:timing")
    shape_ids = animatable_shape_ids(root)
    analysis = analyze_timing(timing, shape_ids)
    result = {
        "tool_version": VERSION,
        "command": "analyze",
        "status": "PASS",
        "source": str(source.path),
        "source_sha256": source.sha256,
        "source_slide_number": args.slide,
        "source_slide_part": part,
        "slide_size_emu": list(slide_size(source.entries)),
        "source_animatable_shape_count": len(shape_ids),
        "package_validation": validation,
        "timing_analysis": analysis,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_retarget(args: argparse.Namespace) -> int:
    source = load_package(args.source)
    target = load_package(args.target)
    output = ensure_new_output(source.path, target.path, args.output)
    source_validation = validate_package(source.entries)
    target_validation = validate_package(target.entries)
    reject_external_relationships(source_validation, "source")
    reject_external_relationships(target_validation, "target")
    ensure_compatible_slide_size(source, target)

    source_part = slide_part(source.entries, args.source_slide)
    target_part = slide_part(target.entries, args.target_slide)
    reject_slide_media_relationships(source.entries, source_part, "source")
    reject_slide_media_relationships(target.entries, target_part, "target")
    source_root = slide_root(source.entries, source_part)
    target_root = slide_root(target.entries, target_part)
    source_timing = direct_timing(source_root)
    if source_timing is None:
        raise UnsupportedFeatureError("source slide has no p:timing")
    if direct_timing(target_root) is not None:
        raise UnsupportedFeatureError("target slide already has p:timing")

    source_shape_ids = animatable_shape_ids(source_root)
    target_shape_ids = animatable_shape_ids(target_root)
    source_analysis = analyze_timing(source_timing, source_shape_ids)
    source_target_ids = set(source_analysis["spTgt_unique_ids"])
    mapping_plan = load_mapping(args.mapping)
    mapping = mapping_plan.mapping
    validate_mapping_context(
        mapping_plan,
        source,
        args.source_slide,
        source_root,
        target,
        args.target_slide,
        target_root,
    )
    validate_mapping(mapping, source_target_ids, target_shape_ids)

    timing_clone = copy.deepcopy(source_timing)
    remapped_sequence = remap_sp_targets(timing_clone, mapping)
    retargeted_timing_hash = normalized_timing_hash(timing_clone)
    if reverse_retargeted_hash(timing_clone, mapping) != source_analysis[
        "timing_normalized_c14n_sha256"
    ]:
        raise RetargetError("timing skeleton changed beyond explicit spTgt mapping")

    target_shape_ids_before = set(target_shape_ids)
    insert_timing(target_root, timing_clone)
    if animatable_shape_ids(target_root) != target_shape_ids_before:
        raise RetargetError("target shape ids changed while inserting timing")

    output_entries = dict(target.entries)
    output_entries[target_part] = xml_bytes(target_root)
    changed_parts = sorted(
        part
        for part in output_entries
        if output_entries.get(part) != target.entries.get(part)
    )
    if changed_parts != [target_part]:
        raise RetargetError(f"unexpected changed package parts: {changed_parts}")
    prewrite_validation = validate_package(output_entries)
    reject_external_relationships(prewrite_validation, "output")

    expected_source_hash = source.sha256
    expected_target_hash = target.sha256

    def verify_written(written: PackageData) -> dict[str, object]:
        written_validation = validate_package(written.entries)
        reject_external_relationships(written_validation, "written output")
        written_root = slide_root(written.entries, target_part)
        written_timing = direct_timing(written_root)
        if written_timing is None:
            raise RetargetError("written target slide has no p:timing")
        if normalized_timing_hash(written_timing) != retargeted_timing_hash:
            raise RetargetError("retargeted timing hash changed after package write")
        if reverse_retargeted_hash(written_timing, mapping) != source_analysis[
            "timing_normalized_c14n_sha256"
        ]:
            raise RetargetError("written timing skeleton is not donor-equivalent")
        written_shape_ids = animatable_shape_ids(written_root)
        if written_shape_ids != target_shape_ids_before:
            raise RetargetError("written target shape ids differ from original target")
        written_spids = [
            int(node.get("spid", "0"))
            for node in written_timing.xpath(".//p:spTgt", namespaces=NS)
        ]
        if written_spids != remapped_sequence:
            raise RetargetError("written spTgt sequence differs from planned mapping")
        unresolved = sorted(set(written_spids) - written_shape_ids)
        if unresolved:
            raise RetargetError(f"written spTgt ids do not resolve: {unresolved}")
        changed = sorted(
            part
            for part in written.entries
            if written.entries.get(part) != target.entries.get(part)
        )
        if changed != [target_part]:
            raise RetargetError(f"written package changed unexpected parts: {changed}")
        if sha256_file(source.path) != expected_source_hash:
            raise RetargetError("source PPTX changed during retargeting")
        if sha256_file(target.path) != expected_target_hash:
            raise RetargetError("target PPTX changed during retargeting")
        if sha256_file(mapping_plan.path) != mapping_plan.sha256:
            raise RetargetError("mapping sidecar changed during retargeting")
        return {
            "package_validation": written_validation,
            "changed_parts": changed,
            "written_spTgt_count": len(written_spids),
            "written_spTgt_unique_ids": sorted(set(written_spids)),
            "all_spTgt_resolved": True,
            "donor_skeleton_equivalent_after_reverse_mapping": True,
        }

    written_evidence, output_sha256 = write_verified_output(
        output_entries, list(target.order), output, verify_written
    )
    try:
        result = {
            "tool_version": VERSION,
            "command": "retarget",
            "status": "PASS",
            "source": str(source.path),
            "source_sha256": source.sha256,
            "source_slide_number": args.source_slide,
            "source_slide_part": source_part,
            "target": str(target.path),
            "target_sha256": target.sha256,
            "target_slide_number": args.target_slide,
            "target_slide_part": target_part,
            "mapping_file": str(mapping_plan.path),
            "mapping_file_sha256": mapping_plan.sha256,
            "mapping_schema": mapping_plan.schema,
            "shape_id_mapping": {
                str(key): value for key, value in sorted(mapping.items())
            },
            "semantic_order": mapping_plan.semantic_order,
            "source_timing_c14n_sha256": source_analysis[
                "timing_c14n_sha256"
            ],
            "source_timing_normalized_c14n_sha256": source_analysis[
                "timing_normalized_c14n_sha256"
            ],
            "retargeted_timing_normalized_c14n_sha256": retargeted_timing_hash,
            "spTgt_count": len(remapped_sequence),
            "spTgt_unique_source_ids": sorted(source_target_ids),
            "spTgt_unique_target_ids": sorted(set(remapped_sequence)),
            "output": str(output),
            "output_sha256": output_sha256,
            "validation_before": {
                "source": source_validation,
                "target": target_validation,
            },
            "validation_prewrite": prewrite_validation,
            "validation_written": written_evidence,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Copy and explicitly retarget a verified PowerPoint p:timing tree"
    )
    parser.add_argument("--version", action="version", version=VERSION)
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze_parser = subparsers.add_parser(
        "analyze", help="analyze whether a donor timing tree is supported"
    )
    analyze_parser.add_argument("--source", required=True, type=Path)
    analyze_parser.add_argument("--slide", required=True, type=int)
    analyze_parser.set_defaults(func=cmd_analyze)

    retarget_parser = subparsers.add_parser(
        "retarget", help="copy p:timing and retarget every p:spTgt"
    )
    retarget_parser.add_argument("--source", required=True, type=Path)
    retarget_parser.add_argument("--source-slide", required=True, type=int)
    retarget_parser.add_argument("--target", required=True, type=Path)
    retarget_parser.add_argument("--target-slide", required=True, type=int)
    retarget_parser.add_argument("--mapping", required=True, type=Path)
    retarget_parser.add_argument("--output", "--out", required=True, type=Path)
    retarget_parser.set_defaults(func=cmd_retarget)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (RetargetError, OSError, zipfile.BadZipFile) as exc:
        payload = {
            "tool_version": VERSION,
            "command": getattr(args, "command", None),
            "status": "FAIL_CLOSED",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
