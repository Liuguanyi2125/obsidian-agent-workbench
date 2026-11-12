#!/usr/bin/env python3
"""Build the designated feasibility financial template v2 from v1.

Keeps the 20 sheet names and their order, keeps the input lists (project
overview, raw materials, investment items), and rebuilds the calculation
sheets on one year grid (years 1..20 in columns D..W, column C = total) so that
the balance sheet balances without any plug.
"""
import sys
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.chart import LineChart, Reference, ScatterChart, Series
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SRC, DST = Path(sys.argv[1]), Path(sys.argv[2])
N = 20
FIRST = 4                      # column D = year 1
LAST_L = get_column_letter(FIRST + N - 1)   # W
HDR = 3                        # header row on every period sheet

wb = openpyxl.load_workbook(SRC)

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEAD_FILL = PatternFill('solid', fgColor='D9D9D9')
INPUT_FILL = PatternFill('solid', fgColor='FFF2CC')
CHECK_FILL = PatternFill('solid', fgColor='E2EFDA')
THIN = Side(style='thin', color='999999')
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NUM = '#,##0.00;[Red]-#,##0.00'
PCT = '0.00%'


def L(y):
    return get_column_letter(FIRST + y - 1)


def fresh(name):
    idx = wb.sheetnames.index(name)
    del wb[name]
    ws = wb.create_sheet(name, idx)
    return ws


def title(ws, text, unit='单位：万元'):
    ws['A1'] = text
    ws['A1'].font = TITLE
    ws['C2'] = unit


def header(ws, first='序号', second='项目', total='合计'):
    ws.cell(HDR, 1, first)
    ws.cell(HDR, 2, second)
    ws.cell(HDR, 3, total)
    for y in range(1, N + 1):
        ws.cell(HDR, FIRST + y - 1, y)
    for c in range(1, FIRST + N):
        cell = ws.cell(HDR, c)
        cell.font = BOLD
        cell.fill = HEAD_FILL
        cell.border = BOX
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    ws.column_dimensions['A'].width = 7
    ws.column_dimensions['B'].width = 30
    ws.column_dimensions['C'].width = 13
    for y in range(1, N + 1):
        ws.column_dimensions[L(y)].width = 11
    ws.freeze_panes = 'D4'


class Grid:
    """Writes one row per call on a period sheet and remembers row numbers by key."""

    def __init__(self, ws, start=HDR + 1):
        self.ws, self.r, self.rows = ws, start, {}

    def row(self, key, seq, label, fn, total='sum', fmt=NUM, bold=False):
        ws, r = self.ws, self.r
        ws.cell(r, 1, seq)
        ws.cell(r, 2, label)
        for y in range(1, N + 1):
            prev = L(y - 1) if y > 1 else None
            c = ws.cell(r, FIRST + y - 1, fn(y, L(y), prev))
            c.number_format = fmt
            c.border = BOX
        if total == 'sum':
            ws.cell(r, 3, f'=SUM(D{r}:{LAST_L}{r})').number_format = fmt
        ws.cell(r, 3).border = BOX
        for c in (1, 2):
            ws.cell(r, c).border = BOX
        if bold:
            for c in range(1, FIRST + N):
                ws.cell(r, c).font = BOLD
        self.rows[key] = r
        self.r += 1
        return r

    def note(self, text):
        self.ws.cell(self.r, 2, text).font = Font(italic=True, color='666666')
        self.r += 1

    def skip(self, n=1):
        self.r += n

    def __getitem__(self, key):
        return self.rows[key]


# ------------------------------------------------------------------ 基础数据表
ws = fresh('基础数据表')
ws['A1'], ws['B1'], ws['C1'], ws['D1'], ws['E1'], ws['F1'], ws['G1'] = (
    '序号', '参数名称', '取值', '单位', '依据与说明', '来源层级', '基准日/确认人')
for c in range(1, 8):
    ws.cell(1, c).font = BOLD
    ws.cell(1, c).fill = HEAD_FILL
ws.column_dimensions['B'].width = 34
ws.column_dimensions['C'].width = 12
ws.column_dimensions['E'].width = 60
ws.column_dimensions['F'].width = 12
ws.column_dimensions['G'].width = 16

P = {}
PARAMS = [
    ('一、计算期与评价基准', None),
    ('build', '建设期', 2, '年', '支持 1—3 年；建设投资分年比例见下方'),
    ('op', '运营期', 10, '年', '建设期 + 运营期 ≤ 20 年'),
    ('calc', '计算期', '=C3+C4', '年', '建设期 + 运营期'),
    ('timing', '现金流时点约定', '年末', '', '各年现金流按年末发生，第 1 年折现 1 期：FNPV = NPV(ic, 第1年…第n年)'),
    ('ic_post', '基准收益率（所得税后）', 0.08, '', '行业参数或设定值，注明出处'),
    ('ic_pre', '基准收益率（所得税前）', 0.08, '', '与税前指标比较'),
    ('ic_eq', '资本金基准收益率', 0.08, '', '投资者最低期望收益率'),
    ('payback_ref', '基准投资回收期', 6, '年', '行业基准或投资方要求'),
    ('tol', '计算容差', 0.0001, '万元', '小于该值的利息、本息视为零，避免浮点误差'),
    ('icr_ref', '利息备付率参考值', 2, '倍', '参考值，以行业参数、贷款合同为准'),
    ('dscr_ref', '偿债备付率参考值', 1.3, '倍', '参考值，以行业参数、贷款合同为准'),
    ('二、税费', None),
    ('vat_out', '产品增值税率', 0.13, '', '按产品适用税率'),
    ('vat_in', '原材料燃料动力进项税率', 0.13, '', '按取得的专用发票'),
    ('vat_build', '建筑安装工程增值税率', 0.09, '', ''),
    ('vat_eqp', '设备购置增值税率', 0.13, '', ''),
    ('fa_vat_flag', '固定资产进项税可抵扣（1是 0否）', 1, '', '按基准日现行政策和纳税人资格'),
    ('cit', '城市维护建设税率', 0.07, '', '纳税人所在地：市区 7%，县城或镇 5%，其他 1%'),
    ('edu', '教育费附加率', 0.03, '', ''),
    ('ledu', '地方教育附加率', 0.02, '', ''),
    ('surcharge', '税金及附加综合费率', '=SUM(C20:C22)', '', '以应纳增值税为计税依据'),
    ('income_tax', '企业所得税率', 0.25, '', '优惠须注明条件和期限'),
    ('loss_years', '亏损结转年限', 5, '年', '模型按累计未弥补亏损逐年抵减；超过年限的亏损须人工核减'),
    ('reserve', '法定盈余公积提取比例', 0.1, '', '按弥补亏损后的净利润'),
    ('dividend', '利润分配比例', 0, '', '占可供投资者分配利润'),
    ('三、折旧与摊销', None),
    ('life_bld', '房屋建筑物折旧年限', 20, '年', '直线法'),
    ('life_eqp', '机器设备折旧年限', 10, '年', '直线法'),
    ('life_ele', '电子设备及其他折旧年限', 5, '年', '直线法'),
    ('residual', '固定资产残值率', 0.05, '', ''),
    ('life_land', '土地使用权摊销年限', 50, '年', '按出让年限'),
    ('life_other', '其他资产摊销年限', 5, '年', '开办费等，按现行会计口径复核'),
    ('四、投资进度与融资', None),
    ('share1', '建设投资第1年投入比例', 0.6, '', '三年合计须为 100%'),
    ('share2', '建设投资第2年投入比例', 0.4, '', ''),
    ('share3', '建设投资第3年投入比例', 0, '', ''),
    ('equity', '建设投资资本金比例', 0.4, '', '按行业现行资本金制度，不是统一 20%；其余为长期借款'),
    ('lt_rate', '长期借款年利率', 0.045, '', '建设期利息按年内均匀提款计半年，并资本化'),
    ('repay_years', '长期借款还款年限', 5, '年', '自投产第 1 年起'),
    ('repay_method', '还款方式（1等额本金 2等额本息）', 1, '', ''),
    ('wc_equity', '流动资金资本金比例', 1, '', '其余为流动资金借款，期末偿还'),
    ('wc_rate', '流动资金借款年利率', 0.035, '', ''),
    ('五、产能与收入', None),
    ('load1', '投产第1年生产负荷', 0.6, '', ''),
    ('load2', '投产第2年生产负荷', 0.8, '', ''),
    ('load3', '投产第3年及以后生产负荷', 1, '', ''),
    ('priceA', '产品A不含税单价', 150, '元/件', ''),
    ('volA', '产品A年产能', 9, '万件', ''),
    ('priceB', '产品B不含税单价', 280, '元/件', ''),
    ('volB', '产品B年产能', 6, '万件', ''),
    ('other_rev', '其他营业收入（满负荷）', 0, '万元/年', ''),
    ('subsidy', '补贴收入', 0, '万元/年', '有文件依据时填写'),
    ('六、经营成本（满负荷，不含税）', None),
    ('mat', '外购原材料费', "=原材料燃料动力消耗!H12", '万元/年', '见原材料明细'),
    ('fuel', '外购燃料动力费', "=原材料燃料动力消耗!F26", '万元/年', '见燃料动力明细'),
    ('wage', '工资及福利费', "=原材料燃料动力消耗!E40", '万元/年', '见定员与工资明细'),
    ('repair', '修理费', 40, '万元/年', '设备原值×费率＋建筑维修'),
    ('other_mfg', '其他制造费用', 84, '万元/年', ''),
    ('mgmt', '管理费用', 0, '万元/年', '不含折旧摊销和利息'),
    ('sales', '销售费用', 0, '万元/年', ''),
    ('maint', '维持运营投资', 0, '万元/年', '模型计入固定资产净值、不另计折旧；金额较大时须单列折旧'),
    ('七、成本性态（随生产负荷变化的比例）', None),
    ('v_mat', '原材料费变动比例', 1, '', '1 = 全部随负荷变化，0 = 固定'),
    ('v_fuel', '燃料动力费变动比例', 1, '', ''),
    ('v_wage', '工资及福利费变动比例', 0, '', ''),
    ('v_repair', '修理费变动比例', 0, '', ''),
    ('v_other', '其他制造费用变动比例', 0, '', ''),
    ('v_mgmt', '管理费用变动比例', 0, '', ''),
    ('v_sales', '销售费用变动比例', 0, '', ''),
    ('八、流动资金周转天数', None),
    ('d_ar', '应收账款周转天数（按经营成本）', 60, '天', '周转次数 = 360 ÷ 周转天数'),
    ('d_raw', '原材料周转天数', 60, '天', ''),
    ('d_fuel', '燃料动力周转天数', 30, '天', ''),
    ('d_wip', '在产品周转天数', 15, '天', ''),
    ('d_fg', '产成品周转天数', 15, '天', ''),
    ('d_cash', '现金周转天数', 15, '天', ''),
    ('d_pre', '预付账款周转天数', 0, '天', '0 = 不计'),
    ('d_ap', '应付账款周转天数', 60, '天', ''),
    ('d_adv', '预收账款周转天数（按营业收入）', 0, '天', '0 = 不计'),
]
r = 2
seq = 0
for item in PARAMS:
    if item[1] is None:
        ws.cell(r, 1, item[0]).font = BOLD
        r += 1
        continue
    key, name, value, unit, note = item
    seq += 1
    ws.cell(r, 1, seq)
    ws.cell(r, 2, name)
    c = ws.cell(r, 3, value)
    if not (isinstance(value, str) and value.startswith('=')) and key != 'timing':
        c.fill = INPUT_FILL
    if isinstance(value, float) and value < 1 and key not in ('load1', 'load2', 'load3') and 'share' not in key:
        c.number_format = '0.00%'
    if key in ('load1', 'load2', 'load3', 'share1', 'share2', 'share3', 'equity', 'wc_equity', 'v_mat', 'v_fuel',
               'v_wage', 'v_repair', 'v_other', 'v_mgmt', 'v_sales', 'dividend', 'reserve'):
        c.number_format = '0%'
    ws.cell(r, 4, unit)
    ws.cell(r, 5, note)
    ws.cell(r, 6, '样例')
    P[key] = r
    r += 1

