#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree


P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"p": P_NS, "a": A_NS}


def parse_xml(xml_bytes: bytes) -> etree._Element:
    return etree.fromstring(
        xml_bytes,
        etree.XMLParser(remove_blank_text=False, resolve_entities=False),
    )


def shape_ids_by_name(slide_root: etree._Element) -> dict[str, str]:
    out: dict[str, str] = {}
    for node in slide_root.xpath(".//p:cNvPr[@id and @name]", namespaces=NS):
        out[node.get("name")] = node.get("id")
    return out


def build_visibility_set(set_id: int, target_id: str) -> str:
    return f"""
    <p:set>
      <p:cBhvr>
        <p:cTn id="{set_id}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>
        <p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl>
        <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>
      </p:cBhvr>
      <p:to><p:strVal val="visible"/></p:to>
    </p:set>
    """


def build_anim_num(anim_id: int, target_id: str, attr: str, start_expr: str, end_expr: str, duration: int) -> str:
    start_tag = f'<p:strVal val="{start_expr}"/>' if start_expr.startswith("#") else f'<p:fltVal val="{start_expr}"/>'
    end_tag = f'<p:strVal val="{end_expr}"/>' if end_expr.startswith("#") else f'<p:fltVal val="{end_expr}"/>'
    return f"""
    <p:anim calcmode="lin" valueType="num">
      <p:cBhvr>
        <p:cTn id="{anim_id}" dur="{duration}" fill="hold"/>
        <p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl>
        <p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst>
      </p:cBhvr>
      <p:tavLst>
        <p:tav tm="0"><p:val>{start_tag}</p:val></p:tav>
        <p:tav tm="100000"><p:val>{end_tag}</p:val></p:tav>
      </p:tavLst>
    </p:anim>
    """


def build_geometry_effect(
    *,
    outer_id: int,
    effect_id: int,
    target_id: str,
    node_type: str,
    anim_type: str,
    duration: int,
) -> tuple[str, int]:
    next_id = effect_id + 1
    set_xml = build_visibility_set(next_id, target_id)
    next_id += 1

    if anim_type == "growYDown":
        first = build_anim_num(next_id, target_id, "ppt_y", "#ppt_y-#ppt_h/2", "#ppt_y", duration)
        second = build_anim_num(next_id + 1, target_id, "ppt_h", "0", "#ppt_h", duration)
        next_id += 2
    elif anim_type == "growXRight":
        first = build_anim_num(next_id, target_id, "ppt_x", "#ppt_x-#ppt_w/2", "#ppt_x", duration)
        second = build_anim_num(next_id + 1, target_id, "ppt_w", "0", "#ppt_w", duration)
        next_id += 2
    elif anim_type == "growXLeft":
        first = build_anim_num(next_id, target_id, "ppt_x", "#ppt_x+#ppt_w/2", "#ppt_x", duration)
        second = build_anim_num(next_id + 1, target_id, "ppt_w", "0", "#ppt_w", duration)
        next_id += 2
    else:
        first = build_anim_num(next_id, target_id, "ppt_y", "#ppt_y+#ppt_h/2", "#ppt_y", duration)
        second = build_anim_num(next_id + 1, target_id, "ppt_h", "0", "#ppt_h", duration)
        next_id += 2

    xml = f"""
    <p:par>
      <p:cTn id="{outer_id}" fill="hold">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
        <p:childTnLst>
          <p:par>
            <p:cTn id="{effect_id}" presetID="53" presetClass="entr" presetSubtype="16" fill="hold" grpId="0" nodeType="{node_type}">
              <p:stCondLst><p:cond delay="0"/></p:stCondLst>
              <p:childTnLst>
                {set_xml}
                {first}
                {second}
              </p:childTnLst>
            </p:cTn>
          </p:par>
        </p:childTnLst>
      </p:cTn>
    </p:par>
    """
    return xml, next_id


def build_fade_effect(
    *,
    outer_id: int,
    effect_id: int,
    target_id: str,
    node_type: str,
    duration: int,
) -> tuple[str, int]:
    set_id = effect_id + 1
    fade_id = effect_id + 2
    xml = f"""
    <p:par>
      <p:cTn id="{outer_id}" fill="hold">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
        <p:childTnLst>
          <p:par>
            <p:cTn id="{effect_id}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="{node_type}">
              <p:stCondLst><p:cond delay="0"/></p:stCondLst>
              <p:childTnLst>
                {build_visibility_set(set_id, target_id)}
                <p:animEffect transition="in" filter="fade">
                  <p:cBhvr>
                    <p:cTn id="{fade_id}" dur="{duration}" fill="hold"/>
                    <p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl>
                  </p:cBhvr>
                </p:animEffect>
              </p:childTnLst>
            </p:cTn>
          </p:par>
        </p:childTnLst>
      </p:cTn>
    </p:par>
    """
    return xml, fade_id + 1


