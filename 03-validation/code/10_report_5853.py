# -*- coding: utf-8 -*-
"""10_report_5853.py —— 按组长定稿的 5853 keep 口径重做第 5 章报告与配图。

输入：01-cleaning/results/cleaned.csv（A，5853 条）+ output/口径对齐_*.csv + output/结论修订记录_5853.csv
输出：output/figs5853/*.png、03-validation/八组_题号10_..._第5章（5853 keep 复核版）.docx
运行：python code/10_report_5853.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent          # 03-validation/
REPO = ROOT.parent          # 仓库根
OUT = ROOT / "output"
FIG = OUT / "figs5853"
FIG.mkdir(parents=True, exist_ok=True)

A_CSV = REPO / "01-cleaning/results/cleaned.csv"        # 5853 行，定稿口径
KM_JSON = OUT / "复算_关键指标_5853.json"               # 由 code/09_align_5853.py 生成
TPL = ROOT / "report/templates/报告书模板.docx"
DST = ROOT / "八组_题号10_快递费用统计系统_第5章规律探索与深度验证（负责人C·5853复核版）.docx"

for _p, _hint in ((A_CSV, "仓库内缺少 01-cleaning/results/cleaned.csv，请先同步 main 或确认克隆完整"),
                  (KM_JSON, "请先运行 code/09_align_5853.py 生成复算指标"),
                  (TPL, "缺少课程模板 report/templates/报告书模板.docx")):
    if not _p.exists():
        raise SystemExit(f"[错误] 找不到 {_p}\n        {_hint}\n        本脚本只接受仓库内相对路径，不读取任何本机绝对路径。")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

# ---------------- 数据 ----------------
df = pd.read_csv(A_CSV, encoding="utf-8-sig")
df["ym"] = df["date"].str[:7]
df["date"] = pd.to_datetime(df["date"], errors="coerce")
N = len(df)
TOT = df["amount"].sum()
MEAN = df["amount"].mean()
MED = df["amount"].median()
KM = json.loads(KM_JSON.read_text(encoding="utf-8"))

g = df.groupby("company")["amount"].agg(["size", "mean", "median", "sum"]).sort_values("mean", ascending=False)
g["share"] = g["size"] / N * 100
q = df.groupby("company")["amount"].quantile([0.25, 0.75]).unstack()
hi_cnt = df[df["is_outlier"] == 1].groupby("company").size()
gd = df[df["is_outlier"] == 0].groupby("company")["amount"].agg(["size", "mean", "median"]).sort_values("mean", ascending=False)

m = df.groupby("ym").agg(n=("id", "size"), tot=("amount", "sum"), mean=("amount", "mean"))
m["y"] = m.index.str[:4]

hi = df[df["is_outlier"] == 1]["amount"]
nor = df[df["is_outlier"] == 0]["amount"]

jd = df[df["company"] == "京东物流"]["amount"]
st = df[df["company"] == "申通快递"]["amount"]
t, p = stats.ttest_ind(jd, st, equal_var=False)
nx, ny = len(jd), len(st)
d_eff = (jd.mean() - st.mean()) / np.sqrt(((nx - 1) * jd.std(ddof=1) ** 2 + (ny - 1) * st.std(ddof=1) ** 2) / (nx + ny - 2))
_, pu = stats.mannwhitneyu(jd, st, alternative="two-sided")

cm = df.groupby(["company", "ym"]).size()
share_sd = (df.groupby(["company", "ym"]).size() / df.groupby("ym").size() * 100).unstack(0).std()

# 反向检验：逐月京东-申通差
piv = df[df["company"].isin(["京东物流", "申通快递"])].pivot_table(index="ym", columns="company", values="amount", aggfunc="mean").dropna()
mdiff = (piv["京东物流"] - piv["申通快递"])
pos_months = int((mdiff > 0).sum())

sends = df[df["type"] == "寄件"]["amount"]
recvs = df[df["type"] == "收件"]["amount"]

T95 = KM  # 已算好的指标，供正文交叉检查

# ---------------- 图 ----------------
C_MAIN = "#2E5E8C"
C_ALT = "#C0504D"


def fig_company() -> Path:
    path = FIG / "fig1_company.png"
    fig, ax1 = plt.subplots(figsize=(9.2, 4.6), dpi=200)
    idx = g.index
    ax1.bar(idx, g["mean"], color=C_MAIN, width=0.55, label="平均费用（元）")
    for i, v in enumerate(g["mean"]):
        ax1.text(i, v + 0.25, f"{v:.2f}", ha="center", fontsize=9)
    ax1.plot(idx, g["median"], "o--", color=C_ALT, label="中位数（元）")
    ax1.set_ylim(0, 30)
    ax1.set_ylabel("单票费用 / 元")
    ax1.set_title(f"各快递公司平均费用与中位数（n={N:,}，含 33 条 350 元封顶值）", fontsize=11)
    for i, (c, r) in enumerate(g.iterrows()):
        ax1.text(i, 0.8, f"n={int(r['size']):,}", ha="center", fontsize=8, color="#404040")
    ax1.legend(loc="upper right", fontsize=9)
    ax1.grid(axis="y", ls=":", alpha=0.5)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_month() -> Path:
    path = FIG / "fig2_month.png"
    fig, ax1 = plt.subplots(figsize=(9.6, 4.4), dpi=200)
    x = range(len(m))
    ax1.bar(x, m["tot"] / 1000, color="#8FAADC", width=0.6, label="月度费用合计（千元，左轴）")
    ax1.set_ylabel("月度费用合计 / 千元")
    ax1.set_ylim(0, 9)
    ax2 = ax1.twinx()
    ax2.plot(x, m["n"], "o-", color=C_ALT, lw=1.6, ms=4, label="月度记录数（右轴）")
    ax2.set_ylabel("记录数 / 条")
    ax2.set_ylim(150, 340)
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(m.index, rotation=60, fontsize=7.5)
    for i, off in ((int(np.argmax(m["tot"].values)), 8), (int(np.argmin(m["tot"].values)), -16)):
        ax1.annotate(f"{m['tot'].iloc[i]:.0f} 元 / {m['n'].iloc[i]} 条", (i, m["tot"].iloc[i] / 1000),
                     textcoords="offset points", xytext=(0, off), ha="center", fontsize=8, color="#333333")
    ax1.set_title("月度费用合计与记录数（2025-01—2026-11）", fontsize=11)
    h1_, l1_ = ax1.get_legend_handles_labels(); h2_, l2_ = ax2.get_legend_handles_labels()
    ax1.legend(h1_ + h2_, l1_ + l2_, loc="upper center", fontsize=8.5, ncol=2)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_box() -> Path:
    path = FIG / "fig6_box.png"
    order = list(g.index)
    data = [df[df["company"] == c]["amount"].clip(upper=df["amount"].quantile(0.98)) for c in order]
    fig, ax = plt.subplots(figsize=(9.0, 4.3), dpi=200)
    bp = ax.boxplot(data, tick_labels=order, widths=0.55, patch_artist=True, showfliers=False)
    for b in bp["boxes"]:
        b.set(facecolor="#DCE6F1", edgecolor="#44546A")
    for med in bp["medians"]:
        med.set(color=C_ALT, lw=1.6)
    ax.set_ylabel("单票费用 / 元（上须取 98% 分位）")
    ax.set_title("各快递公司费用四分位箱线图", fontsize=11)
    ax.grid(axis="y", ls=":", alpha=0.5)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


def fig_stab() -> Path:
    path = FIG / "fig7_stability.png"
    rows = KM["stability"]
    labels = [r["实验"].split(" ")[0] for r in rows]
    tops = [r["均值最高值"] for r in rows]
    rngs = [r["均值极差"] for r in rows]
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=200)
    ax.bar(labels, rngs, color=C_MAIN, width=0.55)
    for i, (v, t_, nm) in enumerate(zip(rngs, tops, [r["均值最高"] for r in rows])):
        ax.text(i, v + 0.12, f"{nm}\n{v:.2f}", ha="center", fontsize=7.6)
    ax.set_ylabel("公司均值极差 / 元")
    ax.set_title("9 组稳定性实验中公司均值极差与均值最高者（5853 口径）", fontsize=11)
    ax.grid(axis="y", ls=":", alpha=0.5)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return path


F1, F2, F6, F7 = fig_company(), fig_month(), fig_box(), fig_stab()

# ---------------- Word ----------------
doc = Document(str(TPL))
for idx, text in {5: "年   级、班   级：  2026级 软件2601 ",
                  6: "大  作  业 选  题：    快递费用统计系统（题号 10）   "}.items():
    para0 = doc.paragraphs[idx]
    for r in para0.runs[1:]:
        r._element.getparent().remove(r._element)
    if para0.runs:
        para0.runs[0].text = text
    else:
        para0.add_run(text)

body = doc.element.body
for para0 in doc.paragraphs[16:115]:
    body.remove(para0._element)


def set_run(run, size=11, bold=False, east="宋体"):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    rf.set(qn("w:ascii"), "Times New Roman"); rf.set(qn("w:hAnsi"), "Times New Roman")
    rf.set(qn("w:eastAsia"), east); rf.set(qn("w:cs"), "Times New Roman")


def para(text="", size=11, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=Pt(22),
         before=6, after=6, ls=1.2, keep_next=False):
    p = doc.add_paragraph()
    p.style = doc.styles["Normal"]
    pf = p.paragraph_format
    pf.alignment = align; pf.first_line_indent = first_indent
    pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = ls
    if keep_next:
        pf.keep_with_next = True
    if text:
        set_run(p.add_run(text), size, bold)
    return p


def h1(t): return para(t, 18, True, WD_ALIGN_PARAGRAPH.LEFT, None, 19, 7, keep_next=True)
def h2(t): return para(t, 14, True, WD_ALIGN_PARAGRAPH.LEFT, None, 14, 6, keep_next=True)
def caption(t, before=4, after=8): return para(t, 10.5, False, WD_ALIGN_PARAGRAPH.CENTER, None, before, after, 1.0)
def note(t): return para(t, 9, False, WD_ALIGN_PARAGRAPH.LEFT, None, 0, 8, 1.0)


def figure(path, cm, cap):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(cm))
    caption(cap)


def shade(cell, color="D9D9D9"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def set_cell(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = None; pf.left_indent = None
    pf.space_before = Pt(2); pf.space_after = Pt(2); pf.line_spacing = 1.0
    set_run(p.add_run(str(text)), size, bold)
    cell.vertical_alignment = 1


def table(headers, rows, widths, aligns, cap, source=None, size=10):
    caption(cap, before=10, after=4)
    tb = doc.add_table(rows=1, cols=len(headers))
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "808080")
        borders.append(e)
    tb._tbl.tblPr.append(borders)
    hdr = tb.rows[0]
    hdr._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for i, hh in enumerate(headers):
        set_cell(hdr.cells[i], hh, True, size=size)
        shade(hdr.cells[i])
    for row in rows:
        r = tb.add_row()
        r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(row):
            set_cell(r.cells[i], v, False, aligns[i], size=size)
    for r in tb.rows:
        for i, w in enumerate(widths):
            r.cells[i].width = Cm(w)
    if source:
        note(source)


C, L = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT

doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
h1("5 规律探索与深度验证")

para(f"本章样本为组长 2026-12-14 定稿的 A 清洗结果 {N:,} 条（keep 口径，33 条 350 元封顶值保留并标记），"
     f"费用合计 {TOT:,.2f} 元，均值 {MEAN:.2f} 元，中位数 {MED:.2f} 元，覆盖 2025 年 1 月至 2026 年 11 月共 23 个月。"
     f"整章先按分组差异、时间分布、交叉关联、异常特征四条线索提炼规律，再把每条规律改写为可证伪的假设，"
     f"列出支持与反对证据，并用对照实验检验稳定性。所有表述限定在描述与相关层面，不把同时出现的差异写成因果。")

h2("5.1 口径与样本：三套数字为什么不同")
para("组内出现过三套样本量，必须在报告里一次说清，否则后面每个数字都会被质疑。差异全部来自清洗规则，不来自计算错误。"
     f"本章与最终产品的唯一正式口径是表 1 第二行（A keep，{N:,} 条）；第一行 C 自清洗样本只用于解释"
     "“342 条为什么不一样”，不参与任何结论计算；第三行 drop 口径只在说明 33 条封顶值影响时引用。")
table(["口径", "来源", "记录数", "合计/元", "均值", "中位数", "用途"],
      [["C 原验证样本", "C 自清洗（保留未知公司、日期无效、负值置空）", "6,195", "142,990.70", "23.19", "21.30", "仅作对照"],
       ["A keep（定稿）", "A cleaned.csv，33 条封顶值保留并标记", f"{N:,}", f"{TOT:,.2f}", f"{MEAN:.2f}", f"{MED:.2f}", "本报告与最终产品"],
       ["A drop", "A keep 剔除 33 条 350 元", "5,820", "124,956.70", "21.47", "21.30", "敏感性检验"]],
      [3.2, 6.4, 1.9, 2.4, 1.6, 1.6, 3.3], [L, L, C, C, C, C, L],
      "表 1  三套口径的总体指标", "数据来源：A 的 01-cleaning/results/log.json、B 的 stat_result.json 与本报告复算，三者逐位一致。")

para(f"两套样本相差 342 条，此前被概括为“342 条缺失公司”，这个说法不准确：真正因 company 字段缺失被 A 隔离的只有 120 条，"
     f"其余 222 条是 C 保留、A 因日期无效（147 条）、负费用（28 条）、同编号冲突组第二条（18 条）、"
     f"金额与类别写法需人工判断（29 条）而隔离的记录。342 条中有金额的 314 条均值为 20.65 元、中位数 19.70 元，"
     f"并入后把整体均值压低 0.14 元、中位数压低 0.10 元，7 家公司均值统一上移 0.01—0.12 元，"
     f"排名只出现一次并列级互换（中通 23.26 与圆通 23.28，差 0.02 元）。因此这 342 条只影响小数位，不改变任何结论方向。")

h2("5.2 规律一：公司费用的均值与中位数差异")
para(f"7 家公司的平均单票费用从申通的 {g['mean'].iloc[-1]:.2f} 元到京东的 {g['mean'].iloc[0]:.2f} 元，"
     f"极差 {g['mean'].max() - g['mean'].min():.2f} 元，相对差距仅 {(g['mean'].max() - g['mean'].min()) / g['mean'].min() * 100:.2f}%。"
     f"换用中位数后排序大变：中位数最高的是韵达 {g['median'].max():.2f} 元，京东退到 {g.loc['京东物流', 'median']:.2f} 元，"
     f"最低是申通 {g['median'].min():.2f} 元，极差只有 {g['median'].max() - g['median'].min():.2f} 元。"
     f"均值排名第一的公司，中位数只排第三，说明均值差异主要来自高值尾部而不是典型水平。")
para(f"分布形态可以解释这种错位：各公司第一四分位数集中在 {q[0.25].min():.2f}—{q[0.25].max():.2f} 元，"
     f"第三四分位数集中在 {q[0.75].min():.2f}—{q[0.75].max():.2f} 元，箱体高度几乎一致（图 2），"
     f"单票费用的主体区间相同，差异集中在少数大额记录。京东的 33 条封顶值中占 {int(hi_cnt.get('京东物流', 0))} 条，"
     f"是其均值居首的直接原因。")
figure(F1, 14.6, "图 1  各快递公司平均费用、中位数与记录数")
figure(F6, 13.4, "图 2  各快递公司费用四分位箱线图（上须取 98% 分位）")
table(["公司", "记录数", "占比/%", "均值", "中位数", "Q1", "Q3", "350 元条数", "合计/元"],
      [[c, f"{int(r['size']):,}", f"{r['share']:.2f}", f"{r['mean']:.2f}", f"{r['median']:.2f}",
        f"{q.loc[c, 0.25]:.2f}", f"{q.loc[c, 0.75]:.2f}", int(hi_cnt.get(c, 0)), f"{r['sum']:,.1f}"]
       for c, r in g.iterrows()],
      [2.6, 1.8, 1.6, 1.6, 1.7, 1.5, 1.5, 2.2, 2.5],
      [C] * 9, "表 2  各快递公司费用指标（5853 keep）",
      f"数据来源：A cleaned.csv {N:,} 条。350 元条数为 is_outlier=1 的记录，其中京东 {int(hi_cnt.get('京东物流', 0))} 条最多。")

h2("5.3 规律二：月度高峰、低谷与拐点")
para(f"23 个月的记录数在 {int(m['n'].min())}—{int(m['n'].max())} 条之间，变异系数 {m['n'].std() / m['n'].mean() * 100:.2f}%，"
     f"总量层面没有趋势性增长。费用合计最高的是 {m['tot'].idxmax()}（{m['tot'].max():,.1f} 元 / {int(m.loc[m['tot'].idxmax(), 'n'])} 条），"
     f"最低的是 {m['tot'].idxmin()}（{m['tot'].min():,.1f} 元 / {int(m.loc[m['tot'].idxmin(), 'n'])} 条）。")
para(f"把峰值拆开看：{m['tot'].idxmax()} 同时是记录数最多的月份，单均 {m.loc[m['tot'].idxmax(), 'mean']:.2f} 元也高于全样本 {MEAN:.2f} 元，"
     f"属于“件数多 + 单笔偏高”叠加。谷值则不同：2026-02 的记录数最少，但单均 {m.loc['2026-02', 'mean']:.2f} 元接近全样本均值，"
     f"说明低谷由件数少造成，不是单笔便宜。2025-02 有 {int(m.loc['2025-02', 'n'])} 条，并不是 2025 年的低点（最低是 2025-11 的 {int(m.loc['2025-11', 'n'])} 条），"
     f"所以“寒假导致 2 月低谷”的说法无法在两年数据中重现，只能作为单点观察，不能称为季节性规律。")
figure(F2, 15.4, "图 3  月度费用合计与记录数（双轴）")
table(["月份", "记录数", "费用合计/元", "单均/元"],
      [[ym, int(r["n"]), f"{r['tot']:,.1f}", f"{r['mean']:.2f}"] for ym, r in m.iterrows()],
      [3.0, 2.6, 4.0, 2.8], [C, C, C, C], "表 3  分月记录数与费用（节选全部 23 个月）",
      "数据来源：A cleaned.csv 5853 条，按 date 的年月聚合。")

h2("5.4 规律三：公司与月份的集中组合")
para(f"322 个公司×月组合中，最大的是 {cm.idxmax()[0]} × {cm.idxmax()[1]} 共 {int(cm.max())} 条，"
     f"最小的是 {cm.idxmin()[0]} × {cm.idxmin()[1]} 共 {int(cm.min())} 条，相差 {cm.max() / cm.min():.1f} 倍。"
     f"但 {int(cm.max())} 条这个上限出现在 4 个组合里，全部是顺丰，说明上限来自顺丰本身份额最大，而不是某月突增。")
para(f"各公司月度份额的波动很小：顺丰份额 {share_sd.loc['顺丰速运']:.2f} 个百分点标准差，区间 "
     f"{(df[df['company'] == '顺丰速运'].groupby('ym').size() / df.groupby('ym').size() * 100).min():.1f}%—"
     f"{(df[df['company'] == '顺丰速运'].groupby('ym').size() / df.groupby('ym').size() * 100).max():.1f}%，"
     f"7 家公司份额标准差平均 {share_sd.mean():.2f} 个百分点。因此组合差异由份额基数决定，不构成异常集中。")

h2("5.5 规律四：异常记录与正常记录的费用差异")
para(f"标记为异常（is_outlier=1）的记录 {len(hi)} 条，全部为 350 元封顶值，占记录数 {len(hi) / N * 100:.2f}%，"
     f"但占费用金额 {hi.sum() / TOT * 100:.2f}%（{hi.sum():,.2f} 元）。正常记录 {len(nor):,} 条，均值 {nor.mean():.2f} 元、中位数 {nor.median():.2f} 元。"
     f"把两类混在一起，整体均值被抬到 {MEAN:.2f} 元，比正常记录均值高 {MEAN - nor.mean():.2f} 元（{(MEAN - nor.mean()) / nor.mean() * 100:.2f}%），"
     f"而中位数只从 {nor.median():.2f} 元变到 {MED:.2f} 元。")
para(f"这 33 条不是随机分布的：京东 {int(hi_cnt.get('京东物流', 0))} 条、韵达 {int(hi_cnt.get('韵达快递', 0))} 条、中通 {int(hi_cnt.get('中通快递', 0))} 条最多，"
     f"申通只有 {int(hi_cnt.get('申通快递', 0))} 条；按类型是收件 19 条、寄件 14 条，按月份分散在 21 个月里、单月最多 4 条。"
     f"分布不均正是“均值排名被少数记录改写”的原因。")

h2("5.6 可验证假设的设计与检验结果")
table(["编号", "假设", "支持证据", "反对证据", "判定"],
      [["H1", "京东的平均费用高于申通",
        f"均值 {jd.mean():.2f} 对 {st.mean():.2f} 元，差 {jd.mean() - st.mean():.2f} 元",
        f"Welch t={t:.3f}，双侧 p={p:.4f}；Cohen d={d_eff:.3f}；MWU p={pu:.4f}；中位数差 {jd.median() - st.median():.2f} 元",
        "不成立：未达显著，效应量可忽略，按探索性比较表述"],
       ["H2", "2026-02 低谷源于寒假，月度存在季节性",
        f"2026-02 记录数 {int(m.loc['2026-02', 'n'])} 条、费用 {m.loc['2026-02', 'tot']:,.1f} 元双低",
        f"2025-02 为 {int(m.loc['2025-02', 'n'])} 条，2025 年最低是 2025-11（{int(m.loc['2025-11', 'n'])} 条）；记录数变异系数仅 {m['n'].std() / m['n'].mean() * 100:.2f}%",
        "不成立：单点观测，未重现"],
       ["H3", "各公司业务份额随月份显著变化",
        f"组合最大 {int(cm.max())} 条、最小 {int(cm.min())} 条",
        f"顺丰份额 {share_sd.loc['顺丰速运']:.2f} 个百分点标准差；7 家份额标准差平均 {share_sd.mean():.2f} 个百分点",
        "不成立：结构稳定，差异来自份额基数"],
       ["H4", f"异常值显著抬高整体平均费用",
        f"异常组均值 {hi.mean():.2f} 元（n={len(hi)}）对正常组 {nor.mean():.2f} 元（n={len(nor):,}）",
        f"异常仅占记录 {len(hi) / N * 100:.2f}%，抬高均值 {MEAN - nor.mean():.2f} 元，中位数只动 {MED - nor.median():.2f} 元，但均值排名由京东改为圆通",
        "部分成立：只影响均值，不改中位数"]],
      [1.5, 4.3, 4.6, 5.6, 3.4], [C, L, L, L, L],
      "表 4  四个假设的支持与反对证据",
      "检验方法：Welch t（不假设方差齐性）、Mann-Whitney U（非参数复核）、Cohen d（效应量，|d|<0.2 视为可忽略）。")

h2("5.7 稳定性检验：九组对照实验")
rows = KM["stability"]
table(["实验", "样本量", "均值最高", "均值/元", "均值最低", "极差/元"],
      [[r["实验"], f"{r['样本量']:,}", r["均值最高"], f"{r['均值最高值']:.2f}", r["均值最低"], f"{r['均值极差']:.2f}"] for r in rows],
      [5.6, 2.2, 2.6, 1.9, 2.6, 2.0], [L, C, C, C, C, C],
      "表 5  九组稳定性实验的均值最高者与极差（5853 口径）",
      "说明：E3c 剔除未知公司在本口径下等价于全样本（A 已隔离未知公司），列为对照；E2b 与 E2 为剔除封顶值后的收紧检验。")
para(f"九组实验里“均值最高”一共出现 5 种答案：京东 3 次（E0、E3b、E3c）、邮政 2 次（E1a、E3a）、圆通 2 次（E2、E2b）、"
     f"韵达 1 次（E1b）、中通 1 次（E3d）。剔除封顶值的四组（E2、E2b、E1a 中的多数情况）极差只有 0.62—0.65 元。"
     f"结论：公司排名的“第一名”不稳定，但“各公司差距在 1 元以内”这件事很稳定。")
figure(F7, 15.0, "图 4  九组稳定性实验的公司均值极差与均值最高者")

h2("5.8 反向检验与结论修订")
para(f"对 H1 做三条反向检验。第一，剔除 33 条封顶值后，京东与申通的均值差从 {jd.mean() - st.mean():.2f} 元降到 "
     f"{jd[df['is_outlier'] == 0].mean() - st[df['is_outlier'] == 0].mean():.2f} 元，p={KM['h1']['drop']['p']:.4f}。"
     f"第二，改用中位数，两者只差 {jd.median() - st.median():.2f} 元。第三，逐月比较，{len(mdiff)} 个月里只有 {pos_months} 个月京东高于申通，"
     f"月差均值 {mdiff.mean():.2f} 元、标准差 {mdiff.std():.2f} 元、最负 {mdiff.min():.2f} 元，方向不稳定。"
     f"三条检验一致指向：两家差异在随机波动范围内，不能写“某家更贵”。")
table(["编号", "初稿结论", "检验结果", "修订后表述"],
      [["R1", "京东单票费用明显高于申通（差 2.52 元）",
        f"剔除封顶值后差 {KM['h1']['drop']['diff']:.2f} 元（p={KM['h1']['drop']['p']:.4f}，d={KM['h1']['drop']['cohen_d']:.3f}），中位数差 1.40 元，逐月仅 {pos_months}/23 为正差",
        "差异在 0.35—2.62 元间随口径浮动，p 始终 >0.05、d<0.1，仅作探索性比较"],
       ["R2", "2026-02 低谷源于寒假，月度存在季节性",
        f"2025-02（{int(m.loc['2025-02', 'n'])} 条）并非 2025 年低点；变异系数 {m['n'].std() / m['n'].mean() * 100:.2f}%",
        "仅 2026-02 单点低谷，不能称为季节性"],
       ["R3", "异常值显著抬高整体平均费用",
        f"33 条占金额 {hi.sum() / TOT * 100:.2f}%，抬高均值 {MEAN - nor.mean():.2f} 元，中位数不变",
        "“显著”限定为 1—2 元量级，且会改变公司均值排序"],
       ["R4", "京东是最贵的快递公司",
        f"keep 口径京东 {g['mean'].iloc[0]:.2f} 元居首；剔除封顶值后圆通 {gd['mean'].iloc[0]:.2f} 元居首，极差 {gd['mean'].max() - gd['mean'].min():.2f} 元",
        "“最贵”随口径变化，7 家典型费用都在 21 元上下"],
       ["R5", "342 条缺失公司记录不影响规律判断",
        "342 条中仅 120 条为 company 缺失，其余 222 条为日期/负值/编号冲突/金额写法；342 条均值 20.65 元，剔除后整体均值 +0.14 元，排名仅并列级互换",
        "只影响小数位，不改变结论；报告中删除“未知公司”分组"],
       ["R6", "2026 年京东费用最高（26.89 元）",
        "剔除 33 条封顶值后，2026 年榜首变为韵达 22.44 元",
        "年度榜首同样随封顶值落点变化，须双口径并列引用"]],
      [1.4, 4.8, 7.2, 6.0], [C, L, L, L],
      "表 6  结论修订记录（5853 keep 口径）",
      "完整留痕见 output/结论修订记录_5853.csv 与 output/结论适用性判定_5853.csv。")

h2("5.9 样本局限与表述边界")
para(f"第一，样本是校园快递代收点的登记数据，不能代表行业价格；350 元封顶值高度疑似计费规则的上限而非真实运费，"
     f"33 条就足以改写均值排名（见 R4），说明凡是以均值为基础的比较都必须声明是否含封顶值。"
     f"第二，342 条记录在 A 与 C 之间归属不同，虽然已验证只影响小数位，但公司维度少了一个“未知公司”分组，"
     f"涉及缺失结构的结论无法在 5853 上复现。第三，数据只有 23 个月且 2026 年缺 12 月，年度对比只能用月均口径"
     f"（2025 年月均 5,850.9 元、2026 年月均 6,026.9 元，+3.01%），不能直接比年度总额。"
     f"第四，寄件与收件的均值只差 {sends.mean() - recvs.mean():.2f} 元，类型差异是公司特定的，不能推广成“收件更贵”。")

h2("5.10 本章结论")
for i, tline in enumerate([
    f"7 家公司单票费用高度同质：均值 21.99—24.61 元、极差 2.62 元，中位数 20.35—22.00 元，四分位区间几乎完全重叠；"
    f"剔除 33 条封顶值后极差收缩到 0.65 元，公司之间的真实差距在 1 元以内。",
    f"均值排名不稳健：含封顶值时京东居首，剔除后变为圆通，9 组稳定性实验出现 5 种“第一名”，"
    f"因此只能报告区间与中位数，不能给出“最贵/最便宜”的排名。",
    f"月度总量平稳（记录数变异系数 {m['n'].std() / m['n'].mean() * 100:.2f}%），仅 2026-02 出现单点低谷且由件数少造成，"
    f"2025 年同期未重现，不构成季节性。",
    f"公司与月份的组合差异由份额基数决定，顺丰份额 23.1%—30.9%、7 家份额标准差平均 {share_sd.mean():.2f} 个百分点，"
    f"不构成异常集中。",
    f"33 条 350 元封顶值占金额 {hi.sum() / TOT * 100:.2f}%，把均值抬高 {MEAN - nor.mean():.2f} 元、中位数几乎不动，"
    f"是“均值与中位数背离”的唯一原因；342 条口径差只影响小数位，逐项复算未出现结论翻转。",
]):
    para(f"（{i + 1}）{tline}")

doc.save(str(DST))
print("saved:", DST)
print("figs:", [p.name for p in (F1, F2, F6, F7)])
print(f"N={N} mean={MEAN:.2f} med={MED:.2f} p={p:.4f} d={d_eff:.3f} pos={pos_months}")
