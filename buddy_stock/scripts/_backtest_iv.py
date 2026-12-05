#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 ATM IV / 偏度因子，并测试复合评分变体"""
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

DATA = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\大盘择时\data")
pd.set_option("display.width", 240)
pd.set_option("display.max_columns", 60)

df = pd.read_csv(DATA / "factors_full2.csv")
df["date"] = pd.to_datetime(df["date"]).dt.date
iv = pd.read_csv(DATA / "iv300_daily.csv")
iv["date"] = pd.to_datetime(iv["date"]).dt.date
m = df.merge(iv[["date", "iv_call_atm", "iv_put_atm", "iv_atm", "skew25"]], on="date", how="left")

print("iv rows:", len(iv), "range:", iv['date'].min(), "~", iv['date'].max())
print("\niv describe:")
print(iv[["iv_call_atm", "iv_put_atm", "iv_atm", "skew25"]].describe().round(4).to_string())
print("\nATM call-put gap describe:")
gap = (iv["iv_put_atm"] - iv["iv_call_atm"]).dropna()
print(gap.describe().round(4).to_string())

ov = m.dropna(subset=["iv_atm", "qvix_300etf"])
print(f"\n共有时段 {len(ov)} 天, corr(iv_atm, qvix300) = {ov['iv_atm'].corr(ov['qvix_300etf']):.3f} (pearson)")
print(f"corr rank = {ov['iv_atm'].rank().corr(ov['qvix_300etf'].rank()):.3f} (spearman)")


def sp(a, b):
    msk = a.notna() & b.notna()
    if int(msk.sum()) < 30:
        return np.nan
    return a[msk].rank().corr(b[msk].rank())


def pct_rank(s, win=252, minp=120):
    return s.rolling(win, min_periods=minp).rank(pct=True) * 100


m["iv_atm_pct"] = pct_rank(m["iv_atm"])
m["iv_chg5"] = m["iv_atm"] - m["iv_atm"].shift(5)
m["skew_pct"] = pct_rank(m["skew25"])
m["skew_chg5"] = m["skew25"] - m["skew25"].shift(5)
m["putgap"] = m["iv_put_atm"] - m["iv_call_atm"]
m["putgap_pct"] = pct_rank(m["putgap"])

start = pd.Timestamp("2024-06-01").date()
ev = m[m["date"] >= start]

print("\n===== IV/偏度单因子 IC（2024-06起） =====")
rows = []
for name, col in [("ATM_IV水平分位", "iv_atm_pct"), ("ATM_IV_5日变化", "iv_chg5"),
                  ("偏度25水平分位", "skew_pct"), ("偏度25_5日变化", "skew_chg5"),
                  ("ATM看跌溢价分位", "putgap_pct"), ("ATM看跌溢价", "putgap")]:
    rec = {"因子": name}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(ev[col], ev[f"fwd{h}"])
        rec[f"IC{h}|上证"] = sp(ev[col], ev[f"fwd{h}_sh"])
    rows.append(rec)
print(pd.DataFrame(rows).round(3).to_string(index=False))

# ---- 复合变体 ----
W_V4 = {"z_qvix_pct": 1, "z_pcr300": 0.5, "z_pcr50": 0.5, "z_oi_reson": 1, "z_vior": 0.5, "z_basis_ic": 0.5}
# iv 百分位
m["z_iv_pct"] = m["iv_atm_pct"]
m["z_skew_pct"] = m["skew_pct"]
m["z_putgap_pct"] = m["putgap_pct"]
m["z_iv_chg5"] = pct_rank(m["iv_chg5"])

def build(weights):
    tot = sum(weights.values())
    s = sum(m[k] * w for k, w in weights.items() if k in m) / tot
    return s

m["V4"] = build(W_V4)
W6 = dict(W_V4); W6.pop("z_qvix_pct"); W6["z_iv_pct"] = 1.0
m["V6_IV替换"] = build(W6)
W7 = dict(W6); W7["z_skew_pct"] = 0.5
m["V7_加偏度"] = build(W7)
W8 = dict(W6); W8["z_putgap_pct"] = 0.5
m["V8_加看跌溢价"] = build(W8)
W9 = dict(W7); W9["z_iv_chg5"] = 0.5
m["V9_全量IV"] = build(W9)

print("\n===== 复合评分变体 IC =====")
rows = []
for mdl in ["V4", "V6_IV替换", "V7_加偏度", "V8_加看跌溢价", "V9_全量IV"]:
    rec = {"模型": mdl}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(m[mdl], m[f"fwd{h}"])
        rec[f"IC{h}|上证"] = sp(m[mdl], m[f"fwd{h}_sh"])
    for yr in (2025, 2026):
        msk = pd.to_datetime(m["date"]).dt.year == yr
        rec[f"IC5_{yr}"] = sp(m.loc[msk, mdl], m.loc[msk, "fwd5"])
    rows.append(rec)
tab = pd.DataFrame(rows)
print(tab.round(3).to_string(index=False))

# 选定模型10档
ev2 = m[m["date"] >= start].dropna(subset=["V7_加偏度", "fwd5"]).copy()
ev2["dec"] = pd.qcut(ev2["V7_加偏度"], 10, labels=False, duplicates="drop")
t = ev2.groupby("dec").agg(score=("V7_加偏度", "mean"), fwd5=("fwd5", "mean"), n=("fwd5", "size"))
t["fwd5%"] = (t["fwd5"] * 100).round(2)
print("\n===== V7 分档 -> 未来5日收益 =====")
print(t[["score", "fwd5%", "n"]].round(1).to_string())

# 最新值
last = m.dropna(subset=["V7_加偏度"]).iloc[-1]
print(f"\n最新 {last['date']}: V7={last['V7_加偏度']:.1f} | iv_atm={last['iv_atm']:.4f} pct={last['iv_atm_pct']:.1f} "
      f"| skew={last['skew25']:.3f} pct={last['skew_pct']:.1f} | pcr300={last['pcrv_510300']:.3f} "
      f"| pcr50={last['pcrv_510050']:.3f} | basis_ic={last['ic_basis_ann']:.2f}% | oi_reson={last['oi_px_reson']:.4f}")

m.to_csv(DATA / "factors_full3.csv", index=False, encoding="utf-8-sig")
print("\nsaved factors_full3.csv")
