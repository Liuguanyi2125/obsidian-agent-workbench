from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from lxml import etree


P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

NS = {"p": P_NS, "a": A_NS, "c": C_NS, "r": R_NS}
EMU_PER_INCH = 914400


def qn(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def emu(inches: float) -> int:
    return round(inches * EMU_PER_INCH)


def parse_xml(xml_bytes: bytes) -> etree._Element:
    return etree.fromstring(
        xml_bytes,
        etree.XMLParser(remove_blank_text=False, resolve_entities=False),
    )


def chart_frame(
    slide_root: etree._Element,
    chart_number: int,
) -> tuple[etree._Element, str, tuple[int, int, int, int]]:
    frames = slide_root.xpath(
        ".//p:graphicFrame[a:graphic/a:graphicData/c:chart]",
        namespaces=NS,
    )
    if len(frames) < chart_number:
        raise RuntimeError(f"Expected chart #{chart_number}, found {len(frames)}")

    frame = frames[chart_number - 1]
    rel_id = frame.xpath("string(.//c:chart/@r:id)", namespaces=NS)
    xfrm = frame.find("p:xfrm", namespaces=NS)
    off = xfrm.find("a:off", namespaces=NS)
    ext = xfrm.find("a:ext", namespaces=NS)
    return (
        frame,
        rel_id,
        (
            int(off.get("x")),
            int(off.get("y")),
            int(ext.get("cx")),
            int(ext.get("cy")),
        ),
    )


def chart_path_for_rel(pptx: zipfile.ZipFile, slide_index: int, rel_id: str) -> str:
    rels_name = f"ppt/slides/_rels/slide{slide_index}.xml.rels"
    rels = parse_xml(pptx.read(rels_name))
    rel = rels.xpath(f'.//*[local-name()="Relationship"][@Id="{rel_id}"]')
    if not rel:
        raise RuntimeError(f"Cannot find chart relationship {rel_id} in {rels_name}")
    target = rel[0].get("Target")
    if target.startswith("../"):
        return "ppt/" + target[3:]
    if target.startswith("/"):
        return target.lstrip("/")
    return f"ppt/slides/{target}"


def first_series_data(chart_root: etree._Element) -> tuple[list[str], list[float]]:
    cats = [
        node.text or ""
        for node in chart_root.xpath(
            ".//c:barChart/c:ser[1]/c:cat//c:pt/c:v",
            namespaces=NS,
        )
    ]
    vals = [
        float(node.text)
        for node in chart_root.xpath(
            ".//c:barChart/c:ser[1]/c:val//c:pt/c:v",
            namespaces=NS,
        )
    ]
    if not vals:
        raise RuntimeError("No values found in first barChart series")
    if cats and len(cats) != len(vals):
        raise RuntimeError("Category/value count mismatch")
    return cats, vals


def hide_chart_bars_and_labels(chart_root: etree._Element) -> None:
    for ser in chart_root.xpath(".//c:barChart/c:ser", namespaces=NS):
        sp_pr = ser.find("c:spPr", namespaces=NS)
        if sp_pr is None:
            sp_pr = etree.SubElement(ser, qn(C_NS, "spPr"))
        sp_pr.clear()
        etree.SubElement(sp_pr, qn(A_NS, "noFill"))
        ln = etree.SubElement(sp_pr, qn(A_NS, "ln"))
        etree.SubElement(ln, qn(A_NS, "noFill"))
        etree.SubElement(sp_pr, qn(A_NS, "effectLst"))

    for show_val in chart_root.xpath(".//c:dLbls/c:showVal", namespaces=NS):
        show_val.set("val", "0")


def next_shape_id(slide_root: etree._Element) -> int:
    ids = [
        int(node.get("id"))
        for node in slide_root.xpath(".//p:cNvPr[@id]", namespaces=NS)
        if node.get("id", "").isdigit()
    ]
    return max(ids, default=1) + 1


def remove_existing_overlay(slide_root: etree._Element) -> None:
    sp_tree = slide_root.find(".//p:spTree", namespaces=NS)
    for node in list(sp_tree):
        c_nv_pr = node.find(".//p:cNvPr", namespaces=NS)
        name = c_nv_pr.get("name") if c_nv_pr is not None else ""
        if name.startswith("Animated Chart "):
            sp_tree.remove(node)

    for timing in slide_root.findall("p:timing", namespaces=NS):
        slide_root.remove(timing)


def make_bar_shape(shape_id: int, name: str, x: int, y: int, w: int, h: int, color: str) -> etree._Element:
    xml = f"""
    <p:sp xmlns:p="{P_NS}" xmlns:a="{A_NS}">
      <p:nvSpPr><p:cNvPr id="{shape_id}" name="{name}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
      <p:spPr>
        <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
        <a:ln><a:noFill/></a:ln>
      </p:spPr>
    </p:sp>
    """
    return etree.fromstring(xml.encode("utf-8"))


def make_label_shape(shape_id: int, name: str, value: float, x: int, y: int, w: int, h: int, color: str) -> etree._Element:
    text = str(int(value)) if float(value).is_integer() else f"{value:g}"
    xml = f"""
    <p:sp xmlns:p="{P_NS}" xmlns:a="{A_NS}">
      <p:nvSpPr><p:cNvPr id="{shape_id}" name="{name}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
      <p:spPr>
        <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        <a:noFill/><a:ln><a:noFill/></a:ln>
      </p:spPr>
      <p:txBody>
        <a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/>
        <a:lstStyle/>
        <a:p>
          <a:pPr algn="ctr"><a:buNone/></a:pPr>
          <a:r>
            <a:rPr lang="en-US" sz="1200" b="1" dirty="0">
              <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
            </a:rPr>
            <a:t>{text}</a:t>
          </a:r>
        </a:p>
      </p:txBody>
    </p:sp>
    """
    return etree.fromstring(xml.encode("utf-8"))


def overlay_geometry(
    frame_box: tuple[int, int, int, int],
    values: list[float],
    *,
    plot_left_in: float,
    plot_right_in: float,
    plot_top_in: float,
    plot_bottom_in: float,
    max_axis_value: float | None,
) -> list[tuple[int, int, int, int]]:
    x, y, w, h = frame_box
    max_val = max_axis_value or max(100.0, max(values))
    plot_left = x + emu(plot_left_in)
    plot_right = x + w - emu(plot_right_in)
    plot_top = y + emu(plot_top_in)
    plot_bottom = y + h - emu(plot_bottom_in)
    plot_width = plot_right - plot_left
    plot_height = plot_bottom - plot_top
    gap_width = 1.5
    bar_width = round(plot_width / (len(values) * (1 + gap_width)))
    pitch = round(plot_width / len(values))

    boxes = []
    for idx, value in enumerate(values):
        center_x = plot_left + round((idx + 0.5) * pitch)
        bar_h = round(plot_height * value / max_val)
        bar_x = center_x - bar_width // 2
        bar_y = plot_bottom - bar_h
        boxes.append((bar_x, bar_y, bar_width, bar_h))
    return boxes


def build_bar_grow_par(ids: tuple[int, int, int, int, int], target_id: int, node_type: str, duration: int) -> str:
    outer_id, effect_id, set_id, y_anim_id, h_anim_id = ids
    return f"""
    <p:par><p:cTn id="{outer_id}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
      <p:par><p:cTn id="{effect_id}" presetID="53" presetClass="entr" presetSubtype="16" fill="hold" grpId="0" nodeType="{node_type}">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
          <p:set><p:cBhvr><p:cTn id="{set_id}" dur="1" fill="hold"/><p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>
          <p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{y_anim_id}" dur="{duration}" fill="hold"/><p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl><p:attrNameLst><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="#ppt_y+#ppt_h/2"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_y"/></p:val></p:tav></p:tavLst></p:anim>
          <p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{h_anim_id}" dur="{duration}" fill="hold"/><p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl><p:attrNameLst><p:attrName>ppt_h</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:fltVal val="0"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_h"/></p:val></p:tav></p:tavLst></p:anim>
        </p:childTnLst></p:cTn></p:par>
    </p:childTnLst></p:cTn></p:par>
    """


def build_label_fade_par(ids: tuple[int, int, int, int], target_id: int, duration: int) -> str:
    outer_id, effect_id, set_id, fade_id = ids
    return f"""
    <p:par><p:cTn id="{outer_id}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
      <p:par><p:cTn id="{effect_id}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="afterEffect">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
          <p:set><p:cBhvr><p:cTn id="{set_id}" dur="1" fill="hold"/><p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>
          <p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{fade_id}" dur="{duration}"/><p:tgtEl><p:spTgt spid="{target_id}"/></p:tgtEl></p:cBhvr></p:animEffect>
        </p:childTnLst></p:cTn></p:par>
    </p:childTnLst></p:cTn></p:par>
    """


def build_timing(bar_ids: list[int], label_ids: list[int], bar_duration: int, label_duration: int) -> etree._Element:
    effects = []
    next_id = 4
    first = True
    for bar_id, label_id in zip(bar_ids, label_ids):
        effects.append(build_bar_grow_par(tuple(range(next_id, next_id + 5)), bar_id, "clickEffect" if first else "afterEffect", bar_duration))
        next_id += 5
        effects.append(build_label_fade_par(tuple(range(next_id, next_id + 4)), label_id, label_duration))
        next_id += 4
        first = False

    builds = "\n".join(f'<p:bldP spid="{sid}" grpId="0" animBg="1"/>' for pair in zip(bar_ids, label_ids) for sid in pair)
    xml = f"""
    <p:timing xmlns:p="{P_NS}" xmlns:a="{A_NS}">
      <p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
        <p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>
          <p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>{''.join(effects)}</p:childTnLst></p:cTn></p:par>
        </p:childTnLst><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:cTn></p:seq>
      </p:childTnLst></p:cTn></p:par></p:tnLst>
      <p:bldLst>{builds}</p:bldLst>
    </p:timing>
    """
    return etree.fromstring(xml.encode("utf-8"))


def update_parts(slide_xml: bytes, chart_xml: bytes, args: argparse.Namespace, chart_number: int) -> tuple[bytes, bytes]:
    slide_root = parse_xml(slide_xml)
    chart_root = parse_xml(chart_xml)
    remove_existing_overlay(slide_root)
    hide_chart_bars_and_labels(chart_root)

    chart_frame_node, _, frame_box = chart_frame(slide_root, chart_number)
    _, values = first_series_data(chart_root)
    boxes = overlay_geometry(
        frame_box,
        values,
        plot_left_in=args.plot_left,
        plot_right_in=args.plot_right,
        plot_top_in=args.plot_top,
        plot_bottom_in=args.plot_bottom,
        max_axis_value=args.max_axis_value,
    )

    sp_tree = slide_root.find(".//p:spTree", namespaces=NS)
    insert_at = list(sp_tree).index(chart_frame_node) + 1
    next_id = next_shape_id(slide_root)
    bar_ids: list[int] = []
    label_ids: list[int] = []
    new_shapes: list[etree._Element] = []
    label_w = emu(args.label_width)
    label_h = emu(args.label_height)

    for idx, (value, (x, y, w, h)) in enumerate(zip(values, boxes), start=1):
        bar_id, label_id = next_id, next_id + 1
        next_id += 2
        bar_ids.append(bar_id)
        label_ids.append(label_id)
        new_shapes.append(make_bar_shape(bar_id, f"Animated Chart Bar {idx}", x, y, w, h, args.bar_color))
        new_shapes.append(
            make_label_shape(
                label_id,
                f"Animated Chart Label {idx}",
                value,
                x + w // 2 - label_w // 2,
                y - emu(args.label_gap),
                label_w,
                label_h,
                args.label_color,
            )
        )

    for offset, shape in enumerate(new_shapes):
        sp_tree.insert(insert_at + offset, shape)

    timing = build_timing(bar_ids, label_ids, args.bar_duration, args.label_duration)
    clr_map = slide_root.find("p:clrMapOvr", namespaces=NS)
    if clr_map is not None:
        slide_root.insert(slide_root.index(clr_map) + 1, timing)
    else:
        slide_root.append(timing)

    return (
        etree.tostring(slide_root, xml_declaration=True, encoding="UTF-8", standalone=True),
        etree.tostring(chart_root, xml_declaration=True, encoding="UTF-8", standalone=True),
    )


def rewrite_pptx(input_path: Path, output_path: Path, args: argparse.Namespace) -> None:
    slide_name = f"ppt/slides/slide{args.slide}.xml"
    with zipfile.ZipFile(input_path, "r") as zin:
        infos = zin.infolist()
        payloads = {info.filename: zin.read(info.filename) for info in infos}
        slide_root = parse_xml(payloads[slide_name])
        _, rel_id, _ = chart_frame(slide_root, args.chart)
        chart_name = chart_path_for_rel(zin, args.slide, rel_id)

    payloads[slide_name], payloads[chart_name] = update_parts(payloads[slide_name], payloads[chart_name], args, args.chart)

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Add sequential bottom-up bar growth animation to a simple PPTX bar chart.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--slide", type=int, default=3)
    parser.add_argument("--chart", type=int, default=1)
    parser.add_argument("--bar-color", default="6D4A7A")
    parser.add_argument("--label-color", default="1D1A1F")
    parser.add_argument("--bar-duration", type=int, default=620)
    parser.add_argument("--label-duration", type=int, default=140)
    parser.add_argument("--plot-left", type=float, default=0.62)
    parser.add_argument("--plot-right", type=float, default=0.28)
    parser.add_argument("--plot-top", type=float, default=0.30)
    parser.add_argument("--plot-bottom", type=float, default=0.49)
    parser.add_argument("--label-width", type=float, default=0.55)
    parser.add_argument("--label-height", type=float, default=0.20)
    parser.add_argument("--label-gap", type=float, default=0.24)
    parser.add_argument("--max-axis-value", type=float)
    args = parser.parse_args()
    rewrite_pptx(args.input, args.output, args)
    print(args.output)


if __name__ == "__main__":
    main()