# fix self-referencing sums now that rows are known
ws.cell(P['calc'], 3, f"=C{P['build']}+C{P['op']}")
ws.cell(P['surcharge'], 3, f"=C{P['cit']}+C{P['edu']}+C{P['ledu']}")
assert ws['C2'].value is None


def p(key):
    return f"基础数据表!$C${P[key]}"


# year block
r += 1
ws.cell(r, 1, '九、逐年基础数据（公式，勿手改）').font = BOLD
r += 1
YB = r
ws.cell(YB, 1, '序号')
ws.cell(YB, 2, '项目')
ws.cell(YB, 3, '合计')
for y in range(1, N + 1):
    ws.cell(YB, FIRST + y - 1, y).font = BOLD
for c in range(1, FIRST + N):
    ws.cell(YB, c).fill = HEAD_FILL
Y = {}
YROWS = [
    ('build', '建设期标志', lambda y, l: f"=IF({l}${YB}<={p('build')},1,0)"),
    ('op', '运营期标志', lambda y, l: f"=IF(AND({l}${YB}>{p('build')},{l}${YB}<={p('calc')}),1,0)"),
    ('seq', '运营年序', lambda y, l: f"=IF({l}{YB + 2}=1,{l}${YB}-{p('build')},0)"),
    ('end', '计算期末标志', lambda y, l: f"=IF({l}${YB}={p('calc')},1,0)"),
    ('load', '生产负荷', lambda y, l: f"=IF({l}{YB + 2}=1,CHOOSE(MIN({l}{YB + 3},3),{p('load1')},{p('load2')},{p('load3')}),0)"),
    ('share', '建设投资投入比例', lambda y, l: f"=IF({l}{YB + 1}=1,CHOOSE({l}${YB},{p('share1')},{p('share2')},{p('share3')}),0)"),
    ('repay', '长期借款还款年标志', lambda y, l: f"=IF(AND({l}${YB}>{p('build')},{l}${YB}<={p('build')}+{p('repay_years')}),1,0)"),
]
for i, (key, name, fn) in enumerate(YROWS, start=1):
    rr = YB + i
    ws.cell(rr, 2, name)
    for y in range(1, N + 1):
        ws.cell(rr, FIRST + y - 1, fn(y, L(y)))
    Y[key] = rr
ws.cell(Y['share'], 3, f"=SUM(D{Y['share']}:{LAST_L}{Y['share']})")
chk = Y['repay'] + 1
ws.cell(chk, 2, '校核：建设投资投入比例合计 − 1（应为 0）')
ws.cell(chk, 3, f"=C{Y['share']}-1").fill = CHECK_FILL
ws.cell(chk + 1, 2, '校核：计算期 ≤ 20 年、建设期 ≤ 3 年（1 = 满足）')
ws.cell(chk + 1, 3, f"=IF(AND({p('calc')}<=20,{p('build')}<=3),1,0)").fill = CHECK_FILL
ws.cell(chk + 3, 1, '说明：黄色单元格为输入，须登记依据、来源层级和基准日；公式单元格不得改为数值。样例数据仅为演示，必须全部替换。')


def yv(key, l):
    return f"基础数据表!{l}${Y[key]}"


# ------------------------------------------------------------------ 原材料燃料动力消耗（输入明细，修正用量链接）
ws = wb['原材料燃料动力消耗']
for rr, prod in ((3, 'A'), (4, 'A'), (5, 'B'), (6, 'B')):
    ws.cell(rr, 6, f"=E{rr}*{p('vol' + prod)}")
for rr in (7, 8):
    ws.cell(rr, 6, f"=E{rr}*({p('volA')}+{p('volB')})")
ws['F9'] = f"=E9*({p('volA')}+{p('volB')})"
ws['F11'] = f"={p('volA')}+{p('volB')}"
ws['F2'] = '年用量（万单位，满负荷）'
ws['K5'] = f"={p('repair')}"
ws['K6'] = f"={p('other_mfg')}"
ws['L5'] = '见基础数据表'
ws['L6'] = '见基础数据表'
ws['A18'] = '燃料动力费明细表（满负荷）'
ws['A30'] = '年工资及福利费（定员与工资）'
ws['B41'] = '人均年工资 = 年工资总额 ÷ 定员，按当地同类岗位水平核对。'
ws['A14'] = '用量 = 单件投料量 × 年产能（万件）；单件投料量按毛坯计（含切削和下料损耗）；A/B 通用材料按两种产品产能合计。'
for cell, value in (('E3', 5.5), ('E4', 2.8), ('E5', 11.0), ('E6', 5.5), ('E7', 1.3), ('E8', 2.0)):
    ws[cell] = value
ws['E2'] = '单件投料量'

# ------------------------------------------------------------------ 1-投资估算表（保留明细，修正公式）
ws = wb['1-投资估算表']
for rr in range(33, 41):
    ws.cell(rr, 6, f"=$F$4*J{rr}")
for rr in range(37, 41):
    ws.cell(rr, 9, '占工程费用')
ws['F42'] = '=$F$4*J42'
ws['F43'] = '=$F$16*J43'
ws['J43'] = 0.004
ws['F46'] = '=($F$4+$F$31)*J46'
ws['I47'] = '年价格上涨率；按分年投资和价格指数计算'
ws['J47'] = 0.02
ws['F47'] = (f"=($F$4+$F$31+$F$46)*SUMPRODUCT(基础数据表!$D${Y['share']}:${LAST_L}${Y['share']},"
             f"(1+J47)^(基础数据表!$D${YB}:${LAST_L}${YB}-0.5)-1)")
ws['F49'] = "='2-资金筹措与使用计划表'!C6"
ws['F50'] = f"=MAX('3-流动资金估算表'!D16:{LAST_L}16)"
ws['B50'] = '流动资金（达产需用额）'
ws['O1'] = '=F51'
for rr, label in ((15, '1.10'), (26, '2.10'), (41, '2.10')):
    ws.cell(rr, 1, label)
ws['A53'] = '可抵扣固定资产进项税估算（投资估算金额为含税价）'
ws['A53'].font = BOLD
for c, text in zip('ABCDE', ('序号', '项目', '含税金额', '税率', '可抵扣进项税')):
    ws[f'{c}54'] = text
    ws[f'{c}54'].font = BOLD
rows_vat = [('建筑工程', '=F5', p('vat_build')), ('设备购置', '=F16-E16', p('vat_eqp')),
            ('安装工程', '=E16', p('vat_build'))]
for i, (name, amount, rate) in enumerate(rows_vat):
    rr = 55 + i
    ws.cell(rr, 1, i + 1)
    ws.cell(rr, 2, name)
    ws.cell(rr, 3, amount)
    ws.cell(rr, 4, f"={rate}")
    ws.cell(rr, 5, f"=C{rr}/(1+D{rr})*D{rr}*{p('fa_vat_flag')}")
ws['B58'] = '合计'
ws['E58'] = '=SUM(E55:E57)'
ws['B59'] = '其中：房屋建筑类'
ws['E59'] = '=E55'
ws['B60'] = '其中：设备类（含安装）'
ws['E60'] = '=E56+E57'
ws['A61'] = '说明：工程建设其他费用多为服务费，默认不抵扣；取得专用发票且可抵扣时另行列示。'
FA_VAT = "'1-投资估算表'!$E$58"

# ------------------------------------------------------------------ 6-总成本费用表
ws = fresh('6-总成本费用表')
title(ws, '总成本费用估算表')
header(ws)
g6 = Grid(ws)
g6.row('load', '', '生产负荷', lambda y, l, pr: f"={yv('load', l)}", total=None, fmt='0%')
items = [('mat', '外购原材料费', 'v_mat'), ('fuel', '外购燃料动力费', 'v_fuel'), ('wage', '工资及福利费', 'v_wage'),
         ('repair', '修理费', 'v_repair'), ('other_mfg', '其他制造费用', 'v_other'), ('mgmt', '管理费用', 'v_mgmt'),
         ('sales', '销售费用', 'v_sales')]
oc_row = g6.r
first_item = oc_row + 1
last_item = first_item + len(items) - 1
g6.row('oc', '1', '经营成本', lambda y, l, pr: f"=SUM({l}{first_item}:{l}{last_item})", bold=True)
for i, (key, name, vkey) in enumerate(items, start=1):
    g6.row(key, f'1.{i}', name,
           lambda y, l, pr, key=key, vkey=vkey: f"={p(key)}*(1-{p(vkey)}+{p(vkey)}*{l}${g6['load']})*{yv('op', l)}")
g6.row('dep', '2', '折旧费', lambda y, l, pr: f"='4-折旧摊销表'!{l}7")
g6.row('amort', '3', '摊销费', lambda y, l, pr: f"='4-折旧摊销表'!{l}10")
g6.row('int', '4', '利息支出（财务费用）', lambda y, l, pr: f"='5-借款还本付息表'!{l}18")
g6.row('total', '5', '总成本费用', lambda y, l, pr: f"={l}{g6['oc']}+{l}{g6['dep']}+{l}{g6['amort']}+{l}{g6['int']}", bold=True)
var_terms = '+'.join(f"{p(k)}*{p(v)}" for k, _, v in items)
fix_terms = '+'.join(f"{p(k)}*(1-{p(v)})" for k, _, v in items)
g6.row('var', '', '其中：可变成本', lambda y, l, pr: f"=({var_terms})*{l}${g6['load']}*{yv('op', l)}")
g6.row('fix', '', '其中：固定成本',
       lambda y, l, pr: f"=({fix_terms})*{yv('op', l)}+{l}{g6['dep']}+{l}{g6['amort']}+{l}{g6['int']}")
g6.row('chk', '', '校核：可变+固定−总成本（应为 0）',
       lambda y, l, pr: f"={l}{g6['var']}+{l}{g6['fix']}-{l}{g6['total']}")
g6.skip()
g6.note('经营成本 = 外购原材料、燃料动力 + 工资及福利 + 修理费 + 其他费用；总成本费用 = 经营成本 + 折旧 + 摊销 + 财务费用。')
g6.note('各项成本 = 满负荷金额 ×（1 − 变动比例 + 变动比例 × 生产负荷）；可变、固定成本按同一变动比例拆分，保证成本性态一致。')
R6 = g6.rows

