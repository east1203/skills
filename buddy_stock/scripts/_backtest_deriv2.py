#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
期权期货因子 · 复合评分构建与检验（研究用）

在 _backtest_deriv.py 产出的 factors_full.csv 基础上：
1) 统一评估窗口(2024-06起)重算单因子 IC（目标：沪深300 与 上证指数）
2) 候选因子做滚动252日分位变换，构建多组复合评分，比较效果
3) 检验复合评分分位分组收益、逐年稳定性、简单仓位策略表现
"""
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

DATA = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\大盘择时\data")
pd.set_option("display.width", 240)
pd.set_option("display.max_columns", 60)

df = pd.read_csv(DATA / "factors_full.csv")
df["date"] = pd.to_datetime(df["date"]).dt.date
df = df.sort_values("date").reset_index(drop=True)


def sp(a, b):
    m = a.notna() & b.notna()
    if int(m.sum()) < 30:
        return np.nan
    return a[m].rank().corr(b[m].rank())


def pct_rank(s, win=252, minp=120):
    return s.rolling(win, min_periods=minp).rank(pct=True) * 100


# ============ 1. 单因子 IC（评估窗口，双目标） ============
start = pd.Timestamp("2024-06-01").date()
ev = df[df["date"] >= start].copy().reset_index(drop=True)

CANDS = {
    "QVIX分位": ("qvix_300etf", +1),
    "QVIX5d变化": ("qvix300_chg5", +1),
    "QVIX水平": ("qvix_300etf", +1),
    "PCR300成交": ("pcrv_510300", +1),
    "PCR50成交": ("pcrv_510050", +1),
    "PCR全市场": ("pcrv_all", +1),
    "PCR300持仓": ("pcro_510300", -1),
    "OI价格共振": ("oi_px_reson", +1),
    "IF成交持仓比": ("if_vior", +1),
    "IF持仓5日变化": ("if_oi_chg5", +1),
    "IF年化基差": ("if_basis_ann", +1),
    "IC年化基差": ("ic_basis_ann", +1),
    "IM年化基差": ("im_basis_ann", +1),
    "IF基差变化5d": ("if_basis_chg5", +1),
}

print("===== 单因子 IC（2024-06起，双目标） =====")
rows = []
for name, (col, sgn) in CANDS.items():
    rec = {"因子": name, "方向(先验)": sgn}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(ev[col], ev[f"fwd{h}"])
        rec[f"IC{h}|上证"] = sp(ev[col], ev[f"fwd{h}_sh"])
    rec["IC5_25"] = sp(ev.loc[pd.to_datetime(ev['date']).dt.year == 2025, col],
                      ev.loc[pd.to_datetime(ev['date']).dt.year == 2025, "fwd5"])
    rec["IC5_26"] = sp(ev.loc[pd.to_datetime(ev['date']).dt.year == 2026, col],
                      ev.loc[pd.to_datetime(ev['date']).dt.year == 2026, "fwd5"])
    rows.append(rec)
ic_tab = pd.DataFrame(rows)
for c in ic_tab.columns[2:]:
    ic_tab[c] = ic_tab[c].round(3)
print(ic_tab.to_string(index=False))

# ============ 2. 复合评分 ============
# 因子->观测值（取负号前），变换为滚动分位后乘以符号
FACTOR_DEF = {
    "qvix_pct": ("qvix_300etf", +1),      # 期权IV分位：高波动率=恐慌→反向看多
    "pcr300": ("pcrv_510300", +1),        # 期权PCR：认沽/认购偏高=恐慌→反向
    "pcr50": ("pcrv_510050", +1),
    "oi_reson": ("oi_px_reson", +1),      # 增仓上涨=多头进场；增仓下跌=空头进场
    "vior": ("if_vior", +1),              # 期指活跃度/情绪
    "basis_ic": ("ic_basis_ann", +1),     # IC基差（贴水深浅）
    "qvix_chg5": ("qvix300_chg5", +1),    # IV 5日变化（情绪缓和/升温）
}

parts = {}
for k, (col, sgn) in FACTOR_DEF.items():
    parts[k] = pct_rank(df[col]) if col != "qvix_300etf" else pct_rank(df[col])
    parts[k] = parts[k] * sgn
parts = pd.DataFrame(parts)
for k in parts:
    df[f"z_{k}"] = parts[k]

MODELS = {
    "V1_全量": {"qvix_pct": 1, "pcr300": 1, "pcr50": 1, "oi_reson": 1, "vior": 1, "basis_ic": 1, "qvix_chg5": 1},
    "V2_核心5": {"qvix_pct": 1, "pcr300": 1, "oi_reson": 1, "vior": 1, "basis_ic": 1},
    "V3_三重": {"qvix_pct": 1, "pcr300": 1, "oi_reson": 1},
    "V4_加PCR50": {"qvix_pct": 1, "pcr300": 0.5, "pcr50": 0.5, "oi_reson": 1, "vior": 0.5, "basis_ic": 0.5},
    "V5_无基差": {"qvix_pct": 1, "pcr300": 1, "oi_reson": 1, "vior": 1, "qvix_chg5": 0.5},
}

print("\n===== 复合评分 IC 对比 =====")
rows = []
for mname, w in MODELS.items():
    score = sum(df[f"z_{k}"] * wt for k, wt in w.items()) / sum(w.values())
    df[f"score_{mname}"] = score
    rec = {"模型": mname}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(score, df[f"fwd{h}"])
        rec[f"IC{h}|上证"] = sp(score, df[f"fwd{h}_sh"])
    rows.append(rec)
ic2 = pd.DataFrame(rows)
for c in ic2.columns[1:]:
    ic2[c] = ic2[c].round(3)
print(ic2.to_string(index=False))

# ============ 3. 最优模型细节检验 ============
# 用评估窗口内 IC5 综合（沪深300 + 上证）选模型
ic2["综合"] = (ic2["IC5"] + ic2["IC5|上证"]) / 2
best = ic2.loc[ic2["综合"].abs().idxmax(), "模型"]
if "V2" in ic2.sort_values("综合", ascending=False)["模型"].iloc[0]:
    best = ic2.sort_values("综合", ascending=False)["模型"].iloc[0]
print(f"\n>>> 选定模型: {best}")
df["score"] = df[f"score_{best}"]

# 分位分组（按分数10档，评估窗口）
ev2 = df[df["date"] >= start].dropna(subset=["score", "fwd5"]).copy()
ev2["dec"] = pd.qcut(ev2["score"], 10, labels=False, duplicates="drop")
tab = ev2.groupby("dec").agg(score=("score", "mean"), fwd5=("fwd5", "mean"),
                             fwd5_sh=("fwd5_sh", "mean"), n=("fwd5", "size"))
tab["fwd5%"] = tab["fwd5"] * 100
tab["fwd5_sh%"] = tab["fwd5_sh"] * 100
print("\n===== 复合评分10档 -> 未来5日平均收益 =====")
print(tab[["score", "fwd5%", "fwd5_sh%", "n"]].round(2).to_string())

# 逐年IC
print("\n===== 复合评分 逐年IC5 =====")
for yr in (2024, 2025, 2026):
    m = pd.to_datetime(df["date"]).dt.year == yr
    print(f"{yr}: IC5={sp(df.loc[m,'score'], df.loc[m,'fwd5']):+.3f}  "
          f"IC5上证={sp(df.loc[m,'score'], df.loc[m,'fwd5_sh']):+.3f}  n={int((m & df['score'].notna()).sum())}")

# ============ 4. 简单仓位策略 ============
def backtest(score, ret_next, th=(75, 55, 45, 25)):
    """score>=75 满仓1.0; 55-75 0.8; 45-55 0.5; 25-45 0.2; <25 空仓"""
    pos = pd.Series(0.0, index=score.index)
    pos[score >= th[0]] = 1.0
    pos[(score >= th[1]) & (score < th[0])] = 0.8
    pos[(score >= th[2]) & (score < th[1])] = 0.5
    pos[(score >= th[3]) & (score < th[2])] = 0.2
    # 信号t收盘 → t+1收益
    pnl = pos.shift(1) * ret_next
    nav = (1 + pnl.fillna(0)).cumprod()
    return pnl, nav, pos


df["ret_next"] = df["hs300"].shift(-1) / df["hs300"] - 1
mask = df["date"] >= start
sub = df[mask].copy()
# 注意：fwd5 是 t→t+5，这里用 t+1 日收益验证，更贴近实盘
pnl, nav, pos = backtest(sub["score"], sub["ret_next"])
bh = (1 + sub["ret_next"].fillna(0)).cumprod()
def stats(nav, pnl, label):
    total = nav.iloc[-1] - 1
    n = len(pnl)
    ann = (1 + total) ** (252 / n) - 1
    peak = nav.cummax()
    dd = (nav / peak - 1).min()
    win = (pnl > 0).mean()
    sharpe = pnl.mean() / (pnl.std() + 1e-9) * np.sqrt(252)
    print(f"{label}: 累计{total*100:+.1f}% 年化{ann*100:+.1f}% 最大回撤{dd*100:.1f}% 日胜率{win*100:.0f}% Sharpe{sharpe:.2f} 平均仓位{pos.mean():.2f}")
    return nav

print("\n===== 择时策略 vs 买入持有（评估窗口，收盘信号次日生效） =====")
nav_s = stats(nav, pnl, "择时分位仓位")
nav_b = stats(bh, sub["ret_next"].fillna(0), "买入持有   ")

# 最新状态
last = df.dropna(subset=["score"]).iloc[-1]
print(f"\n===== 最新评分 =====")
print(f"日期: {last['date']}  综合分: {last['score']:.1f}")
for k in FACTOR_DEF:
    print(f"  {k}: {last[f'z_{k}']:.1f}")
print(f"当日沪深300: {last['hs300']:.1f}  上证: {last['sse_idx']:.1f}")

df.to_csv(DATA / "factors_full2.csv", index=False, encoding="utf-8-sig")
print("\nsaved -> factors_full2.csv")
