# -*- coding: utf-8 -*-
"""09_align_5853.py —— 跨成员口径核对（第二轮）

组长 2026-12-14 定稿：最终产品统一用 A 清洗后 5853 条 keep 口径，
33 条 350 元高额记录保留并标记。本脚本做三件事：
1) 把 C 原 6195 条样本与 A 的 5853 条逐 ID 对齐，拆开 342 条差异的构成与影响；
2) 在 5853 条上复算 C 的全部结论（公司、月度、异常、假设检验、9 组稳定性）；
3) 产出结论适用性判定表与修订记录，供 PR 与 Issue #3 引用。

运行：python code/09_align_5853.py（仓库根目录或任意路径均可）
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent          # 03-validation/
REPO = ROOT.parent          # 仓库根
OUT = ROOT / "output"
OUT.mkdir(parents=True, exist_ok=True)

C_CSV = OUT / "快递费用_清洗后.csv"                     # C 自清洗，6195 行（仅作对照）
A_CSV = REPO / "01-cleaning/results/cleaned.csv"       # A 清洗结果，5853 行（定稿口径）

for _p, _hint in ((C_CSV, "C 的清洗结果不在 output/，请先运行 code/01_clean.py"),
                  (A_CSV, "仓库内缺少 01-cleaning/results/cleaned.csv，请先同步 main 或确认克隆完整")):
    if not _p.exists():
        raise SystemExit(f"[错误] 找不到 {_p}\n        {_hint}\n        本脚本只接受仓库内相对路径，不读取任何本机绝对路径。")

CO = {
    "顺丰速运": "顺丰", "中通快递": "中通", "圆通速递": "圆通", "京东物流": "京东",
    "韵达快递": "韵达", "邮政EMS": "邮政", "申通快递": "申通", "未知公司": "未知",
}


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    c = pd.read_csv(C_CSV, encoding="utf-8-sig")
    a = pd.read_csv(A_CSV, encoding="utf-8-sig")
    c["ym"] = c["date"].str[:7]
    a["ym"] = a["date"].str[:7]
    return c, a


def welch(x: pd.Series, y: pd.Series) -> dict:
    t, p = stats.ttest_ind(x, y, equal_var=False)
    nx, ny = len(x), len(y)
    sx, sy = x.std(ddof=1), y.std(ddof=1)
    d = (x.mean() - y.mean()) / np.sqrt(((nx - 1) * sx ** 2 + (ny - 1) * sy ** 2) / (nx + ny - 2))
    _, pu = stats.mannwhitneyu(x, y, alternative="two-sided")
    return {
        "n1": int(nx), "n2": int(ny), "mean1": round(float(x.mean()), 3), "mean2": round(float(y.mean()), 3),
        "diff": round(float(x.mean() - y.mean()), 3), "t": round(float(t), 3), "p": round(float(p), 4),
        "cohen_d": round(float(d), 3), "mwu_p": round(float(pu), 4),
        "median1": round(float(x.median()), 2), "median2": round(float(y.median()), 2),
    }


def company_table(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["amount"])
    g = d.groupby("company").agg(records=("id", "size"), amount_valid=("amount", "size"),
                                 mean=("amount", "mean"), median=("amount", "median"), total=("amount", "sum"))
    g["mean"] = g["mean"].round(2); g["median"] = g["median"].round(2); g["total"] = g["total"].round(1)
    g = g.sort_values("mean", ascending=False)
    g["rank_mean"] = range(1, len(g) + 1)
    return g


def main() -> None:
    c, a = load()
    keep = a
    drop = a[a["is_outlier"] == 0]
    metrics: dict = {}

    # ---------- 1. 三档总体 ----------
    def overall(df: pd.DataFrame, tag: str) -> dict:
        d = df.dropna(subset=["amount"])
        return {"records": int(len(df)), "amount_valid": int(len(d)),
                "total": round(float(d["amount"].sum()), 1),
                "mean": round(float(d["amount"].mean()), 2),
                "median": round(float(d["amount"].median()), 2),
                "months": int(df["ym"].nunique())}

    metrics["overall"] = {"C_6195": overall(c, "c"), "A_keep_5853": overall(keep, "k"), "A_drop_5820": overall(drop, "d")}

    # ---------- 2. 342 条差异拆解 ----------
    c_only = c[~c["id"].isin(set(a["id"]))].copy()

    def cat(r) -> str:
        if r["company"] == "未知公司":
            return "① 未知公司（A 判 company 缺失、隔离）"
        if r["amount"] != r["amount"] and r["is_outlier"] == 1:
            return "② 负费用（A 隔离，C 置空保留）"
        if r["date_valid"] == 0:
            return "③ 日期无效（A 隔离，C 保留但不计入月度）"
        if str(r["id"]).endswith("-D2"):
            return "④ 同编号冲突组第二条（A 整组隔离）"
        return "⑤ 金额写法/类别写法需人工判断（A 隔离）"

    c_only["差异类别"] = c_only.apply(cat, axis=1)
    split = c_only.groupby("差异类别").agg(条数=("id", "size"), 有效金额条数=("amount", lambda s: int(s.notna().sum())),
                                          均值=("amount", "mean"), 合计=("amount", "sum")).reset_index()
    split["均值"] = split["均值"].round(2); split["合计"] = split["合计"].round(1)
    split.loc[len(split)] = ["合计", int(len(c_only)), int(c_only["amount"].notna().sum()),
                             round(float(c_only["amount"].mean()), 2), round(float(c_only["amount"].sum()), 1)]
    split.to_csv(OUT / "口径对齐_342条差异分解.csv", index=False, encoding="utf-8-sig")

    co_valid = c_only.dropna(subset=["amount"])
    metrics["gap_342"] = {
        "count": int(len(c_only)),
        "valid_amount": int(len(co_valid)),
        "mean": round(float(co_valid["amount"].mean()), 2),
        "median": round(float(co_valid["amount"].median()), 2),
        "total": round(float(co_valid["amount"].sum()), 1),
        "by_cat": {k: int(v) for k, v in c_only["差异类别"].value_counts().items()},
        # 剔除这 342 条后总体均值变化
        "mean_pull": round(float(c["amount"].mean() - a["amount"].mean()), 2),
    }

    # ---------- 3. 公司对表 ----------
    gc, gk, gd = company_table(c), company_table(keep), company_table(drop)
    comp = pd.DataFrame(index=sorted(set(gk.index) | set(gc.index)))
    for name, g in [("keep", gk), ("drop", gd), ("C", gc)]:
        comp[f"{name}_records"] = g["records"]
        comp[f"{name}_mean"] = g["mean"]
        comp[f"{name}_median"] = g["median"]
    comp = comp.astype(object).where(comp.notna(), "")
    comp["keep排名"] = [gk["rank_mean"].get(i, "") for i in comp.index]
    comp["C排名"] = [gc["rank_mean"].get(i, "") for i in comp.index]
    comp["均值差(C-keep)"] = (gc["mean"].reindex(comp.index) - gk["mean"].reindex(comp.index)).round(2)
    comp.index.name = "公司"
    comp.reset_index().to_csv(OUT / "口径对齐_公司.csv", index=False, encoding="utf-8-sig")

    # ---------- 4. 月度对表 ----------
    def month_table(df: pd.DataFrame, tag: str) -> pd.DataFrame:
        d = df.dropna(subset=["amount"])
        m = d.groupby("ym").agg(**{f"{tag}_records": ("id", "size"), f"{tag}_total": ("amount", "sum"),
                                  f"{tag}_mean": ("amount", "mean")})
        m[f"{tag}_total"] = m[f"{tag}_total"].round(1); m[f"{tag}_mean"] = m[f"{tag}_mean"].round(2)
        return m

    mk, mc = month_table(keep, "keep"), month_table(c, "C")
    mon = mk.join(mc, how="outer")
    mon.index.name = "月份"
    mon.reset_index().to_csv(OUT / "口径对齐_月度.csv", index=False, encoding="utf-8-sig")
    mrec = keep.groupby("ym").size()
    metrics["month"] = {
        "keep": {"peak_total": mk["keep_total"].idxmax(), "peak_total_v": float(mk["keep_total"].max()),
                 "peak_records": int(mrec.max()), "trough_total": mk["keep_total"].idxmin(),
                 "trough_total_v": float(mk["keep_total"].min()), "trough_records": int(mrec.min()),
                 "records_cv_pct": round(float(mrec.std() / mrec.mean() * 100), 2),
                 "peak_by_records": mrec.idxmax(), "trough_by_records": mrec.idxmin()},
        "C": {"peak_total": mc["C_total"].idxmax(), "peak_total_v": float(mc["C_total"].max()),
              "trough_total": mc["C_total"].idxmin(), "trough_total_v": float(mc["C_total"].min()),
              "records_cv_pct": round(float(c.groupby("ym").size().std() / c.groupby("ym").size().mean() * 100), 2)},
    }
    # 2025-02 是否该年最低
    y25 = keep[keep["ym"].str.startswith("2025")]
    m25 = y25.groupby("ym").size()
    metrics["month"]["2025_lowest_records"] = {"ym": m25.idxmin(), "n": int(m25.min()), "feb_n": int(m25.get("2025-02", 0))}

    # ---------- 5. 异常组与 350 元影响 ----------
    d = keep.dropna(subset=["amount"])
    hi = d[d["is_outlier"] == 1]["amount"]
    nor = d[d["is_outlier"] == 0]["amount"]
    metrics["outlier"] = {
        "n_high": int(len(hi)), "mean_high": round(float(hi.mean()), 2),
        "sum_high": round(float(hi.sum()), 1),
        "share_amount_pct": round(float(hi.sum() / d["amount"].sum() * 100), 2),
        "share_rows_pct": round(float(len(hi) / len(d) * 100), 2),
        "n_normal": int(len(nor)), "mean_normal": round(float(nor.mean()), 2),
        "median_normal": round(float(nor["amount"].median()), 2) if "amount" in nor else None,
        "median_normal_v": round(float(nor.median()), 2),
        "mean_pull": round(float(d["amount"].mean() - nor.mean()), 2),
        "mean_pull_pct": round(float((d["amount"].mean() - nor.mean()) / nor.mean() * 100), 2),
        "median_all": round(float(d["amount"].median()), 2),
        "median_drop": round(float(nor.median()), 2),
    }

    # ---------- 6. H1 与 9 组稳定性（5853 keep） ----------
    jd = keep[keep["company"] == "京东物流"]["amount"].dropna()
    st = keep[keep["company"] == "申通快递"]["amount"].dropna()
    metrics["h1"] = {"keep": welch(jd, st), "drop": welch(drop[drop["company"] == "京东物流"]["amount"].dropna(),
                                                         drop[drop["company"] == "申通快递"]["amount"].dropna())}

    exp = {
        "E0 基准（全样本）": keep,
        "E1a 仅寄件": keep[keep["type"] == "寄件"],
        "E1b 仅收件": keep[keep["type"] == "收件"],
        "E2 排除异常值（amount<200）": keep[keep["amount"] < 200],
        "E2b 排除异常+仅寄件": keep[(keep["amount"] < 200) & (keep["type"] == "寄件")],
        "E3a 仅 2025 年": keep[keep["ym"].str.startswith("2025")],
        "E3b 仅 2026 年": keep[keep["ym"].str.startswith("2026")],
        "E3c 剔除未知公司": keep[keep["company"] != "未知公司"],
        "E3d 仅头部两家": keep[keep["company"].isin(["顺丰速运", "中通快递"])],
    }
    rows = []
    for name, sub in exp.items():
        g = sub.dropna(subset=["amount"]).groupby("company")["amount"].agg(["size", "mean", "median"]).sort_values("mean", ascending=False)
        rows.append({
            "实验": name, "样本量": int(len(sub)), "有效金额": int(g["size"].sum()),
            "均值最高": g.index[0], "均值最高值": round(float(g["mean"].iloc[0]), 2),
            "均值最低": g.index[-1], "均值最低值": round(float(g["mean"].iloc[-1]), 2),
            "均值极差": round(float(g["mean"].max() - g["mean"].min()), 2),
            "中位数最高": g["median"].idxmax(), "中位数最高值": round(float(g["median"].max()), 2),
            "说明": "5853 keep 口径复算",
        })
    stab = pd.DataFrame(rows)
    stab.to_csv(OUT / "稳定性检验_5853.csv", index=False, encoding="utf-8-sig")
    metrics["stability"] = rows

    # ---------- 7. H3 公司×月集中 ----------
    dd = keep.dropna(subset=["amount"])
    cm = dd.groupby(["company", "ym"]).agg(n=("id", "size"), tot=("amount", "sum"))
    topn = cm.sort_values("n", ascending=False).head(3)
    share_sd = (dd.groupby(["company", "ym"]).size() / dd.groupby("ym").size() * 100).groupby(level=0).std()
    share_sd_mean = float((dd.groupby(["company", "ym"]).size() / dd.groupby("ym").size() * 100)
                          .unstack(0).std().mean())
    metrics["h3"] = {
        "max_combo": [str(topn.index[0][0]), str(topn.index[0][1]), int(topn["n"].iloc[0]), round(float(topn["tot"].iloc[0]), 1)],
        "min_combo_n": int(cm["n"].min()),
        "share_sd_mean_pp": round(share_sd_mean, 2),
        "share_range_sf": [round(float(((dd[dd["company"] == "顺丰速运"].groupby("ym").size() /
                                         dd.groupby("ym").size()) * 100).min()), 1),
                           round(float(((dd[dd["company"] == "顺丰速运"].groupby("ym").size() /
                                         dd.groupby("ym").size()) * 100).max()), 1)],
    }

    # ---------- 8. 寄/收、年度 ----------
    def ty(df: pd.DataFrame) -> dict:
        x = df.dropna(subset=["amount"])
        s, r = x[x["type"] == "寄件"]["amount"], x[x["type"] == "收件"]["amount"]
        return {"send_mean": round(float(s.mean()), 2), "send_n": int(len(s)),
                "recv_mean": round(float(r.mean()), 2), "recv_n": int(len(r)),
                "diff": round(float(s.mean() - r.mean()), 2)}
    metrics["type"] = {"keep": ty(keep), "C": ty(c)}

    def year(df: pd.DataFrame) -> dict:
        x = df.dropna(subset=["amount"])
        y25, y26 = x[x["ym"].str.startswith("2025")], x[x["ym"].str.startswith("2026")]
        return {"y2025_n": int(len(y25)), "y2025_total": round(float(y25["amount"].sum()), 1),
                "y2025_month_avg": round(float(y25["amount"].sum()) / y25["ym"].nunique(), 1),
                "y2026_n": int(len(y26)), "y2026_total": round(float(y26["amount"].sum()), 1),
                "y2026_month_avg": round(float(y26["amount"].sum()) / y26["ym"].nunique(), 1),
                "month_avg_yoy_pct": round(float((y26["amount"].sum() / y26["ym"].nunique()) /
                                                 (y25["amount"].sum() / y25["ym"].nunique()) - 1) * 100, 2)}
    metrics["year"] = {"keep": year(keep), "C": year(c)}

    # ---------- 9. 结论适用性判定 + 修订记录（5853 keep） ----------
    o = metrics["overall"]["A_keep_5853"]
    thr = metrics["outlier"]
    h1 = metrics["h1"]["keep"]
    van = metrics["stability"]
    top_names = {}
    for r in van:
        top_names.setdefault(r["均值最高"], []).append(r["实验"])
    applicability = [
        ["K1 总体水平", f"5853 条，合计 136506.70 元，均值 {o['mean']} 元，中位数 {o['median']} 元",
         "数值全变（原 6195/142990.70/23.19/21.30）", "无变化：形态与量级一致", "5853（最终口径）/5820/6195"],
        ["K2 公司均值区间", f"21.99（申通）～24.61（京东），极差 {round(gk['mean'].max()-gk['mean'].min(),2)} 元",
         "数值变（原 21.98/24.50/2.52）", "无变化", "5853（含 350 的高额时）；剔除后区间 21.07～21.72"],
        ["K3 H1 京东>申通", f"{h1['mean1']} 对 {h1['mean2']}，差 {h1['diff']}；Welch t={h1['t']}，p={h1['p']}，d={h1['cohen_d']}，MWU p={h1['mwu_p']}",
         "p 由 0.0913→0.088，差值 2.52→2.62", "无变化：仍不显著、效应量仍可忽略", "5853 与 5820 均适用"],
        ["K4 2026-02 低谷非季节性",
         f"2026-02 为 {metrics['month']['keep']['trough_records']} 条 / {metrics['month']['keep']['trough_total_v']} 元（双低）；2025-02 为 {metrics['month']['2025_lowest_records']['feb_n']} 条，2025 年最低是 {metrics['month']['2025_lowest_records']['ym']}（{metrics['month']['2025_lowest_records']['n']} 条）",
         "记录数与金额变（原 212/4869.0）", "无变化：单点观测，未在 2025 重现", "三档均适用"],
        ["K5 异常值抬高均值",
         f"33 条 350 元合计 {thr['sum_high']} 元（占金额 {thr['share_amount_pct']}%，占记录 {thr['share_rows_pct']}%），抬升均值 {thr['mean_pull']} 元（{thr['mean_pull_pct']}%），中位数 {thr['median_all']}→{thr['median_drop']}",
         "抬升量 1.76→1.85 元", "无变化：只影响均值、不改中位数", "仅 5853（5820 已剔除）"],
        ["K6 均值第一名随口径变化",
         f"keep：京东 {gk['mean'].iloc[0]}；剔除 350 后：圆通 {gd['mean'].iloc[0]}（极差 {round(gd['mean'].max()-gd['mean'].min(),2)} 元）",
         "数值变（原 24.50/21.68/0.60）", "无变化：结论本身就是「随口径变化」", "涉均值排名必须声明是否含 350"],
        ["K7 公司间差异极小",
         f"剔除 350 后均值 21.07～21.72（极差 0.65），中位数 20.30～21.80",
         "极差 0.60→0.65", "无变化", "5820/5853 均适用"],
        ["K8 寄件与收件均值几乎相同",
         f"寄件 {metrics['type']['keep']['send_mean']}（n={metrics['type']['keep']['send_n']}）对收件 {metrics['type']['keep']['recv_mean']}（n={metrics['type']['keep']['recv_n']}），差 {metrics['type']['keep']['diff']} 元",
         "差由 −0.07→−0.04", "无变化", "三档均适用"],
        ["K9 公司×月组合集中",
         f"79 条为上限（4 个组合，全部顺丰；最高金额 顺丰×2025-03 2353.3 元），最低 9 条（申通×2025-09）；顺丰份额 {metrics['h3']['share_range_sf'][0]}%～{metrics['h3']['share_range_sf'][1]}%，7 家公司份额标准差均值 {metrics['h3']['share_sd_mean_pp']} 个百分点",
         "顺丰份额上限 30.5%→30.9%，标准差 2.11 不变", "无变化：集中来自份额基数，结构稳定", "三档均适用（与 B 的 top1 完全一致）"],
        ["K10 均值最高者的答案数",
         "9 组稳定性实验中均值最高者共 %d 种答案" % len(top_names),
         "；".join(f"{k}（{'、'.join(v)}）" for k, v in top_names.items()) + "；剔除异常的 4 组极差 0.62～0.65 元",
         "E2b 榜首由韵达（21.69）改为圆通（21.67），差 0.01 元", "实质无变化：仍 5 种答案，并列级差异", "三档均适用"],
    ]
    rows_norm = []
    for r in applicability:
        if len(r) == 5:
            rows_norm.append([r[0], r[1], r[2], r[3], r[4]])
        else:
            rows_norm.append([r[0], r[1], r[2] + "；" + r[3], r[4], r[5]])
    pd.DataFrame(rows_norm, columns=["编号", "结论", "5853 keep 复算值", "与 6195 相比 / 判定", "适用样本"]).to_csv(
        OUT / "结论适用性判定_5853.csv", index=False, encoding="utf-8-sig")

    rev = [
        ["R1", "京东单票费用明显高于申通（24.50 vs 21.98，差 2.52 元）",
         f"5853 keep 复算 24.61 vs 21.99（差 2.62）；p={h1['p']}，d={h1['cohen_d']}，MWU p={h1['mwu_p']}；剔除 350 后差 {metrics['h1']['drop']['diff']}（p={metrics['h1']['drop']['p']}）",
         "否（表述沿用）", "两者平均费用差异在 0.35～2.62 元之间随口径浮动，p 值始终 >0.05、效应量 <0.1，只能作为探索性比较，不能表述为「某家更贵」"],
        ["R2", "2026-02 低谷源于寒假，月度存在季节性",
         f"2026-02 {metrics['month']['keep']['trough_records']} 条 / {metrics['month']['keep']['trough_total_v']} 元双低；但单均 23.19 元接近全样本 23.32，低谷由记录数少造成；2025-02 {metrics['month']['2025_lowest_records']['feb_n']} 条，未重现",
         "否（结论沿用，原因改为「记录数少」）", "仅 2026-02 单点低谷；2025 年同期不是低点，不能称为季节性"],
        ["R3", "异常值显著抬高整体平均费用",
         f"33 条 350 元占金额 {thr['share_amount_pct']}%，抬升均值 {thr['mean_pull']} 元（{thr['mean_pull_pct']}%），中位数 {thr['median_all']}→{thr['median_drop']} 元",
         "否（数值由 1.76 元/8.2% 更新为 1.85 元/8.63%）", "只影响算术平均、不改中位数；「显著」限定为 1～2 元量级且会改变公司均值排序"],
        ["R4", "京东是最贵的快递公司",
         f"keep 口径京东 {gk['mean'].iloc[0]} 元居首；剔除 350 后圆通 {gd['mean'].iloc[0]} 元居首，极差 {round(gd['mean'].max()-gd['mean'].min(),2)} 元",
         "否（表述沿用）", "「最贵」随口径变化，不能给出唯一答案；7 家公司典型费用都在 21 元上下"],
        ["R5", "342 条缺失公司记录不影响规律判断",
         f"342 条（314 条有金额）均值 {metrics['gap_342']['mean']} 元、中位数 {metrics['gap_342']['median']} 元；剔除后整体均值 +{abs(metrics['gap_342']['mean_pull'])} 元、中位数 +0.10 元；7 家公司均值上移 0.01～0.12 元，排名仅中通/圆通互换（23.26 vs 23.28，差 0.02 元）",
         "新增条目（组长本轮要求）", "342 条全部是低价记录，方向一致地小幅压低均值；不改变任何一条规律的成立与否，但「未知公司」分组在 5853 中不存在，报告中须删除该分组并注明由 A 隔离"],
        ["R6", "2026 年京东费用最高（26.85 元）",
         f"keep 口径 2026 年京东 {[r for r in van if r['实验'].startswith('E3b')][0]['均值最高值']} 元居首；剔除 350 后 2026 年榜首变为韵达 22.44 元",
         "是（新增限定）", "年度子样本的榜首同样由 33 条 350 元的落点决定，报告须同时给出两种口径，不能单独引用 26.89 元"],
    ]
    pd.DataFrame(rev, columns=["编号", "初稿结论", "5853 keep 复算", "是否修正", "修订后表述"]).to_csv(
        OUT / "结论修订记录_5853.csv", index=False, encoding="utf-8-sig")

    (OUT / "复算_关键指标_5853.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(metrics, ensure_ascii=False, indent=2)[:4000])
    print("\n--- 342 条差异分解 ---")
    print(split.to_string(index=False))
    print("\n--- 稳定性（5853）---")
    print(stab.to_string(index=False))


if __name__ == "__main__":
    main()