# ------------------------------------------------------------------ 7-运营收入及税金估算表
ws = fresh('7-运营收入及税金估算表')
title(ws, '营业收入、增值税及税金附加估算表')
header(ws)
g7 = Grid(ws)
g7.row('load', '', '生产负荷', lambda y, l, pr: f"={yv('load', l)}", total=None, fmt='0%')
g7.row('qa', '', '产品A销量（万件）', lambda y, l, pr: f"={p('volA')}*{l}{g7['load']}")
g7.row('qb', '', '产品B销量（万件）', lambda y, l, pr: f"={p('volB')}*{l}{g7['load']}")
g7.row('ra', '1.1', '产品A收入', lambda y, l, pr: f"={p('priceA')}*{l}{g7['qa']}")
g7.row('rb', '1.2', '产品B收入', lambda y, l, pr: f"={p('priceB')}*{l}{g7['qb']}")
g7.row('ro', '1.3', '其他营业收入', lambda y, l, pr: f"={p('other_rev')}*{l}{g7['load']}")
g7.row('rev', '1', '营业收入（不含税）', lambda y, l, pr: f"={l}{g7['ra']}+{l}{g7['rb']}+{l}{g7['ro']}", bold=True)
g7.row('out', '2', '销项税额', lambda y, l, pr: f"={l}{g7['rev']}*{p('vat_out')}")
g7.row('in_mat', '3.1', '外购原材料进项税', lambda y, l, pr: f"='6-总成本费用表'!{l}{R6['mat']}*{p('vat_in')}")
g7.row('in_fuel', '3.2', '外购燃料动力进项税', lambda y, l, pr: f"='6-总成本费用表'!{l}{R6['fuel']}*{p('vat_in')}")
g7.row('in', '3', '经营进项税额', lambda y, l, pr: f"={l}{g7['in_mat']}+{l}{g7['in_fuel']}")
open_row = g7.r
g7.row('open', '4', '期初留抵税额', lambda y, l, pr: f"={pr}{open_row + 4}" if pr else "=0", total=None)
g7.row('fa_new', '5', '当期新增可抵扣固定资产进项税', lambda y, l, pr: f"={FA_VAT}*{yv('share', l)}")
g7.row('pre', '6', '抵扣前应纳税额', lambda y, l, pr: f"={l}{g7['out']}-{l}{g7['in']}-{l}{g7['open']}-{l}{g7['fa_new']}")
g7.row('vat', '7', '应纳增值税', lambda y, l, pr: f"=MAX(0,{l}{g7['pre']})", bold=True)
g7.row('credit', '8', '期末留抵税额', lambda y, l, pr: f"=MAX(0,-{l}{g7['pre']})", total=None)
assert g7['credit'] == open_row + 4
g7.row('cit', '9.1', '城市维护建设税', lambda y, l, pr: f"={l}{g7['vat']}*{p('cit')}")
g7.row('edu', '9.2', '教育费附加', lambda y, l, pr: f"={l}{g7['vat']}*{p('edu')}")
g7.row('ledu', '9.3', '地方教育附加', lambda y, l, pr: f"={l}{g7['vat']}*{p('ledu')}")
g7.row('sur', '9', '税金及附加', lambda y, l, pr: f"={l}{g7['cit']}+{l}{g7['edu']}+{l}{g7['ledu']}", bold=True)
g7.skip()
g7.note('应纳增值税 = MAX(0, 销项税额 − 经营进项税额 − 期初留抵 − 当期新增固定资产进项税)；余额作为留抵结转，不出现负的应纳税额。')
g7.note('收入、成本均为不含税口径；税金及附加以实际应纳增值税为计税依据。')
R7 = g7.rows

# ------------------------------------------------------------------ 3-流动资金估算表
ws = fresh('3-流动资金估算表')
title(ws, '流动资金估算表（分项详细估算法）')
header(ws)
g3 = Grid(ws)


def c6(key, l):
    return f"'6-总成本费用表'!{l}{R6[key]}"


def days(key):
    return f"{p(key)}/360"


ca = g3.r
g3.row('ca', '1', '流动资产', lambda y, l, pr: f"={l}{ca + 1}+{l}{ca + 6}+{l}{ca + 7}+{l}{ca + 8}", bold=True)
g3.row('inv', '1.1', '存货', lambda y, l, pr: f"=SUM({l}{ca + 2}:{l}{ca + 5})")
g3.row('raw', '1.1.1', '原材料', lambda y, l, pr: f"={c6('mat', l)}*{days('d_raw')}")
g3.row('fuel', '1.1.2', '燃料动力', lambda y, l, pr: f"={c6('fuel', l)}*{days('d_fuel')}")
g3.row('wip', '1.1.3', '在产品',
       lambda y, l, pr: f"=({c6('mat', l)}+{c6('fuel', l)}+{c6('wage', l)}+{c6('repair', l)}+{c6('other_mfg', l)})*{days('d_wip')}")
g3.row('fg', '1.1.4', '产成品', lambda y, l, pr: f"={c6('oc', l)}*{days('d_fg')}")
g3.row('ar', '1.2', '应收账款', lambda y, l, pr: f"={c6('oc', l)}*{days('d_ar')}")
g3.row('cash', '1.3', '现金',
       lambda y, l, pr: f"=({c6('wage', l)}+{c6('other_mfg', l)}+{c6('mgmt', l)}+{c6('sales', l)})*{days('d_cash')}")
g3.row('pre', '1.4', '预付账款', lambda y, l, pr: f"=({c6('mat', l)}+{c6('fuel', l)})*{days('d_pre')}")
cl = g3.r
g3.row('cl', '2', '流动负债', lambda y, l, pr: f"={l}{cl + 1}+{l}{cl + 2}", bold=True)
g3.row('ap', '2.1', '应付账款', lambda y, l, pr: f"=({c6('mat', l)}+{c6('fuel', l)})*{days('d_ap')}")
g3.row('adv', '2.2', '预收账款', lambda y, l, pr: f"='7-运营收入及税金估算表'!{l}{R7['rev']}*{days('d_adv')}")
assert g3.r == 16
g3.row('wc', '3', '流动资金', lambda y, l, pr: f"={l}{g3['ca']}-{l}{g3['cl']}", total=None, bold=True)
# Gated by the operating flag: after the calculation period the working capital drops to 0, and an
# ungated difference would book a second recovery in year calc+1 (recovery is already in 9- row 1.6).
g3.row('inc', '4', '流动资金当年增加额',
       lambda y, l, pr: f"=({l}{g3['wc']}-{pr}{g3['wc']})*{yv('op', l)}" if pr else f"={l}{g3['wc']}*{yv('op', l)}")
g3.skip()
g3.note('以下三行把流动资金按驱动因素拆分，供敏感性逐方案重算使用；三行之和应等于流动资金。')
g3.row('wc_mf', '', '与外购原材料燃料动力相关部分',
       lambda y, l, pr: (f"={c6('mat', l)}*{days('d_raw')}+{c6('fuel', l)}*{days('d_fuel')}+({c6('mat', l)}+{c6('fuel', l)})"
                         f"*({p('d_wip')}+{p('d_fg')}+{p('d_ar')}+{p('d_pre')}-{p('d_ap')})/360"), total=None)
g3.row('wc_o', '', '与其他经营成本相关部分',
       lambda y, l, pr: (f"=({c6('wage', l)}+{c6('repair', l)}+{c6('other_mfg', l)})*{days('d_wip')}"
                         f"+({c6('oc', l)}-{c6('mat', l)}-{c6('fuel', l)})*({p('d_fg')}+{p('d_ar')})/360"
                         f"+({c6('wage', l)}+{c6('other_mfg', l)}+{c6('mgmt', l)}+{c6('sales', l)})*{days('d_cash')}"), total=None)
g3.row('wc_r', '', '与营业收入相关部分', lambda y, l, pr: f"=-{l}{g3['adv']}", total=None)
g3.row('wc_chk', '', '校核：三部分之和−流动资金（应为 0）',
       lambda y, l, pr: f"={l}{g3['wc_mf']}+{l}{g3['wc_o']}+{l}{g3['wc_r']}-{l}{g3['wc']}", total=None)
g3.skip()
g3.note('各项 = 年周转额 × 周转天数 ÷ 360（周转次数 = 360 ÷ 最低周转天数）；流动资金随生产负荷逐年计算，按增加额投入，计算期末回收。')
g3.note('扩大指标法只用于初算对照：流动资金 ≈ 营业收入 × 流动资金率；正式模型采用本表分项详细估算法。')
R3 = g3.rows

# ------------------------------------------------------------------ 2-资金筹措与使用计划表
ws = fresh('2-资金筹措与使用计划表')
title(ws, '项目总投资使用计划与资金筹措表')
header(ws)
g2 = Grid(ws)
u = g2.r
g2.row('use', '1', '总投资（资金使用）', lambda y, l, pr: f"={l}{u + 1}+{l}{u + 2}+{l}{u + 3}", bold=True)
g2.row('ci', '1.1', '建设投资', lambda y, l, pr: f"='1-投资估算表'!$F$48*{yv('share', l)}")
g2.row('idc', '1.2', '建设期利息', lambda y, l, pr: f"={l}{u + 22}")
g2.row('wc', '1.3', '流动资金', lambda y, l, pr: f"='3-流动资金估算表'!{l}{R3['inc']}")
s = g2.r
g2.row('src', '2', '资金筹措', lambda y, l, pr: f"={l}{s + 1}+{l}{s + 4}", bold=True)
g2.row('eq', '2.1', '项目资本金', lambda y, l, pr: f"={l}{s + 2}+{l}{s + 3}")
g2.row('eq_ci', '2.1.1', '用于建设投资', lambda y, l, pr: f"={l}{g2['ci']}*{p('equity')}")
g2.row('eq_wc', '2.1.2', '用于流动资金', lambda y, l, pr: f"={l}{g2['wc']}*{p('wc_equity')}")
g2.row('debt', '2.2', '债务资金', lambda y, l, pr: f"={l}{s + 5}+{l}{s + 6}+{l}{s + 7}")
g2.row('lt', '2.2.1', '长期借款（建设投资）', lambda y, l, pr: f"={l}{g2['ci']}*(1-{p('equity')})")
g2.row('idc_loan', '2.2.2', '建设期利息借款（资本化）', lambda y, l, pr: f"={l}{g2['idc']}")
g2.row('wcl', '2.2.3', '流动资金借款', lambda y, l, pr: f"={l}{g2['wc']}*(1-{p('wc_equity')})")
g2.row('gap', '', '校核：资金筹措−资金使用（应为 0）', lambda y, l, pr: f"={l}{g2['src']}-{l}{g2['use']}")
g2.skip(4)
ws.cell(g2.r, 2, '建设期利息计算').font = BOLD
g2.skip()
b = g2.r
g2.row('b_open', '', '年初借款本息累计', lambda y, l, pr: f"={pr}{b + 5}" if pr else "=0", total=None)
g2.row('b_draw', '', '当年借款', lambda y, l, pr: f"={l}{g2['lt']}")
g2.row('b_base', '', '当年计息本金（当年借款按年内均匀提款计半年）', lambda y, l, pr: f"={l}{b}+{l}{b + 1}/2", total=None)
g2.row('b_rate', '', '年利率', lambda y, l, pr: f"={p('lt_rate')}", total=None, fmt=PCT)
assert g2.r == u + 22
g2.row('b_int', '', '当年建设期利息', lambda y, l, pr: f"={l}{b + 2}*{l}{b + 3}*{yv('build', l)}")
g2.row('b_close', '', '年末借款本息累计', lambda y, l, pr: f"=({l}{b}+{l}{b + 1}+{l}{b + 4})*{yv('build', l)}", total=None)
g2.note('建设期利息 =（年初借款本息累计 + 当年借款 × 1/2）× 年利率；若实际按年初、年末或分月提款，按实际占用时间调整。')
R2 = g2.rows

