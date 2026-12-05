#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
期权期货因子 · 单因子 IC/分位回测（研究用）

读取 报告/大盘择时/data/ 下缓存，构建候选因子并对沪深300/上证指数
未来 1/3/5/10 日收益做 Spearman IC、分位分组与逐年稳定性检验。
"""
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

DATA = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\大盘择时\data")
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)

def sp(a, b):
    """Spearman IC（秩相关，无需 scipy）"""
    m = a.notna() & b.notna()
    if int(m.sum()) < 30:
        return np.nan
    return a[m].rank().corr(b[m].rank())

# ---------- 载入 ----------
idx = pd.read_csv(DATA / "index_daily.csv")
idx["date"] = pd.to_datetime(idx["date"]).dt.date
basis = pd.read_csv(DATA / "basis_daily.csv")
basis["date"] = pd.to_datetime(basis["date"]).dt.date
opt = pd.read_csv(DATA / "option_daily.csv")
opt["date"] = pd.to_datetime(opt["date"]).dt.date
qvix = pd.read_csv(DATA / "qvix_daily.csv")
qvix["date"] = pd.to_datetime(qvix["date"]).dt.date

print("index tail:", idx.iloc[-1]["date"], "| basis tail:", basis.iloc[-1]["date"],
      "| opt tail:", opt.iloc[-1]["date"], "| opt sse_ok:", opt.get("sse_ok", pd.Series([0])).sum())

df = idx.copy()
df = df.merge(basis, on="date", how="left")
df = df.merge(opt, on="date", how="left")
df = df.merge(qvix, on="date", how="left", suffixes=("", "_q"))
df = df.sort_values("date").reset_index(drop=True)

# ---------- PCR 合成 ----------
sse_codes = [c for c in opt.columns if c.startswith("sse_") and c.endswith("_call_vol")]
underlyings = sorted({c.split("_")[1] for c in sse_codes})
print("SSE underlyings:", underlyings)
szse_codes = sorted({c.split("_")[1] for c in opt.columns if c.startswith("szse_") and c.endswith("_call_vol")})
print("SZSE underlyings:", szse_codes)

for u in underlyings:
    df[f"pcrv_{u}"] = df[f"sse_{u}_put_vol"] / df[f"sse_{u}_call_vol"]
    df[f"pcro_{u}"] = df[f"sse_{u}_put_oi"] / df[f"sse_{u}_call_oi"]
for u in szse_codes:
    df[f"pcrv_{u}"] = df[f"szse_{u}_put_vol"] / df[f"szse_{u}_call_vol"]
    df[f"pcro_{u}"] = df[f"szse_{u}_put_oi"] / df[f"szse_{u}_call_oi"]

# 全市场合成 PCR
putv = df[[f"sse_{u}_put_vol" for u in underlyings] + [f"szse_{u}_put_vol" for u in szse_codes]].sum(axis=1)
callv = df[[f"sse_{u}_call_vol" for u in underlyings] + [f"szse_{u}_call_vol" for u in szse_codes]].sum(axis=1)
puto = df[[f"sse_{u}_put_oi" for u in underlyings] + [f"szse_{u}_put_oi" for u in szse_codes]].sum(axis=1)
callo = df[[f"sse_{u}_call_oi" for u in underlyings] + [f"szse_{u}_call_oi" for u in szse_codes]].sum(axis=1)
df["pcrv_all"] = putv / callv
df["pcro_all"] = puto / callo

# ---------- 波动率 ----------
df["hs300"] = df["sh000300"]
df["sse_idx"] = df["sh000001"]
ret = df["hs300"].pct_change()
df["hv20"] = ret.rolling(20).std() * np.sqrt(252) * 100
df["iv_hv_gap"] = df["qvix_300etf"] - df["hv20"]
df["qvix300_pct"] = df["qvix_300etf"].rolling(252, min_periods=120).rank(pct=True) * 100
df["qvix300_chg5"] = df["qvix_300etf"] - df["qvix_300etf"].shift(5)
df["qvix_gap_50_300"] = df["qvix_50etf"] - df["qvix_300etf"]

# ---------- 期货派生 ----------
for p in ["if", "ih", "ic", "im"]:
    df[f"{p}_basis5"] = df[f"{p}_basis_ann"].rolling(5).mean()
    df[f"{p}_basis_chg5"] = df[f"{p}_basis_ann"] - df[f"{p}_basis_ann"].shift(5)
    df[f"{p}_oi_chg5"] = df[f"{p}_oi_total"] / df[f"{p}_oi_total"].shift(5) - 1
    df[f"{p}_vior"] = df[f"{p}_vol_total"] / df[f"{p}_oi_total"]
df["im_if_basis_spread"] = df["im_basis_ann"] - df["if_basis_ann"]
df["basis_disp_chg5"] = df["im_if_basis_spread"] - df["im_if_basis_spread"].shift(5)
df["hs300_ret5"] = df["hs300"] / df["hs300"].shift(5) - 1
df["hs300_ret20"] = df["hs300"] / df["hs300"].shift(20) - 1
df["oi_px_reson"] = np.sign(df["hs300_ret5"]) * df["if_oi_chg5"]
df["pcr300_chg5"] = df["pcrv_510300"] - df["pcrv_510300"].shift(5)

# ---------- 未来收益 ----------
for h in (1, 3, 5, 10):
    df[f"fwd{h}"] = df["hs300"].shift(-h) / df["hs300"] - 1
    df[f"fwd{h}_sh"] = df["sse_idx"].shift(-h) / df["sse_idx"] - 1

# ---------- 因子表 ----------
FACTORS = [
    ("IF年化基差", "if_basis_ann"),
    ("IF基差5日均", "if_basis5"),
    ("IF基差5日变化", "if_basis_chg5"),
    ("IC年化基差", "ic_basis_ann"),
    ("IM年化基差", "im_basis_ann"),
    ("IM-IF基差差", "im_if_basis_spread"),
    ("IM-IF基差差5日变化", "basis_disp_chg5"),
    ("PCR成交_全市场", "pcrv_all"),
    ("PCR成交_300ETF", "pcrv_510300"),
    ("PCR成交_50ETF", "pcrv_510050"),
    ("PCR成交_科创50", "pcrv_588000"),
    ("PCR持仓_300ETF", "pcro_510300"),
    ("PCR持仓_全市场", "pcro_all"),
    ("PCR300_5日变化", "pcr300_chg5"),
    ("QVIX300水平", "qvix_300etf"),
    ("QVIX300分位", "qvix300_pct"),
    ("QVIX300_5日变化", "qvix300_chg5"),
    ("IV-HV溢价", "iv_hv_gap"),
    ("QVIX50-300差", "qvix_gap_50_300"),
    ("IF持仓5日变化", "if_oi_chg5"),
    ("OI价格共振", "oi_px_reson"),
    ("IF成交持仓比", "if_vior"),
    ("沪深300_5日动量", "hs300_ret5"),
    ("沪深300_20日动量", "hs300_ret20"),
]

start_eval = df.index[df["date"] >= pd.Timestamp("2024-06-01").date()][0]
df_eval = df.iloc[start_eval:]
print(f"\n样本: {df_eval['date'].iloc[0]} ~ {df_eval['date'].iloc[-1]}, n={len(df_eval)}")

rows = []
for name, col in FACTORS:
    s = df[col]
    rec = {"因子": name, "col": col, "n": int(df_eval[col].notna().sum())}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(s, df[f"fwd{h}"])
    # 5日分位组
    sub = df_eval[[col, "fwd5"]].dropna()
    if len(sub) > 80:
        q = pd.qcut(sub[col], 5, labels=False, duplicates="drop")
        grp = sub.groupby(q)["fwd5"].mean() * 100
        rec["Q1%"] = grp.iloc[0] if len(grp) else np.nan
        rec["Q5%"] = grp.iloc[-1] if len(grp) else np.nan
        rec["Q5-Q1%"] = rec["Q5%"] - rec["Q1%"]
        rec["胜率5d"] = np.nan  # 占位
    # 逐年稳定性 IC5
    for yr in (2024, 2025, 2026):
        m = (pd.to_datetime(df_eval["date"]).dt.year == yr)
        rec[f"IC5_{yr}"] = sp(df_eval.loc[m, col], df_eval.loc[m, "fwd5"])
    # 同期相关（判断同步/领先）
    df["ret0"] = df["hs300"].pct_change()
    rec["同期相关"] = sp(df[col], df["ret0"])
    rows.append(rec)

res = pd.DataFrame(rows)
show = res.drop(columns=["col"]).copy()
for c in [c for c in show.columns if c.startswith("IC") or c.startswith("Q") or c == "同期相关"]:
    show[c] = show[c].round(3)
print("\n===== 单因子 IC / 分位回测（目标：沪深300） =====")
print(show.to_string(index=False))

# ---------- 相关性矩阵（去重参考） ----------
cols = [c for _, c in FACTORS if c in df.columns]
corr = df[cols].rank().corr().round(2)
print("\n===== 候选因子相关性（Spearman） =====")
print(corr.to_string())

df.to_csv(DATA / "factors_full.csv", index=False, encoding="utf-8-sig")
print("\nsaved -> factors_full.csv")
