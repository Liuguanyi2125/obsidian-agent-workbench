#!/usr/bin/env python3
"""Check that a financial model reproduces the client's own projection year by year.

FM-31（2026-10-25 用户反馈，SAV 海外仓可研）：客户自带财务测算时，计算期、年份和
逐年收入、成本、利润/现金流必须照搬客户，不得为迁就模板插入建设年、重新推算负荷
或改动增长率。本脚本读取对账清单（manifest），逐年比对客户工作簿与模型工作簿的
缓存值（两者都必须已在 Excel/WPS 中重算保存），差额超出容差即 FAIL，并在差额呈
整体平移时报告 YEAR_SHIFT_DETECTED。

Manifest（JSON，schema BEIMING_CLIENT_PROJECTION_RECON_V1）::

    {
      "schema": "BEIMING_CLIENT_PROJECTION_RECON_V1",
      "client_workbook": "新仓投资预测SAV.xlsx",
      "model_workbook": "SAV仓库可研财务模型_v1.xlsx",
      "client_years": 10,
      "unit_factor": 0.0001,          # 客户值 × unit_factor = 模型值（美元 → 万美元）
      "tolerance": 0.01,              # 模型单位下的绝对容差
      "model_period": {"sheet": "基础数据表", "cell": "C4"},   # 可选：计算期单元格
      "items": [
        {"name": "一件代发快递收入", "role": "revenue",
         "client": {"sheet": "收入及成本预测明细", "row": 4, "first_col": "D"},
         "model":  {"sheet": "7-运营收入及税金估算表", "row": 7, "first_col": "D"}}
      ]
    }

``items`` 必须至少覆盖 revenue、cost 和 profit_or_cashflow 三类 role。相对路径按
manifest 所在目录解析。结果 JSON 写到 stdout，可选 ``--output``。
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "BEIMING_CLIENT_PROJECTION_RECON_V1"
VALIDATOR = "validate_client_projection_reconciliation"
VERSION = "1.0.0"
REQUIRED_ROLES = ("revenue", "cost", "profit_or_cashflow")


def column_index(letters: str) -> int:
    index = 0
    for char in letters.strip().upper():
        index = index * 26 + ord(char) - 64
    return index


def read_row(workbook: Any, spec: dict[str, Any], years: int) -> list[Any]:
    sheet = workbook[spec["sheet"]]
    row = int(spec["row"])
    start = column_index(spec["first_col"])
    return [sheet.cell(row=row, column=start + offset).value for offset in range(years)]


def as_number(value: Any) -> float | None:
    if value is None or value == "":
        return 0.0
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def detect_shift(client: list[float], model: list[float], tolerance: float) -> int:
    """Return k>0 if model[y+k] reproduces client[y] for every comparable year (a year shift)."""
    for shift in (1, 2, 3):
        pairs = [(client[y], model[y + shift]) for y in range(len(client)) if y + shift < len(model)]
        if len(pairs) >= 3 and all(abs(c - m) <= tolerance for c, m in pairs) and any(abs(c) > tolerance for c, _ in pairs):
            return shift
    return 0


def validate(manifest: dict[str, Any], base: Path) -> dict[str, Any]:
    import openpyxl

    issues: list[dict[str, Any]] = []
    if manifest.get("schema") != SCHEMA:
        issues.append({"code": "SCHEMA_MISMATCH", "expected": SCHEMA, "actual": manifest.get("schema")})
    years = int(manifest.get("client_years") or 0)
    if years < 1:
        issues.append({"code": "CLIENT_YEARS_MISSING"})
    factor = float(manifest.get("unit_factor", 1.0))
    tolerance = float(manifest.get("tolerance", 0.01))
    items = manifest.get("items") or []
    roles = {item.get("role") for item in items}
    for role in REQUIRED_ROLES:
        if role not in roles:
            issues.append({"code": "REQUIRED_ROLE_MISSING", "role": role})

    def resolve(name: str) -> Path:
        path = Path(name).expanduser()
        return path if path.is_absolute() else (base / path)

    client_path, model_path = resolve(manifest.get("client_workbook", "")), resolve(manifest.get("model_workbook", ""))
    for label, path in (("client_workbook", client_path), ("model_workbook", model_path)):
        if not path.is_file():
            issues.append({"code": "WORKBOOK_MISSING", "which": label, "path": str(path)})
    item_results: list[dict[str, Any]] = []
    if years >= 1 and client_path.is_file() and model_path.is_file():
        client_wb = openpyxl.load_workbook(client_path, data_only=True)
        model_wb = openpyxl.load_workbook(model_path, data_only=True)
        model_formulas = openpyxl.load_workbook(model_path, data_only=False)
        period = manifest.get("model_period")
        if period:
            value = as_number(model_wb[period["sheet"]][period["cell"]].value)
            if value is None or int(round(value)) != years:
                issues.append({"code": "CALCULATION_PERIOD_MISMATCH", "client_years": years,
                               "model_period": model_wb[period["sheet"]][period["cell"]].value,
                               "cell": f'{period["sheet"]}!{period["cell"]}'})
        for item in items:
            raw_client = read_row(client_wb, item["client"], years)
            raw_model = read_row(model_wb, item["model"], years + 3)
            client = [as_number(v) for v in raw_client]
            model = [as_number(v) for v in raw_model]
            if any(v is None for v in client + model):
                issues.append({"code": "NON_NUMERIC_CELL", "item": item.get("name")})
                continue
            # 对账的是驱动 FIRR/FNPV 的计算表：照抄客户数字的常数行永远对得上，不能作为证明。
            raw_formulas = read_row(model_formulas, item["model"], years)
            pasted = [y + 1 for y, v in enumerate(raw_formulas)
                      if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) > tolerance]
            if pasted:
                issues.append({"code": "MODEL_ROW_NOT_FORMULA", "item": item.get("name"), "years": pasted[:10],
                               "hint": "model 必须指向由公式计算、驱动评价指标的计算表行，不能是粘贴的客户常数"})
            scaled = [c * factor for c in client]
            if all(abs(m) <= tolerance for m in model[:years]) and any(abs(c) > tolerance for c in scaled):
                issues.append({"code": "MODEL_ROW_EMPTY_OR_UNCACHED", "item": item.get("name"),
                               "hint": "模型未在 Excel/WPS 重算保存，或映射行错误"})
            diffs = []
            for year in range(years):
                delta = model[year] - scaled[year]
                if abs(delta) > tolerance:
                    diffs.append({"year": year + 1, "client": round(scaled[year], 4),
                                  "model": round(model[year], 4), "diff": round(delta, 4)})
            shift = detect_shift(scaled, model, tolerance) if diffs else 0
            if diffs:
                issue = {"code": "YEAR_VALUE_MISMATCH", "item": item.get("name"), "mismatched_years": len(diffs),
                         "first_mismatches": diffs[:5]}
                if shift:
                    issue["diagnosis"] = f"YEAR_SHIFT_DETECTED：模型第{1 + shift}年起才对应客户第1年，疑似插入了{shift}年建设期"
                issues.append(issue)
            item_results.append({"name": item.get("name"), "role": item.get("role"),
                                 "status": "PASS" if not diffs else "FAIL", "mismatched_years": len(diffs)})
    return {
        "validator": VALIDATOR,
        "version": VERSION,
        "rule": "FM-31",
        "status": "FAIL" if issues else "PASS",
        "client_years": years,
        "unit_factor": factor,
        "tolerance": tolerance,
        "items": item_results,
        "issues": issues,
        "note": "PASS 只证明清单内各行逐年与客户一致；清单必须覆盖客户测算的全部收入、成本、利润和现金流行。",
    }


def self_test() -> dict[str, Any]:
    import openpyxl

    def book(path: Path, sheet: str, rows: dict[int, list[float]], as_formulas: bool = False) -> None:
        """Model fixtures store formulas plus a cached value (as Excel would after recalculation)."""
        workbook = openpyxl.Workbook()
        ws = workbook.active
        ws.title = sheet
        for row, values in rows.items():
            for offset, value in enumerate(values):
                ws.cell(row=row, column=4 + offset, value=f"={value}" if as_formulas else value)
        workbook.save(path)
        if as_formulas:  # inject cached values the way a recalculated save would
            import re, zipfile
            src = zipfile.ZipFile(path)
            parts = {name: src.read(name) for name in src.namelist()}
            src.close()
            sheet_xml = parts["xl/worksheets/sheet1.xml"].decode()
            sheet_xml = re.sub(r"<f>=?([^<]*)</f>(<v>[^<]*</v>)?", lambda m: f"<f>{m.group(1)}</f><v>{m.group(1)}</v>", sheet_xml)
            parts["xl/worksheets/sheet1.xml"] = sheet_xml.encode()
            with zipfile.ZipFile(path, "w") as dst:
                for name, data in parts.items():
                    dst.writestr(name, data)

    client_rev = [20736000, 29030400, 29030400]
    client_cost = [18247680, 25546752, 25546752]
    client_profit = [1289746.78, 2400679.91, 1888318.54]
    outcomes: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        book(base / "client.xlsx", "客户", {4: client_rev, 5: client_cost, 6: client_profit})
        exact = {r: [v / 10000 for v in vals] for r, vals in {7: client_rev, 8: client_cost, 9: client_profit}.items()}
        shifted = {r: [0.0] + vals for r, vals in exact.items()}
        rederived = dict(exact)
        rederived[7] = [2177.28, 2903.04, 2903.04]
        for name, rows, formulas in (("exact", exact, True), ("shifted", shifted, True),
                                     ("rederived", rederived, True), ("pasted", exact, False)):
            book(base / f"{name}.xlsx", "模型", rows, as_formulas=formulas)
            manifest = {
                "schema": SCHEMA, "client_workbook": "client.xlsx", "model_workbook": f"{name}.xlsx",
                "client_years": 3, "unit_factor": 0.0001, "tolerance": 0.01,
                "items": [
                    {"name": "收入", "role": "revenue", "client": {"sheet": "客户", "row": 4, "first_col": "D"},
                     "model": {"sheet": "模型", "row": 7, "first_col": "D"}},
                    {"name": "成本", "role": "cost", "client": {"sheet": "客户", "row": 5, "first_col": "D"},
                     "model": {"sheet": "模型", "row": 8, "first_col": "D"}},
                    {"name": "利润", "role": "profit_or_cashflow", "client": {"sheet": "客户", "row": 6, "first_col": "D"},
                     "model": {"sheet": "模型", "row": 9, "first_col": "D"}},
                ],
            }
            outcomes[name] = validate(manifest, base)
        missing_role = dict(manifest, items=manifest["items"][:1])
        outcomes["missing_role"] = validate(missing_role, base)
    failures = []
    if outcomes["exact"]["status"] != "PASS":
        failures.append("exact reproduction must PASS")
    if outcomes["shifted"]["status"] != "FAIL" or not any("YEAR_SHIFT_DETECTED" in str(i.get("diagnosis", ""))
                                                         for i in outcomes["shifted"]["issues"]):
        failures.append("inserted construction year must FAIL with YEAR_SHIFT_DETECTED")
    if outcomes["rederived"]["status"] != "FAIL":
        failures.append("re-derived first-year revenue (2177.28 vs 2073.60) must FAIL")
    if not any(i["code"] == "MODEL_ROW_NOT_FORMULA" for i in outcomes["pasted"]["issues"]):
        failures.append("model rows pasted as client constants must FAIL with MODEL_ROW_NOT_FORMULA")
    if not any(i["code"] == "REQUIRED_ROLE_MISSING" for i in outcomes["missing_role"]["issues"]):
        failures.append("manifest without cost/profit rows must FAIL")
    if failures:
        raise AssertionError("; ".join(failures))
    return {"self_test": "PASS", "cases": {k: v["status"] for k, v in outcomes.items()}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("manifest", nargs="?", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        print(json.dumps(self_test(), ensure_ascii=False, indent=2))
        return 0
    if args.manifest is None:
        parser.error("manifest is required unless --self-test")
    manifest_path = args.manifest.expanduser().resolve()
    report = validate(json.loads(manifest_path.read_text(encoding="utf-8")), manifest_path.parent)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