# ------------------------------------------------------------------ 5-借款还本付息表
ws = fresh('5-借款还本付息表')
title(ws, '借款还本付息计划表')
header(ws)
g5 = Grid(ws)
ws.cell(g5.r, 2, '1  长期借款').font = BOLD
g5.skip()
lo = g5.r
BAL0 = f"'2-资金筹措与使用计划表'!$C${R2['lt']}+'2-资金筹措与使用计划表'!$C${R2['idc']}"
g5.row('open', '1.1', '年初借款余额', lambda y, l, pr: f"={pr}{lo + 6}" if pr else "=0", total=None)
g5.row('draw', '1.2', '当年借款', lambda y, l, pr: f"='2-资金筹措与使用计划表'!{l}{R2['lt']}")
g5.row('cap', '1.3', '建设期利息（资本化）', lambda y, l, pr: f"='2-资金筹措与使用计划表'!{l}{R2['idc']}")
g5.row('int', '1.4', '运营期付息', lambda y, l, pr: f"={l}{lo}*{p('lt_rate')}*{yv('op', l)}")
g5.row('prin', '1.5', '本年还本',
       lambda y, l, pr: (f"=MIN({l}{lo},{yv('repay', l)}*IF({p('repay_method')}=1,({BAL0})/{p('repay_years')},"
                         f"PMT({p('lt_rate')},{p('repay_years')},-({BAL0}))-{l}{lo + 3}))"))
g5.row('ds', '1.6', '本年还本付息', lambda y, l, pr: f"={l}{lo + 3}+{l}{lo + 4}")
assert g5.r == lo + 6
g5.row('close', '1.7', '年末借款余额', lambda y, l, pr: f"={l}{lo}+{l}{lo + 1}+{l}{lo + 2}-{l}{lo + 4}", total=None)
ws.cell(g5.r, 2, '2  流动资金借款').font = BOLD
g5.skip()
wo = g5.r
g5.row('w_open', '2.1', '年初余额', lambda y, l, pr: f"={pr}{wo + 4}" if pr else "=0", total=None)
g5.row('w_draw', '2.2', '当年借款', lambda y, l, pr: f"='2-资金筹措与使用计划表'!{l}{R2['wcl']}")
g5.row('w_int', '2.3', '流动资金借款付息', lambda y, l, pr: f"=({l}{wo}+{l}{wo + 1})*{p('wc_rate')}*{yv('op', l)}")
g5.row('w_prin', '2.4', '本年还本（计算期末）', lambda y, l, pr: f"=({l}{wo}+{l}{wo + 1})*{yv('end', l)}")
g5.row('w_close', '2.5', '年末余额', lambda y, l, pr: f"={l}{wo}+{l}{wo + 1}-{l}{wo + 3}", total=None)
assert g5.r == 18
g5.row('int_all', '3', '利息支出合计（计入财务费用）', lambda y, l, pr: f"={l}{g5['int']}+{l}{g5['w_int']}", bold=True)
g5.row('prin_all', '4', '还本合计', lambda y, l, pr: f"={l}{g5['prin']}+{l}{g5['w_prin']}")
g5.row('ds_all', '5', '还本付息合计', lambda y, l, pr: f"={l}{g5['int_all']}+{l}{g5['prin_all']}")
g5.row('ds_cover', '6', '偿债备付率计算用还本付息额（不含期末流动资金借款本金）',
       lambda y, l, pr: f"={l}{g5['int_all']}+{l}{g5['prin']}")
g5.row('bal', '7', '借款余额合计', lambda y, l, pr: f"={l}{g5['close']}+{l}{g5['w_close']}", total=None)
g5.skip()
g5.note('长期借款：建设期利息资本化计入借款余额；投产后按还款方式还本，等额本金 = 投产时借款余额 ÷ 还款年限，等额本息按 PMT 计算。')
R5 = g5.rows

