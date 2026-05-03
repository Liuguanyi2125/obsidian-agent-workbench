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


def build_effect(
    *,
    outer_id: int,
    effect_id: int,
    target_id: str,
    node_type: str,
    anim_type: str,
    duration: int,
) -> tuple[str, int]:
    set_id = effect_id + 1
    anim_id = effect_id + 2
    if anim_type == "maskRevealXRight":
        x_anim_id = effect_id + 2
        w_anim_id = effect_id + 3
        xml = f"""
    <p:par>
      <p:cTn id="{outer_id}" fill="hold">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
        <p:childTnLst>
          <p:par>
            <p:cTn id="{effect_id}" presetID="53" presetClass="entr" presetSubtype="16" fill="hold" grpId="0" nodeType="{node_type}">
              <p:stCondLst><p:cond delay="0"/></p:stCondLst>
              <p:childTnLst>
                {build_visibility_set(set_id, target_id)}
                <p:anim calcmode="lin" valueType="num">
                  <p:cBhvr>
                    <p:cTn id="{x_anim_id}" dur="{duration}" fill="hold"/>
                    <p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl>
                    <p:attrNameLst><p:attrName>ppt_x</p:attrName></p:attrNameLst>
                  </p:cBhvr>
                  <p:tavLst>
                    <p:tav tm="0"><p:val><p:strVal val="#ppt_x"/></p:val></p:tav>
                    <p:tav tm="100000"><p:val><p:strVal val="#ppt_x+#ppt_w"/></p:val></p:tav>
                  </p:tavLst>
                </p:anim>
                <p:anim calcmode="lin" valueType="num">
                  <p:cBhvr>
                    <p:cTn id="{w_anim_id}" dur="{duration}" fill="hold"/>
                    <p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl>
                    <p:attrNameLst><p:attrName>ppt_w</p:attrName></p:attrNameLst>
                  </p:cBhvr>
                  <p:tavLst>
                    <p:tav tm="0"><p:val><p:strVal val="#ppt_w"/></p:val></p:tav>
                    <p:tav tm="100000"><p:val><p:fltVal val="0"/></p:val></p:tav>
                  </p:tavLst>
                </p:anim>
              </p:childTnLst>
            </p:cTn>
          </p:par>
        </p:childTnLst>
      </p:cTn>
    </p:par>
        """
        return xml, w_anim_id + 1
    if anim_type == "wipeXRight":
        preset_id = "5"
        preset_subtype = "8"
        filter_xml = '<p:animEffect transition="in" filter="wipe(r)">'
    else:
        preset_id = "10"
        preset_subtype = "0"
        filter_xml = '<p:animEffect transition="in" filter="fade">'

    xml = f"""
    <p:par>
      <p:cTn id="{outer_id}" fill="hold">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
        <p:childTnLst>
          <p:par>
            <p:cTn id="{effect_id}" presetID="{preset_id}" presetClass="entr" presetSubtype="{preset_subtype}" fill="hold" grpId="0" nodeType="{node_type}">
              <p:stCondLst><p:cond delay="0"/></p:stCondLst>
              <p:childTnLst>
                {build_visibility_set(set_id, target_id)}
                {filter_xml}
                  <p:cBhvr>
                    <p:cTn id="{anim_id}" dur="{duration}" fill="hold"/>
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
    return xml, anim_id + 1


def build_timing(targets: list[dict[str, str]], id_map: dict[str, str]) -> etree._Element:
    effects: list[str] = []
    next_id = 4
    for idx, target in enumerate(targets):
        target_id = id_map[target["name"]]
        node_type = "clickEffect" if idx == 0 else "afterEffect"
        if target["type"] == "wipeXRight":
            duration = 720
        elif target["type"] == "maskRevealXRight":
            duration = 300
        else:
            duration = 140
        xml, next_id = build_effect(
            outer_id=next_id,
            effect_id=next_id + 1,
            target_id=target_id,
            node_type=node_type,
            anim_type=target["type"],
            duration=duration,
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
    root = parse_xml(xml_bytes)
    for existing in root.findall("p:timing", namespaces=NS):
        root.remove(existing)

    id_map = shape_ids_by_name(root)
    missing = [target["name"] for target in targets if target["name"] not in id_map]
    if missing:
        raise RuntimeError(f"slide {slide_manifest['slide']} missing targets: {missing[:8]}")

    timing = build_timing(targets, id_map)
    clr_map = root.find("p:clrMapOvr", namespaces=NS)
    if clr_map is not None:
        root.insert(root.index(clr_map) + 1, timing)
    else:
        root.append(timing)

    updated = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    text = updated.decode("utf-8")
    return updated, {
        "slide": slide_manifest["slide"],
        "chart": slide_manifest["chart"],
        "targetCount": len(targets),
        "clickEffects": len(re.findall(r'nodeType="clickEffect"', text)),
        "afterEffects": len(re.findall(r'nodeType="afterEffect"', text)),
        "buildItems": len(re.findall(r"<p:bldP\b", text)),
        "wipeXRight": len(re.findall(r'filter="wipe\(r\)"', text)),
        "fade": len(re.findall(r'filter="fade"', text)),
        "maskRevealXRight": len(re.findall(r"ppt_x\+#ppt_w", text)),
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
        raise SystemExit("Usage: apply-editable-chart-animations.py input.pptx output.pptx animation-manifest.json report.json")
    rewrite_pptx(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    print(sys.argv[2])
    print(sys.argv[4])


if __name__ == "__main__":
    main()