def build_timing(targets: list[dict[str, str]], id_map: dict[str, str]) -> etree._Element:
    effects: list[str] = []
    next_id = 4
    for idx, target in enumerate(targets):
        target_id = id_map[target["name"]]
        node_type = "clickEffect" if idx == 0 else "afterEffect"
        anim_type = target["type"]
        if anim_type.startswith("grow"):
            xml, next_id = build_geometry_effect(
                outer_id=next_id,
                effect_id=next_id + 1,
                target_id=target_id,
                node_type=node_type,
                anim_type=anim_type,
                duration=520,
            )
        else:
            xml, next_id = build_fade_effect(
                outer_id=next_id,
                effect_id=next_id + 1,
                target_id=target_id,
                node_type=node_type,
                duration=160,
            )
        effects.append(xml)

    builds = "\n".join(f'<p:bldP spid="{id_map[t["name"]]}" grpId="0" animBg="1"/>' for t in targets)
    xml = f"""
    <p:timing xmlns:p="{P_NS}" xmlns:a="{A_NS}">
      <p:tnLst>
        <p:par>
          <p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">
            <p:childTnLst>
              <p:seq concurrent="1" nextAc="seek">
                <p:cTn id="2" dur="indefinite" nodeType="mainSeq">
                  <p:childTnLst>
                    <p:par>
                      <p:cTn id="3" fill="hold">
                        <p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>
                        <p:childTnLst>
                          {''.join(effects)}
                        </p:childTnLst>
                      </p:cTn>
                    </p:par>
                  </p:childTnLst>
                  <p:prevCondLst>
                    <p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond>
                  </p:prevCondLst>
                  <p:nextCondLst>
                    <p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond>
                  </p:nextCondLst>
                </p:cTn>
              </p:seq>
            </p:childTnLst>
          </p:cTn>
        </p:par>
      </p:tnLst>
      <p:bldLst>
        {builds}
      </p:bldLst>
    </p:timing>
    """
    return etree.fromstring(xml.encode("utf-8"))


def update_slide(xml_bytes: bytes, slide_manifest: dict) -> tuple[bytes, dict]:
    targets = slide_manifest.get("animTargets") or []
    if slide_manifest.get("mode") == "echarts-video" or not targets:
        return xml_bytes, {
            "slide": slide_manifest["slide"],
            "chart": slide_manifest["chart"],
            "mode": slide_manifest.get("mode", "unknown"),
            "targetCount": 0,
            "clickEffects": 0,
            "afterEffects": 0,
            "buildItems": 0,
            "growYUp": 0,
            "growYDown": 0,
            "growXRight": 0,
            "growXLeft": 0,
        }

    root = parse_xml(xml_bytes)
    for existing in root.findall("p:timing", namespaces=NS):
        root.remove(existing)

    id_map = shape_ids_by_name(root)
    missing = [target["name"] for target in targets if target["name"] not in id_map]
    if missing:
        raise RuntimeError(f"slide {slide_manifest['slide']} missing targets: {missing[:5]}")

    timing = build_timing(targets, id_map)
    clr_map = root.find("p:clrMapOvr", namespaces=NS)
    if clr_map is not None:
        root.insert(root.index(clr_map) + 1, timing)
    else:
        root.append(timing)

    updated = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    text = updated.decode("utf-8")
    target_count = len(targets)
    return updated, {
        "slide": slide_manifest["slide"],
        "chart": slide_manifest["chart"],
        "mode": slide_manifest.get("mode", "unknown"),
        "targetCount": target_count,
        "clickEffects": len(re.findall(r'nodeType="clickEffect"', text)),
        "afterEffects": len(re.findall(r'nodeType="afterEffect"', text)),
        "buildItems": len(re.findall(r"<p:bldP\b", text)),
        "growYUp": len(re.findall(r"ppt_y\+#ppt_h/2", text)),
        "growYDown": len(re.findall(r"ppt_y-#ppt_h/2", text)),
        "growXRight": len(re.findall(r"ppt_x-#ppt_w/2", text)),
        "growXLeft": len(re.findall(r"ppt_x\+#ppt_w/2", text)),
    }


def rewrite_pptx(input_path: Path, output_path: Path, manifest_path: Path, report_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text("utf-8"))
    slide_manifests = {int(item["slide"]): item for item in manifest["slides"]}

    with zipfile.ZipFile(input_path, "r") as zin:
        infos = zin.infolist()
        payloads = {info.filename: zin.read(info.filename) for info in infos}

    report = {
        "input": str(input_path),
        "output": str(output_path),
        "slideCount": len(slide_manifests),
        "slides": [],
        "failures": [],
    }

    for slide_no, slide_manifest in slide_manifests.items():
        name = f"ppt/slides/slide{slide_no}.xml"
        payloads[name], slide_report = update_slide(payloads[name], slide_manifest)
        report["slides"].append(slide_report)
        if slide_report["mode"] == "echarts-video":
            continue
        if slide_report["clickEffects"] != 1:
            report["failures"].append(f"slide {slide_no}: expected 1 clickEffect")
        if slide_report["afterEffects"] != max(0, slide_report["targetCount"] - 1):
            report["failures"].append(f"slide {slide_no}: afterEffect count mismatch")
        if slide_report["buildItems"] != slide_report["targetCount"]:
            report["failures"].append(f"slide {slide_no}: bldP count mismatch")

    with zipfile.ZipFile(output_path, "w") as zout:
        for info in infos:
            new_info = zipfile.ZipInfo(info.filename, info.date_time)
            new_info.compress_type = info.compress_type
            new_info.comment = info.comment
            new_info.extra = info.extra
            new_info.internal_attr = info.internal_attr
            new_info.external_attr = info.external_attr
            new_info.create_system = info.create_system
            zout.writestr(new_info, payloads[info.filename])

    report["status"] = "pass" if not report["failures"] else "fail"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    if report["failures"]:
        raise RuntimeError("; ".join(report["failures"][:8]))


def main() -> None:
    if len(sys.argv) != 5:
        raise SystemExit("Usage: add-gallery-animations.py input.pptx output.pptx animation-manifest.json report.json")
    rewrite_pptx(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    print(sys.argv[2])
    print(sys.argv[4])


if __name__ == "__main__":
    main()