# ------------------------------------------------------------------ 4-折旧摊销表
ws = fresh('4-折旧摊销表')
title(ws, '固定资产折旧、无形资产及其他资产摊销估算表')
header(ws)
# asset formation block below the schedule (rows 30+)
AF = 30
ws.cell(AF - 1, 2, '资产原值形成').font = BOLD
heads = ['序号', '资产类别', '直接费用', '分摊工程建设其他费用和预备费', '分摊建设期利息', '扣除可抵扣进项税', '资产原值', '折旧/摊销年限', '残值率']
for i, h in enumerate(heads, start=1):
    c = ws.cell(AF, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
cats = [('房屋', '固定资产-房屋', 'life_bld', 'residual', 'bld'), ('设备', '固定资产-设备', 'life_eqp', 'residual', 'eqp'),
        ('电子', '固定资产-电子', 'life_ele', 'residual', 'eqp'), ('土地', '无形资产', 'life_land', None, None),
        ('其他', '其他资产', 'life_other', None, None)]
EST = "'1-投资估算表'"
first_cat, last_cat = AF + 1, AF + len(cats)
for i, (short, cat, life, res, vat) in enumerate(cats, start=1):
    rr = AF + i
    ws.cell(rr, 1, i)
    ws.cell(rr, 2, cat)
    ws.cell(rr, 3, f"=SUMIF({EST}!$H$4:$H$47,B{rr},{EST}!$F$4:$F$47)")
    ws.cell(rr, 4, f"=IF(SUM($C${first_cat}:$C${last_cat})=0,0,C{rr}/SUM($C${first_cat}:$C${last_cat})*SUMIF({EST}!$H$4:$H$47,\"资产-分摊\",{EST}!$F$4:$F$47))")
    if i <= 3:
        ws.cell(rr, 5, f"=IF(SUM($C${first_cat}:$C${first_cat + 2})=0,0,C{rr}/SUM($C${first_cat}:$C${first_cat + 2})*'2-资金筹措与使用计划表'!$C${R2['idc']})")
    else:
        ws.cell(rr, 5, 0)
    if vat == 'bld':
        ws.cell(rr, 6, f"={EST}!$E$59")
    elif vat == 'eqp':
        ws.cell(rr, 6, f"=IF(($C${first_cat + 1}+$C${first_cat + 2})=0,0,C{rr}/($C${first_cat + 1}+$C${first_cat + 2})*{EST}!$E$60)")
    else:
        ws.cell(rr, 6, 0)
    ws.cell(rr, 7, f"=C{rr}+D{rr}+E{rr}-F{rr}")
    ws.cell(rr, 8, f"={p(life)}")
    ws.cell(rr, 9, f"={p(res)}" if res else 0)
tot = last_cat + 1
ws.cell(tot, 2, '合计')
for col in 'CDEFG':
    ws[f'{col}{tot}'] = f'=SUM({col}{first_cat}:{col}{last_cat})'
ws.cell(tot + 1, 2, '校核：资产原值合计 + 可抵扣进项税 − 建设投资 − 建设期利息（应为 0）')
ws.cell(tot + 1, 7, f"=G{tot}+{FA_VAT}-{EST}!$F$48-'2-资金筹措与使用计划表'!$C${R2['idc']}").fill = CHECK_FILL
ws.cell(tot + 2, 2, '说明：工程建设其他费用和预备费按直接费用比例分摊到各类资产；建设期利息分摊到固定资产；可抵扣进项税不计入原值。')

g4 = Grid(ws)


def dep_row(i, label, key):
    rr = AF + i
    return g4.row(key, f'1.{i}', label,
                  lambda y, l, pr: f"=IF(AND({yv('op', l)}=1,{yv('seq', l)}<=$H${rr}),SLN($G${rr},$G${rr}*$I${rr},$H${rr}),0)")


dep_row(1, '房屋建筑物折旧', 'd_bld')
dep_row(2, '机器设备折旧', 'd_eqp')
dep_row(3, '电子设备及其他折旧', 'd_ele')
assert g4.r == 7
g4.row('dep', '1', '固定资产折旧合计', lambda y, l, pr: f"=SUM({l}4:{l}6)", bold=True)
for i, label, key in ((4, '土地使用权摊销', 'a_land'), (5, '其他资产摊销', 'a_other')):
    rr = AF + i
    g4.row(key, f'2.{i - 3}', label,
           lambda y, l, pr, rr=rr: f"=IF(AND({yv('op', l)}=1,{yv('seq', l)}<=$H${rr}),$G${rr}/$H${rr},0)")
assert g4.r == 10
g4.row('amort', '2', '摊销合计', lambda y, l, pr: f"={l}8+{l}9", bold=True)
g4.row('da', '3', '折旧摊销合计', lambda y, l, pr: f"={l}7+{l}10", bold=True)
g4.row('cum_dep', '', '累计折旧', lambda y, l, pr: f"={pr}{12}+{l}7" if pr else f"={l}7", total=None)
g4.row('cum_maint', '', '累计维持运营投资', lambda y, l, pr: (f"={pr}13+" if pr else "=") + f"{p('maint')}*{yv('op', l)}", total=None)
g4.row('fa_net', '4', '固定资产净值',
       lambda y, l, pr: f"=IF({l}${HDR}>{p('build')},SUM($G${first_cat}:$G${first_cat + 2})-{l}12+{l}13,0)", total=None)
g4.row('cum_am', '', '累计摊销', lambda y, l, pr: f"={pr}15+{l}10" if pr else f"={l}10", total=None)
g4.row('ia_net', '5', '无形资产及其他资产净值',
       lambda y, l, pr: f"=IF({l}${HDR}>{p('build')},$G${first_cat + 3}+$G${first_cat + 4}-{l}15,0)", total=None)
g4.row('rec_fa', '6', '计算期末回收固定资产余值', lambda y, l, pr: f"={l}14*{yv('end', l)}")
g4.row('rec_ia', '7', '计算期末回收无形资产及其他资产余值', lambda y, l, pr: f"={l}16*{yv('end', l)}")
assert g4.r == 19
g4.skip()
g4.note('年折旧 = SLN(原值, 原值 × 残值率, 折旧年限)；第二参数是预计净残值。折旧自投产年开始，到期停止。')
R4 = g4.rows

# ------------------------------------------------------------------ 8-利润和利润分配表
ws = fresh('8-利润和利润分配表')
title(ws, '利润与利润分配表')
header(ws)
g8 = Grid(ws)
c7 = "'7-运营收入及税金估算表'"
c6s = "'6-总成本费用表'"
g8.row('rev', '1', '营业收入', lambda y, l, pr: f"={c7}!{l}{R7['rev']}")
g8.row('sur', '2', '税金及附加', lambda y, l, pr: f"={c7}!{l}{R7['sur']}")
g8.row('tc', '3', '总成本费用', lambda y, l, pr: f"={c6s}!{l}{R6['total']}")
g8.row('sub', '4', '补贴收入', lambda y, l, pr: f"={p('subsidy')}*{yv('op', l)}")
g8.row('pt', '5', '利润总额', lambda y, l, pr: f"={l}4-{l}5-{l}6+{l}7", bold=True)
g8.row('loss_open', '6', '可弥补以前年度亏损（期初）', lambda y, l, pr: f"={pr}11" if pr else "=0", total=None)
g8.row('loss_use', '7', '本年弥补以前年度亏损', lambda y, l, pr: f"=IF({l}8>0,MIN({l}8,{l}9),0)")
g8.row('loss_close', '8', '期末待弥补亏损', lambda y, l, pr: f"={l}9-{l}10+MAX(0,-{l}8)", total=None)
g8.row('taxable', '9', '应纳税所得额', lambda y, l, pr: f"=MAX(0,{l}8-{l}10)")
g8.row('tax', '10', '所得税', lambda y, l, pr: f"=MAX(0,{l}12)*{p('income_tax')}")
g8.row('np', '11', '净利润', lambda y, l, pr: f"={l}8-{l}13", bold=True)
g8.row('re_open', '12', '期初未分配利润', lambda y, l, pr: f"={pr}20" if pr else "=0", total=None)
g8.row('avail', '13', '可供分配利润', lambda y, l, pr: f"={l}14+{l}15", total=None)
g8.row('reserve', '14', '提取法定盈余公积', lambda y, l, pr: f"=MAX(0,MIN({l}14,{l}16))*{p('reserve')}")
g8.row('inv_avail', '15', '可供投资者分配的利润', lambda y, l, pr: f"={l}16-{l}17", total=None)
g8.row('div', '16', '应付投资者利润', lambda y, l, pr: f"=MAX(0,{l}18)*{p('dividend')}")
g8.row('re_close', '17', '期末未分配利润', lambda y, l, pr: f"={l}18-{l}19", total=None)
assert g8.r == 21
g8.row('ebit', '18', '息税前利润（EBIT）', lambda y, l, pr: f"={l}8+{c6s}!{l}{R6['int']}", bold=True)
g8.row('ebitda', '19', '息税折旧摊销前利润（EBITDA）', lambda y, l, pr: f"={l}21+{c6s}!{l}{R6['dep']}+{c6s}!{l}{R6['amort']}")
g8.row('icr', '20', '利息备付率（ICR）',
       lambda y, l, pr: f"=IF('5-借款还本付息表'!{l}{R5['int_all']}>{p('tol')},{l}21/'5-借款还本付息表'!{l}{R5['int_all']},\"\")", total=None, fmt='0.000')
g8.row('dscr', '21', '偿债备付率（DSCR）',
       lambda y, l, pr: f"=IF('5-借款还本付息表'!{l}{R5['ds_cover']}>{p('tol')},({l}22-{l}13)/'5-借款还本付息表'!{l}{R5['ds_cover']},\"\")", total=None, fmt='0.000')
g8.row('reserve_cum', '22', '盈余公积累计', lambda y, l, pr: f"={pr}25+{l}17" if pr else f"={l}17", total=None)
g8.skip()
g8.note('利润总额 = 营业收入 − 税金及附加 − 总成本费用 + 补贴收入；应纳税所得额 = MAX(0, 利润总额 − 本年弥补亏损)；所得税不为负。')
# ICR/DSCR show three decimals so a 0.996 cover cannot read as 1.00 (FM-37).
g8.note('盈余公积只在弥补累计亏损后、净利润为正时提取；ICR = EBIT ÷ 当期应付利息；DSCR =（EBITDA − 所得税）÷ 当期应还本付息额，逐年计算。')
R8 = g8.rows

# ------------------------------------------------------------------ 9-投资现金流量表
c3 = "'3-流动资金估算表'"
c4 = "'4-折旧摊销表'"
c8 = "'8-利润和利润分配表'"
c2 = "'2-资金筹措与使用计划表'"
c5 = "'5-借款还本付息表'"


def payback_block(g, ws, flow_key, cum_key, label, tag, after_rows):
    helper = g.row(f'pb_{label}', '', f'回收年份判断（{tag}）',
                   lambda y, l, pr: f"=IF(AND({l}{g[cum_key]}>=0,{pr or 'C'}{g[cum_key]}<0),{l}${HDR}-1+ABS({pr or 'C'}{g[cum_key]})/{l}{g[flow_key]},\"\")",
                   total=None, fmt='0.00')
    return helper


ws = fresh('9-投资现金流量表')
title(ws, '项目投资现金流量表（融资前）')
header(ws)
g9 = Grid(ws)
g9.row('in', '1', '现金流入', lambda y, l, pr: f"=SUM({l}5:{l}10)", bold=True)
g9.row('rev', '1.1', '营业收入', lambda y, l, pr: f"={c7}!{l}{R7['rev']}")
g9.row('out', '1.2', '销项税额', lambda y, l, pr: f"={c7}!{l}{R7['out']}")
g9.row('sub', '1.3', '补贴收入', lambda y, l, pr: f"={c8}!{l}{R8['sub']}")
g9.row('rec_fa', '1.4', '回收固定资产余值', lambda y, l, pr: f"={c4}!{l}{R4['rec_fa']}")
g9.row('rec_ia', '1.5', '回收无形资产及其他资产余值', lambda y, l, pr: f"={c4}!{l}{R4['rec_ia']}")
g9.row('rec_wc', '1.6', '回收流动资金', lambda y, l, pr: f"={c3}!{l}{R3['wc']}*{yv('end', l)}")
g9.row('outflow', '2', '现金流出', lambda y, l, pr: f"=SUM({l}12:{l}18)", bold=True)
g9.row('ci', '2.1', '建设投资', lambda y, l, pr: f"={c2}!{l}{R2['ci']}")
g9.row('wc', '2.2', '流动资金', lambda y, l, pr: f"={c3}!{l}{R3['inc']}")
g9.row('oc', '2.3', '经营成本', lambda y, l, pr: f"={c6s}!{l}{R6['oc']}")
g9.row('vin', '2.4', '进项税额', lambda y, l, pr: f"={c7}!{l}{R7['in']}")
g9.row('vat', '2.5', '应纳增值税', lambda y, l, pr: f"={c7}!{l}{R7['vat']}")
g9.row('sur', '2.6', '税金及附加', lambda y, l, pr: f"={c7}!{l}{R7['sur']}")
g9.row('maint', '2.7', '维持运营投资', lambda y, l, pr: f"={p('maint')}*{yv('op', l)}")
assert g9.r == 19
g9.row('pre', '3', '所得税前净现金流量', lambda y, l, pr: f"={l}4-{l}11", bold=True)
g9.row('pre_cum', '', '累计所得税前净现金流量', lambda y, l, pr: f"={pr}20+{l}19" if pr else f"={l}19", total=None)
g9.row('adj_tax', '4', '调整所得税', lambda y, l, pr: f"=MAX(0,{c8}!{l}{R8['ebit']})*{p('income_tax')}")
g9.row('post', '5', '所得税后净现金流量', lambda y, l, pr: f"={l}19-{l}21", bold=True)
g9.row('post_cum', '', '累计所得税后净现金流量', lambda y, l, pr: f"={pr}23+{l}22" if pr else f"={l}22", total=None)
g9.row('pre_disc', '6', '所得税前折现净现金流量', lambda y, l, pr: f"={l}19/POWER(1+{p('ic_pre')},{l}${HDR})")
g9.row('pre_dcum', '', '累计所得税前折现净现金流量', lambda y, l, pr: f"={pr}25+{l}24" if pr else f"={l}24", total=None)
g9.row('post_disc', '7', '所得税后折现净现金流量', lambda y, l, pr: f"={l}22/POWER(1+{p('ic_post')},{l}${HDR})")
g9.row('post_dcum', '', '累计所得税后折现净现金流量', lambda y, l, pr: f"={pr}27+{l}26" if pr else f"={l}26", total=None)
assert g9.r == 28
payback_block(g9, ws, 'pre', 'pre_cum', 'pre_s', '税前静态', None)
payback_block(g9, ws, 'pre_disc', 'pre_dcum', 'pre_d', '税前动态', None)
payback_block(g9, ws, 'post', 'post_cum', 'post_s', '税后静态', None)
payback_block(g9, ws, 'post_disc', 'post_dcum', 'post_d', '税后动态', None)
g9.skip()
ws.cell(g9.r, 2, '评价指标').font = BOLD
g9.skip()
NOT_BACK = '"计算期内未回收"'
ind9 = {}
for key, label, formula, fmt in [
    ('npv_pre', '财务净现值（所得税前）', f"=NPV({p('ic_pre')},D19:{LAST_L}19)", NUM),
    ('irr_pre', '财务内部收益率（所得税前）', f"=IRR(D19:{LAST_L}19)", PCT),
    ('pb_pre_s', '静态投资回收期（所得税前，年）', f"=IF(COUNT(D28:{LAST_L}28)=0,{NOT_BACK},MIN(D28:{LAST_L}28))", '0.00'),
    ('pb_pre_d', '动态投资回收期（所得税前，年）', f"=IF(COUNT(D29:{LAST_L}29)=0,{NOT_BACK},MIN(D29:{LAST_L}29))", '0.00'),
    ('npv_post', '财务净现值（所得税后）', f"=NPV({p('ic_post')},D22:{LAST_L}22)", NUM),
    ('irr_post', '财务内部收益率（所得税后）', f"=IRR(D22:{LAST_L}22)", PCT),
    ('pb_post_s', '静态投资回收期（所得税后，年）', f"=IF(COUNT(D30:{LAST_L}30)=0,{NOT_BACK},MIN(D30:{LAST_L}30))", '0.00'),
    ('pb_post_d', '动态投资回收期（所得税后，年）', f"=IF(COUNT(D31:{LAST_L}31)=0,{NOT_BACK},MIN(D31:{LAST_L}31))", '0.00'),
]:
    ws.cell(g9.r, 2, label)
    c = ws.cell(g9.r, 4, formula)
    c.number_format = fmt
    ind9[key] = g9.r
    g9.skip()
g9.skip()
g9.note('时点约定：各年现金流按年末发生，第 1 年折现 1 期；FNPV = NPV(ic, 第1年…第n年)，与逐年折现行一致。')
g9.note('调整所得税 = MAX(0, 息税前利润) × 所得税率；本表不含借款流入、还本和利息。')
R9 = g9.rows
assert ind9['npv_pre'] > 31

# ------------------------------------------------------------------ 10-资本金现金流量表
ws = fresh('10-资本金现金流量表')
title(ws, '项目资本金现金流量表（融资后）')
header(ws)
g10 = Grid(ws)
c9 = "'9-投资现金流量表'"
g10.row('in', '1', '现金流入', lambda y, l, pr: f"={c9}!{l}4", bold=True)
g10.row('outflow', '2', '现金流出', lambda y, l, pr: f"=SUM({l}6:{l}14)", bold=True)
g10.row('eq', '2.1', '项目资本金', lambda y, l, pr: f"={c2}!{l}{R2['eq']}")
g10.row('prin', '2.2', '借款本金偿还', lambda y, l, pr: f"={c5}!{l}{R5['prin_all']}")
g10.row('int', '2.3', '借款利息支付', lambda y, l, pr: f"={c5}!{l}{R5['int_all']}")
g10.row('oc', '2.4', '经营成本', lambda y, l, pr: f"={c9}!{l}14")
g10.row('vin', '2.5', '进项税额', lambda y, l, pr: f"={c9}!{l}15")
g10.row('vat', '2.6', '应纳增值税', lambda y, l, pr: f"={c9}!{l}16")
g10.row('sur', '2.7', '税金及附加', lambda y, l, pr: f"={c9}!{l}17")
g10.row('tax', '2.8', '所得税', lambda y, l, pr: f"={c8}!{l}{R8['tax']}")
g10.row('maint', '2.9', '维持运营投资', lambda y, l, pr: f"={c9}!{l}18")
assert g10.r == 15
g10.row('net', '3', '净现金流量', lambda y, l, pr: f"={l}4-{l}5", bold=True)
g10.row('cum', '', '累计净现金流量', lambda y, l, pr: f"={pr}16+{l}15" if pr else f"={l}15", total=None)
g10.row('disc', '4', '折现净现金流量', lambda y, l, pr: f"={l}15/POWER(1+{p('ic_eq')},{l}${HDR})")
g10.row('dcum', '', '累计折现净现金流量', lambda y, l, pr: f"={pr}18+{l}17" if pr else f"={l}17", total=None)
payback_block(g10, ws, 'net', 'cum', 's', '静态', None)
payback_block(g10, ws, 'disc', 'dcum', 'd', '动态', None)
g10.skip()
ws.cell(g10.r, 2, '评价指标（所得税后）').font = BOLD
g10.skip()
ind10 = {}
for key, label, formula, fmt in [
    ('npv', '资本金财务净现值', f"=NPV({p('ic_eq')},D15:{LAST_L}15)", NUM),
    ('irr', '资本金财务内部收益率', f"=IRR(D15:{LAST_L}15)", PCT),
    ('pb_s', '静态投资回收期（年）', f"=IF(COUNT(D19:{LAST_L}19)=0,{NOT_BACK},MIN(D19:{LAST_L}19))", '0.00'),
    ('pb_d', '动态投资回收期（年）', f"=IF(COUNT(D20:{LAST_L}20)=0,{NOT_BACK},MIN(D20:{LAST_L}20))", '0.00'),
]:
    ws.cell(g10.r, 2, label)
    c = ws.cell(g10.r, 4, formula)
    c.number_format = fmt
    ind10[key] = g10.r
    g10.skip()
g10.skip()
g10.note('现金流出含资本金投入、借款还本付息、经营成本、税金和实际所得税；建设期利息已资本化，随借款本金偿还。')

# ------------------------------------------------------------------ 11-财务计划现金流量表
ws = fresh('11-财务计划现金流量表')
title(ws, '财务计划现金流量表')
header(ws)
g11 = Grid(ws)
g11.row('op', '1', '经营活动净现金流量', lambda y, l, pr: f"={l}5-{l}10", bold=True)
g11.row('op_in', '1.1', '现金流入', lambda y, l, pr: f"=SUM({l}6:{l}9)")
g11.row('rev', '1.1.1', '营业收入', lambda y, l, pr: f"={c9}!{l}5")
g11.row('out', '1.1.2', '销项税额', lambda y, l, pr: f"={c9}!{l}6")
g11.row('sub', '1.1.3', '补贴收入', lambda y, l, pr: f"={c9}!{l}7")
g11.row('oth_in', '1.1.4', '其他流入', lambda y, l, pr: "=0")
g11.row('op_out', '1.2', '现金流出', lambda y, l, pr: f"=SUM({l}11:{l}16)")
g11.row('oc', '1.2.1', '经营成本', lambda y, l, pr: f"={c9}!{l}14")
g11.row('vin', '1.2.2', '进项税额', lambda y, l, pr: f"={c9}!{l}15")
g11.row('vat', '1.2.3', '应纳增值税', lambda y, l, pr: f"={c9}!{l}16")
g11.row('sur', '1.2.4', '税金及附加', lambda y, l, pr: f"={c9}!{l}17")
g11.row('tax', '1.2.5', '所得税', lambda y, l, pr: f"={c8}!{l}{R8['tax']}")
g11.row('oth_out', '1.2.6', '其他流出', lambda y, l, pr: "=0")
g11.row('inv', '2', '投资活动净现金流量', lambda y, l, pr: f"={l}18-{l}19", bold=True)
g11.row('inv_in', '2.1', '现金流入', lambda y, l, pr: "=0")
g11.row('inv_out', '2.2', '现金流出', lambda y, l, pr: f"=SUM({l}20:{l}22)")
g11.row('ci', '2.2.1', '建设投资', lambda y, l, pr: f"={c9}!{l}12")
g11.row('maint', '2.2.2', '维持运营投资', lambda y, l, pr: f"={c9}!{l}18")
g11.row('wc', '2.2.3', '流动资金', lambda y, l, pr: f"={c9}!{l}13")
g11.row('fin', '3', '筹资活动净现金流量', lambda y, l, pr: f"={l}24-{l}30", bold=True)
g11.row('fin_in', '3.1', '现金流入', lambda y, l, pr: f"=SUM({l}25:{l}29)")
g11.row('eq', '3.1.1', '项目资本金投入', lambda y, l, pr: f"={c2}!{l}{R2['eq']}")
g11.row('lt', '3.1.2', '建设投资借款', lambda y, l, pr: f"={c2}!{l}{R2['lt']}")
g11.row('wcl', '3.1.3', '流动资金借款', lambda y, l, pr: f"={c2}!{l}{R2['wcl']}")
g11.row('st', '3.1.4', '短期借款', lambda y, l, pr: "=0")
g11.row('fin_oth', '3.1.5', '其他流入', lambda y, l, pr: "=0")
g11.row('fin_out', '3.2', '现金流出', lambda y, l, pr: f"=SUM({l}31:{l}34)")
g11.row('int', '3.2.1', '各种利息支出', lambda y, l, pr: f"={c5}!{l}{R5['int_all']}")
g11.row('prin', '3.2.2', '偿还债务本金', lambda y, l, pr: f"={c5}!{l}{R5['prin_all']}")
g11.row('div', '3.2.3', '应付利润（股利分配）', lambda y, l, pr: f"={c8}!{l}{R8['div']}")
g11.row('fin_oth_out', '3.2.4', '其他流出', lambda y, l, pr: "=0")
assert g11.r == 35
g11.row('surplus', '4', '净现金流量（盈余资金）', lambda y, l, pr: f"={l}4+{l}17+{l}23", bold=True)
g11.row('cum', '5', '累计盈余资金', lambda y, l, pr: f"={pr}36+{l}35" if pr else f"={l}35", total=None, bold=True)
g11.skip()
g11.note('财务生存能力看各年累计盈余资金是否非负；单年净现金流为负、但前期结余足以覆盖的，不构成资金链断裂。')
g11.note('建设期利息已资本化，不产生现金流；期末回收的余值和流动资金不是实际现金流入，不列入本表。')
R11 = g11.rows

# ------------------------------------------------------------------ 12-资产负债表
ws = fresh('12-资产负债表资产')
title(ws, '资产负债表')
header(ws)
g12 = Grid(ws)
c11 = "'11-财务计划现金流量表'"
g12.row('assets', '1', '资产', lambda y, l, pr: f"={l}5+{l}12+{l}13+{l}14", total=None, bold=True)
g12.row('ca', '1.1', '流动资产总额', lambda y, l, pr: f"=SUM({l}6:{l}11)", total=None)
# After the calculation period the working capital items fall to 0; the recovered working capital
# (9- row 1.6, booked in the last year) is held as cash from the following year on.
g12.row('cash', '1.1.1', '货币资金',
        lambda y, l, pr: (f"={c11}!{l}{R11['cum']}+{c3}!{l}{R3['cash']}"
                          + (f"+SUM({c9}!$D${R9['rec_wc']}:{pr}{R9['rec_wc']})" if pr else "")), total=None)
g12.row('ar', '1.1.2', '应收账款', lambda y, l, pr: f"={c3}!{l}{R3['ar']}", total=None)
g12.row('pre', '1.1.3', '预付账款', lambda y, l, pr: f"={c3}!{l}{R3['pre']}", total=None)
g12.row('inv', '1.1.4', '存货', lambda y, l, pr: f"={c3}!{l}{R3['inv']}", total=None)
g12.row('credit', '1.1.5', '待抵扣进项税（留抵）', lambda y, l, pr: f"={c7}!{l}{R7['credit']}", total=None)
g12.row('oth', '1.1.6', '其他流动资产', lambda y, l, pr: "=0", total=None)
g12.row('cip', '1.2', '在建工程',
        lambda y, l, pr: (f"=IF({l}${HDR}<={p('build')},SUM({c2}!$D${R2['ci']}:{l}{R2['ci']})+SUM({c2}!$D${R2['idc']}:{l}{R2['idc']})"
                          f"-SUM({c7}!$D${R7['fa_new']}:{l}{R7['fa_new']}),0)"), total=None)
g12.row('fa', '1.3', '固定资产净值', lambda y, l, pr: f"={c4}!{l}{R4['fa_net']}", total=None)
g12.row('ia', '1.4', '无形资产及其他资产净值', lambda y, l, pr: f"={c4}!{l}{R4['ia_net']}", total=None)
assert g12.r == 15
g12.row('le', '2', '负债及所有者权益', lambda y, l, pr: f"={l}22+{l}23", total=None, bold=True)
g12.row('cl', '2.1', '流动负债总额', lambda y, l, pr: f"=SUM({l}17:{l}20)", total=None)
g12.row('ap', '2.1.1', '应付账款', lambda y, l, pr: f"={c3}!{l}{R3['ap']}", total=None)
g12.row('adv', '2.1.2', '预收账款', lambda y, l, pr: f"={c3}!{l}{R3['adv']}", total=None)
g12.row('st', '2.1.3', '短期借款', lambda y, l, pr: "=0", total=None)
g12.row('wcl', '2.1.4', '流动资金借款', lambda y, l, pr: f"={c5}!{l}{R5['w_close']}", total=None)
g12.row('lt', '2.2', '长期借款', lambda y, l, pr: f"={c5}!{l}{R5['close']}", total=None)
g12.row('liab', '', '负债小计', lambda y, l, pr: f"={l}16+{l}21", total=None)
g12.row('eq', '2.3', '所有者权益', lambda y, l, pr: f"=SUM({l}24:{l}27)", total=None)
g12.row('cap', '2.3.1', '资本金', lambda y, l, pr: f"=SUM({c2}!$D${R2['eq']}:{l}{R2['eq']})", total=None)
g12.row('capres', '2.3.2', '资本公积', lambda y, l, pr: "=0", total=None)
g12.row('res', '2.3.3', '累计盈余公积', lambda y, l, pr: f"={c8}!{l}{R8['reserve_cum']}", total=None)
g12.row('re', '2.3.4', '累计未分配利润', lambda y, l, pr: f"={c8}!{l}{R8['re_close']}", total=None)
assert g12.r == 28
g12.row('lev', '', '资产负债率', lambda y, l, pr: f"=IF({l}4=0,0,{l}22/{l}4)", total=None, fmt=PCT)
g12.row('cr', '', '流动比率', lambda y, l, pr: f"=IF(AND({yv('op', l)}=1,{l}16>0),{l}5/{l}16,\"\")", total=None, fmt='0.00')
g12.row('qr', '', '速动比率', lambda y, l, pr: f"=IF(AND({yv('op', l)}=1,{l}16>0),({l}5-{l}9)/{l}16,\"\")", total=None, fmt='0.00')
g12.row('chk', '', '校核：资产−负债及所有者权益（应为 0）', lambda y, l, pr: f"={l}4-{l}15", total=None)
for col in range(1, FIRST + N):
    ws.cell(g12['chk'], col).fill = CHECK_FILL
g12.skip()
g12.note('资产负债表由各表数据自然形成，不设任何调平项：货币资金 = 累计盈余资金 + 流动资金中的现金（计算期结束后另加已回收的流动资金），未分配利润取自利润分配表。')
R12 = g12.rows

# ------------------------------------------------------------------ 13-财务评价指标汇总表
ws = fresh('13-财务评价指标汇总表')
ws['A1'] = '财务评价指标汇总表'
ws['A1'].font = TITLE
for i, h in enumerate(('类别', '指标名称', '单位', '数值', '判据', '结论'), start=1):
    c = ws.cell(2, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
ws.column_dimensions['B'].width = 36
ws.column_dimensions['D'].width = 14
ws.column_dimensions['E'].width = 14
ws.column_dimensions['F'].width = 40
c10 = "'10-资本金现金流量表'"
c12 = "'12-资产负债表资产'"
RANGE = lambda sheet, row: f"{sheet}!D{row}:{LAST_L}{row}"
rows13 = [
    ('盈利能力', '项目投资财务内部收益率（所得税前）', '%', f"={c9}!D{ind9['irr_pre']}", f"={p('ic_pre')}", 'ge', PCT),
    ('', '项目投资财务内部收益率（所得税后）', '%', f"={c9}!D{ind9['irr_post']}", f"={p('ic_post')}", 'ge', PCT),
    ('', '项目投资财务净现值（所得税前）', '万元', f"={c9}!D{ind9['npv_pre']}", '=0', 'ge', NUM),
    ('', '项目投资财务净现值（所得税后）', '万元', f"={c9}!D{ind9['npv_post']}", '=0', 'ge', NUM),
    ('', '项目资本金财务内部收益率', '%', f"={c10}!D{ind10['irr']}", f"={p('ic_eq')}", 'ge', PCT),
    ('', '项目资本金财务净现值', '万元', f"={c10}!D{ind10['npv']}", '=0', 'ge', NUM),
    ('', '静态投资回收期（所得税后）', '年', f"={c9}!D{ind9['pb_post_s']}", f"={p('payback_ref')}", 'le', '0.00'),
    ('', '动态投资回收期（所得税后）', '年', f"={c9}!D{ind9['pb_post_d']}", f"={p('calc')}", 'le', '0.00'),
    ('', '总投资收益率（ROI，运营期平均）', '%', f"=SUM({RANGE(c8, R8['ebit'])})/{p('op')}/'1-投资估算表'!$F$51", None, None, PCT),
    ('', '项目资本金净利润率（ROE，运营期平均）', '%', f"=SUM({RANGE(c8, R8['np'])})/{p('op')}/{c2}!$C${R2['eq']}", None, None, PCT),
    ('偿债能力', '利息备付率（ICR）最低值', '倍', f"=MIN({RANGE(c8, R8['icr'])})", f"={p('icr_ref')}", 'ge', '0.000'),
    ('', '利息备付率（ICR）平均值', '倍', f"=AVERAGE({RANGE(c8, R8['icr'])})", f"={p('icr_ref')}", 'ge', '0.000'),
    ('', '偿债备付率（DSCR）最低值', '倍', f"=MIN({RANGE(c8, R8['dscr'])})", f"={p('dscr_ref')}", 'ge', '0.000'),
    ('', '偿债备付率（DSCR）平均值', '倍', f"=AVERAGE({RANGE(c8, R8['dscr'])})", f"={p('dscr_ref')}", 'ge', '0.000'),
    ('', '资产负债率最高值', '%', f"=MAX({RANGE(c12, R12['lev'])})", None, None, PCT),
    ('', '流动比率最低值（运营期）', '倍', f"=MIN({RANGE(c12, R12['cr'])})", None, None, '0.00'),
    ('', '速动比率最低值（运营期）', '倍', f"=MIN({RANGE(c12, R12['qr'])})", None, None, '0.00'),
    ('财务生存能力', '累计盈余资金最低值', '万元', f"=MIN({RANGE(c11, R11['cum'])})", '=0', 'ge', NUM),
    ('不确定性', '盈亏平衡点（生产能力利用率）', '%', "='14-盈亏平衡分析'!D9", None, None, PCT),
    ('', '最敏感因素（所得税后 FIRR）', '', "='15-敏感性分析'!D33", None, None, 'General'),
]
for i, (cat, name, unit, value, crit, kind, fmt) in enumerate(rows13, start=3):
    ws.cell(i, 1, cat)
    ws.cell(i, 2, name)
    ws.cell(i, 3, unit)
    v = ws.cell(i, 4, value)
    v.number_format = fmt
    if crit is not None:
        e = ws.cell(i, 5, crit)
        e.number_format = fmt
    if kind == 'ge':
        ws.cell(i, 6, f'=IF(ISNUMBER(D{i}),IF(D{i}>=E{i},"达到判据","低于判据，须说明原因或调整方案"),"无法计算")')
    elif kind == 'le':
        ws.cell(i, 6, f'=IF(ISNUMBER(D{i}),IF(D{i}<=E{i},"不长于判据","长于判据，须说明原因"),"计算期内未回收")')
    elif name.startswith('盈亏平衡'):
        ws.cell(i, 6, f'="生产能力利用率达到"&TEXT(D{i},"0.00%")&"时盈亏平衡"')
    elif name.startswith('最敏感'):
        ws.cell(i, 6, '="临界点见敏感性分析表"')
    else:
        ws.cell(i, 6, '="按行业参数比较"')
for i in range(2, 3 + len(rows13)):
    for c in range(1, 7):
        ws.cell(i, c).border = BOX
note_row = 4 + len(rows13)
ws.cell(note_row, 1, '说明：判据引用基础数据表；ICR、DSCR 取还款期逐年值的最小值和平均值；结论列由公式生成，不手填。')

# ------------------------------------------------------------------ 14-盈亏平衡分析
ws = fresh('14-盈亏平衡分析')
ws['A1'] = '盈亏平衡分析表'
ws['A1'].font = TITLE
for i, h in enumerate(('序号', '项目', '单位', '数值', '说明'), start=1):
    c = ws.cell(2, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
ws.column_dimensions['B'].width = 30
ws.column_dimensions['D'].width = 14
ws.column_dimensions['E'].width = 44
LOADR = f"{c6s}!D{R6['load']}:{LAST_L}{R6['load']}"
K = f"MATCH(MAX({LOADR}),{LOADR},0)"
rows14 = [
    (1, '计算年份（达产年）', '年', f"=INDEX({c9}!D{HDR}:{LAST_L}{HDR},{K})", '生产负荷首次达到最高的年份'),
    (2, '年营业收入', '万元', f"=INDEX({c7}!D{R7['rev']}:{LAST_L}{R7['rev']},{K})", ''),
    (3, '年可变成本', '万元', f"=INDEX({c6s}!D{R6['var']}:{LAST_L}{R6['var']},{K})", ''),
    (4, '年固定成本', '万元', f"=INDEX({c6s}!D{R6['fix']}:{LAST_L}{R6['fix']},{K})", '含折旧、摊销和利息'),
    (5, '年税金及附加', '万元', f"=INDEX({c7}!D{R7['sur']}:{LAST_L}{R7['sur']},{K})", ''),
]
for i, (n, name, unit, f, note) in enumerate(rows14, start=4):
    ws.cell(i, 1, n)
    ws.cell(i, 2, name)
    ws.cell(i, 3, unit)
    ws.cell(i, 4, f).number_format = NUM if i > 4 else '0'
    ws.cell(i, 5, note)
ws['A9'] = 6
ws['B9'] = '盈亏平衡点（生产能力利用率）'
ws['C9'] = '%'
ws['D9'] = '=D7/(D5-D6-D8)'
ws['D9'].number_format = PCT
ws['E9'] = 'BEP = 年固定成本 ÷（年营业收入 − 年可变成本 − 年税金及附加）'
ws['A10'] = 7
ws['B10'] = '结论'
ws['D10'] = '="生产能力利用率达到"&TEXT(D9,"0.00%")&"时，项目达到盈亏平衡"'
ws['A12'] = '盈亏平衡试算表（与上式同口径；税金及附加按与收入同比例近似）'
ws['A12'].font = BOLD
heads = ('生产能力利用率', '营业收入', '可变成本', '税金及附加', '固定成本', '总成本费用及税金', '利润')
for i, h in enumerate(heads, start=1):
    c = ws.cell(13, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
for k in range(13):
    rr = 14 + k
    ws.cell(rr, 1, round(k * 0.1, 1)).number_format = '0%'
    ws.cell(rr, 2, f'=$D$5*A{rr}').number_format = NUM
    ws.cell(rr, 3, f'=$D$6*A{rr}').number_format = NUM
    ws.cell(rr, 4, f'=$D$8*A{rr}').number_format = NUM
    ws.cell(rr, 5, '=$D$7').number_format = NUM
    ws.cell(rr, 6, f'=C{rr}+D{rr}+E{rr}').number_format = NUM
    ws.cell(rr, 7, f'=B{rr}-F{rr}').number_format = NUM
chart = ScatterChart()
chart.title = '盈亏平衡分析'
chart.x_axis.title = '生产能力利用率'
chart.y_axis.title = '万元'
chart.style = 13
xs = Reference(ws, min_col=1, min_row=14, max_row=26)
for col, name in ((2, '营业收入'), (6, '总成本费用及税金')):
    s = Series(Reference(ws, min_col=col, min_row=14, max_row=26), xs, title=name)
    s.marker.symbol = 'none'
    chart.series.append(s)
chart.height, chart.width = 9, 16
ws.add_chart(chart, 'I3')

# ------------------------------------------------------------------ 15-敏感性分析
ws = fresh('15-敏感性分析')
ws['A1'] = '敏感性分析表（单因素，所得税后项目投资指标）'
ws['A1'].font = TITLE
for i, h in enumerate(('序号', '敏感因素', '变化幅度', 'FIRR（所得税后）', 'FNPV（所得税后，万元）', '敏感度系数（FIRR）'), start=1):
    c = ws.cell(3, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
ws.column_dimensions['B'].width = 22
ws.column_dimensions['D'].width = 16
ws.column_dimensions['E'].width = 18
ws.column_dimensions['F'].width = 16
FACTORS = [('建设投资', 'fi'), ('营业收入（售价）', 'fp'), ('经营成本', 'fc'), ('原材料燃料动力价格', 'fm')]
CHANGES = [-0.1, -0.05, 0.05, 0.1]
ENGINE0 = 50
BLOCK = 22
scen = [('基准方案', None, 0)] + [(f, k, ch) for f, k in FACTORS for ch in CHANGES]
eng_top = {}
# summary table
ws['B4'] = '基准方案'
ws['C4'] = 0
ws['C4'].number_format = '0%'
row = 5
summary_rows = {}
for idx, (fname, key, ch) in enumerate(scen):
    if key is None:
        summary_rows[idx] = 4
        continue
    if ch == CHANGES[0]:
        ws.cell(row, 1, FACTORS.index((fname, key)) + 1)
        ws.cell(row, 2, fname)
    ws.cell(row, 3, ch).number_format = '0%'
    summary_rows[idx] = row
    row += 1
for idx, (fname, key, ch) in enumerate(scen):
    top = ENGINE0 + idx * BLOCK
    eng_top[idx] = top
    sr = summary_rows[idx]
    ws.cell(sr, 4, f'=D{top + 1}').number_format = PCT
    ws.cell(sr, 5, f'=D{top + 2}').number_format = NUM
    if key is not None:
        ws.cell(sr, 6, f'=IF($D$4=0,"",(D{sr}-$D$4)/$D$4/C{sr})').number_format = '0.00'
# critical points
ws['A27'] = '临界点与敏感程度'
ws['A27'].font = BOLD
for i, h in enumerate(('序号', '敏感因素', '敏感度系数（+10%）', '临界点（FNPV=0 时的变化幅度，线性插值）', '|敏感度系数|'), start=1):
    c = ws.cell(28, i, h)
    c.font = BOLD
    c.fill = HEAD_FILL
for i, (fname, key) in enumerate(FACTORS):
    rr = 29 + i
    lo = summary_rows[1 + i * 4]
    hi = summary_rows[1 + i * 4 + 3]
    ws.cell(rr, 1, i + 1)
    ws.cell(rr, 2, f'=B{lo}')
    ws.cell(rr, 3, f'=F{hi}').number_format = '0.00'
    ws.cell(rr, 4, f'=IF(E{hi}=E{lo},"不敏感",-$E$4/((E{hi}-E{lo})/(C{hi}-C{lo})))').number_format = '0.00%'
    ws.cell(rr, 5, f'=ABS(C{rr})').number_format = '0.00'
ws['B33'] = '最敏感因素'
ws['D33'] = '=INDEX(B29:B32,MATCH(MAX(E29:E32),E29:E32,0))'
ws['B34'] = '校核：基准方案 FIRR − 投资现金流量表 FIRR（应为 0）'
ws['D34'] = f"=D4-{c9}!D{ind9['irr_post']}"
ws['D34'].fill = CHECK_FILL
ws['B35'] = '校核：基准方案 FNPV − 投资现金流量表 FNPV（应为 0）'
ws['D35'] = f"=E4-{c9}!D{ind9['npv_post']}"
ws['D35'].fill = CHECK_FILL
# spider data
ws['H3'] = '变化幅度'
for j, (fname, key) in enumerate(FACTORS):
    ws.cell(3, 9 + j, fname)
for k, ch in enumerate([-0.1, -0.05, 0, 0.05, 0.1]):
    rr = 4 + k
    ws.cell(rr, 8, ch).number_format = '0%'
    for j in range(len(FACTORS)):
        if ch == 0:
            ws.cell(rr, 9 + j, '=$D$4').number_format = PCT
        else:
            src = summary_rows[1 + j * 4 + CHANGES.index(ch)]
            ws.cell(rr, 9 + j, f'=D{src}').number_format = PCT
lc = LineChart()
lc.title = '敏感性分析（所得税后 FIRR）'
lc.y_axis.title = 'FIRR'
lc.x_axis.title = '变化幅度'
lc.add_data(Reference(ws, min_col=9, max_col=12, min_row=3, max_row=8), titles_from_data=True)
lc.set_categories(Reference(ws, min_col=8, min_row=4, max_row=8))
lc.height, lc.width = 9, 16
ws.add_chart(lc, 'H11')
ws.cell(ENGINE0 - 3, 1, '逐方案重算区（公式，勿手改）：每个方案按同一套模型口径重算所得税后项目净现金流量；建设投资变化同比例影响折旧摊销、余值和固定资产进项税。').font = BOLD
ws.cell(ENGINE0 - 2, 2, '年份')
for y in range(1, N + 1):
    ws.cell(ENGINE0 - 2, FIRST + y - 1, f"={c9}!{L(y)}{HDR}")

ENG_ROWS = ['factors', 'firr', 'fnpv', 'rev', 'out', 'oc', 'vin', 'fa_new', 'open', 'vat', 'credit', 'sur', 'da', 'sub',
            'adj_tax', 'wc', 'wc_inc', 'rec', 'ci', 'maint', 'cf']
for idx, (fname, key, ch) in enumerate(scen):
    t = eng_top[idx]
    R = {name: t + i for i, name in enumerate(ENG_ROWS)}
    label = fname if key is None else f"{fname} {int(ch * 100):+d}%"
    ws.cell(t, 1, idx)
    ws.cell(t, 2, f'方案：{label}')
    sr = summary_rows[idx]
    for j, (fn, fk) in enumerate(FACTORS):
        ws.cell(t, 3 + j * 2, fk)
    ws.cell(t, 4, f"=1+{'$C$' + str(sr) if key == 'fi' else '0'}")
    ws.cell(t, 6, f"=1+{'$C$' + str(sr) if key == 'fp' else '0'}")
    ws.cell(t, 8, f"=1+{'$C$' + str(sr) if key == 'fc' else '0'}")
    ws.cell(t, 10, f"=1+{'$C$' + str(sr) if key == 'fm' else '0'}")
    fi, fp, fc, fm = f'$D${t}', f'$F${t}', f'$H${t}', f'$J${t}'
    ws.cell(R['firr'], 2, '方案 IRR')
    ws.cell(R['firr'], 4, f"=IRR(D{R['cf']}:{LAST_L}{R['cf']})").number_format = PCT
    ws.cell(R['fnpv'], 2, '方案净现值')
    ws.cell(R['fnpv'], 4, f"=NPV({p('ic_post')},D{R['cf']}:{LAST_L}{R['cf']})").number_format = NUM
    defs = {
        'rev': ('营业收入', lambda l, pr: f"={c7}!{l}{R7['rev']}*{fp}"),
        'out': ('销项税额', lambda l, pr: f"={c7}!{l}{R7['out']}*{fp}"),
        'oc': ('经营成本', lambda l, pr: f"=({c6s}!{l}{R6['oc']}+({c6s}!{l}{R6['mat']}+{c6s}!{l}{R6['fuel']})*({fm}-1))*{fc}"),
        'vin': ('经营进项税额', lambda l, pr: f"={c7}!{l}{R7['in']}*{fc}*{fm}"),
        'fa_new': ('新增固定资产进项税', lambda l, pr: f"={c7}!{l}{R7['fa_new']}*{fi}"),
        'open': ('期初留抵', lambda l, pr: f"={pr}{R['credit']}" if pr else "=0"),
        'vat': ('应纳增值税', lambda l, pr: f"=MAX(0,{l}{R['out']}-{l}{R['vin']}-{l}{R['open']}-{l}{R['fa_new']})"),
        'credit': ('期末留抵', lambda l, pr: f"=MAX(0,-({l}{R['out']}-{l}{R['vin']}-{l}{R['open']}-{l}{R['fa_new']}))"),
        'sur': ('税金及附加', lambda l, pr: f"={l}{R['vat']}*{p('surcharge')}"),
        'da': ('折旧摊销', lambda l, pr: f"={c4}!{l}{R4['da']}*{fi}"),
        'sub': ('补贴收入', lambda l, pr: f"={c9}!{l}7"),
        'adj_tax': ('调整所得税', lambda l, pr: f"=MAX(0,{l}{R['rev']}-{l}{R['sur']}-{l}{R['oc']}-{l}{R['da']}+{l}{R['sub']})*{p('income_tax')}"),
        'wc': ('流动资金', lambda l, pr: f"={c3}!{l}{R3['wc_mf']}*{fc}*{fm}+{c3}!{l}{R3['wc_o']}*{fc}+{c3}!{l}{R3['wc_r']}*{fp}"),
        'wc_inc': ('流动资金增加额', lambda l, pr: (f"=({l}{R['wc']}-{pr}{R['wc']})*{yv('op', l)}" if pr
                                             else f"={l}{R['wc']}*{yv('op', l)}")),
        'rec': ('期末回收', lambda l, pr: f"=({c4}!{l}{R4['rec_fa']}+{c4}!{l}{R4['rec_ia']})*{fi}+{l}{R['wc']}*{yv('end', l)}"),
        'ci': ('建设投资', lambda l, pr: f"={c2}!{l}{R2['ci']}*{fi}"),
        'maint': ('维持运营投资', lambda l, pr: f"={c9}!{l}18"),
        'cf': ('所得税后净现金流量', lambda l, pr: (f"={l}{R['rev']}+{l}{R['out']}+{l}{R['sub']}+{l}{R['rec']}-{l}{R['ci']}-{l}{R['wc_inc']}"
                                              f"-{l}{R['oc']}-{l}{R['vin']}-{l}{R['vat']}-{l}{R['sur']}-{l}{R['maint']}-{l}{R['adj_tax']}")),
    }
    for name, (lab, fn) in defs.items():
        ws.cell(R[name], 2, lab)
        for y in range(1, N + 1):
            ws.cell(R[name], FIRST + y - 1, fn(L(y), L(y - 1) if y > 1 else None)).number_format = NUM
ws['A40'] = '说明：每个方案只改变一个因素，其余因素不变；临界点按 ±10% 两点线性插值估算，变化区间应结合项目实际判断是否可能发生。'

# ------------------------------------------------------------------ 项目概况、总结
ws = wb['项目概况']
ws['B9'] = "='1-投资估算表'!F51"
ws['B9'].number_format = NUM
ws['C9'] = '万元（公式取自投资估算表）'
ws['B11'] = '建设投资 40% 为资本金，60% 为长期借款（见基础数据表）'
ws['B12'] = '4.5%，等额本金，还款期 5 年（第 3—7 年）'
ws['A14'] = '说明：本模板为指定财务模板第二版（20261015），所有样例数据必须替换为当前项目数据并登记依据。'

ws = wb['总结']
ws['D5'] = '年内均匀提款时当年借款计半年息，建设期利息资本化计入借款余额和固定资产原值。'
ws['D7'] = '分项详细估算法，随生产负荷逐年计算、按增加额投入、期末回收；扩大指标法只作初算对照。'
ws['D13'] = '直接法：经营、投资、筹资三类活动；累计盈余资金不得为负；期末回收余值和流动资金不列入本表。'
ws['D16'] = '资产 = 负债 + 所有者权益，由各表自然形成，不设调平项；货币资金 = 累计盈余资金 + 流动资金中的现金（计算期结束后另加已回收的流动资金）。'
ws['D18'] = 'BEP = 固定成本 ÷（收入 − 可变成本 − 税金及附加），试算表与公式同口径；判断标准按行业参数说明。'
ws['D19'] = '逐方案重算区按同一模型口径重算，不手填结果；同时给出敏感度系数和临界点。'
ws['A21'] = '第二版修订（20261015）：修复第一版的资产负债表常数调平、折现时点不一致、敏感性手填、亏损弥补失效、错行引用、参数冲突等问题；详见 financial-modeling-method-contract.md 第六节。'

wb.calculation.fullCalcOnLoad = True
wb.save(DST)
print('saved', DST)
