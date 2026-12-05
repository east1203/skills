#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
外围市场因子研究：全球风险偏好 + A股相对强弱（美/日/韩/新兴/恒指）

数据：
  美股指数   akshare index_us_stock_sina(.INX/.IXIC/.DJI)   新浪
  恒指       stock_hk_index_daily_sina(HSI)
  日/韩/新兴  EWJ / EWY / EEM（US 上市 ETF 代理，新浪美股日线）
对齐：US 类仅用「A股当日收盘前已收完的上一场」→ merge_asof 严格 < t（无前视）
评估：与 factors_full3.csv 的 fwd1/3/5/10 做 IC、逐年稳定性、外盘涨/跌分段、与现有因子相关性、复合增量测试
"""
import socket
import warnings

warnings.filterwarnings("ignore")
socket.setdefaulttimeout(40)
import numpy as np
import pandas as pd

DATA = r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\大盘择时\data"
pd.set_option("display.width", 240)
pd.set_option("display.max_columns", 60)

import akshare as ak
import requests


def sp(a, b):
    m = a.notna() & b.notna()
    if int(m.sum()) < 30:
        return np.nan
    return a[m].rank().corr(b[m].rank())


def norm_sina_idx(df):
    df = df.copy()
    df["d"] = pd.to_datetime(df["date"])
    return df[["d", "close"]].dropna()


def norm_us(df):
    df = df.copy()
    df["d"] = pd.to_datetime(df["date"])
    return df[["d", "close"]].dropna()


# ---------------- 1. 抓外围数据 ----------------
def fetch_all():
    out = {}
    for name, sym in [("spx", ".INX"), ("ndx", ".IXIC"), ("dji", ".DJI")]:
        try:
            df = ak.index_us_stock_sina(symbol=sym)
            out[name] = norm_sina_idx(df)
            print(f"[{name}] {len(out[name])} rows to {out[name]['d'].iloc[-1]}")
        except Exception as e:
            print(f"[{name}] ERR {e}")
    try:
        df = ak.stock_hk_index_daily_sina(symbol="HSI")
        out["hsi"] = norm_sina_idx(df)
        print(f"[hsi] {len(out['hsi'])} rows to {out['hsi']['d'].iloc[-1]}")
    except Exception as e:
        print(f"[hsi] ERR {e}")
    for name, sym in [("ewj", "EWJ"), ("ewy", "EWY"), ("eem", "EEM")]:
        try:
            df = ak.stock_us_daily(symbol=sym)
            out[name] = norm_us(df)
            print(f"[{name}] {len(out[name])} rows to {out[name]['d'].iloc[-1]}")
        except Exception as e:
            print(f"[{name}] ERR {e}")
    return out


# ---------------- 2. 本地 A 股数据 ----------------
idx = pd.read_csv(DATA + r"\index_daily.csv")
idx["date"] = pd.to_datetime(idx["date"])
# 创业板指
try:
    u = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"
         "?symbol=sz399006&scale=240&ma=no&datalen=1023")
    t = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, proxies={"http": None, "https": None}, timeout=20).text
    import json
    arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
    cyb = pd.DataFrame([{"date": x["day"], "cyb": float(x["close"])} for x in arr])
    cyb["date"] = pd.to_datetime(cyb["date"])
    idx = idx.merge(cyb, on="date", how="left")
    print(f"[cyb] {len(cyb)} rows to {cyb['date'].iloc[-1]}")
except Exception as e:
    print("[cyb] ERR", e)
    idx["cyb"] = np.nan

# ---------------- 3. 构建外围因子（as-of 对齐） ----------------
glb = fetch_all()
A = idx[["date", "sh000300", "sh000001", "sh000852", "sh000905", "cyb"]].copy()
A = A.rename(columns={"date": "d"}).sort_values("d").reset_index(drop=True)

for k, df in glb.items():
    df = df.sort_values("d").reset_index(drop=True)
    for h in (1, 5, 20):
        df[f"{k}_r{h}"] = df["close"] / df["close"].shift(h) - 1
    # 仅保留已完成交易日；merge_asof 严格小于 A 当日 → 无前视
    glb[k] = df

def asof_frame(cols):
    base = A[["d"]].copy()
    for k in cols:
        df = glb[k][["d"] + [c for c in glb[k].columns if c.startswith(k + "_r")]]
        base = pd.merge_asof(base, df, on="d", direction="backward", allow_exact_matches=False)
    return base

af = asof_frame(["spx", "ndx", "dji", "hsi", "ewj", "ewy", "eem"])
cols1 = [c for c in af.columns if c.endswith("_r1")]
cols5 = [c for c in af.columns if c.endswith("_r5")]
cols20 = [c for c in af.columns if c.endswith("_r20")]
af["glb1"] = af[cols1].mean(axis=1)
af["glb5"] = af[cols5].mean(axis=1)
af["glb20"] = af[cols20].mean(axis=1)
af["asia5"] = af[["hsi_r5", "ewj_r5", "ewy_r5"]].mean(axis=1)
af["us5"] = af[["spx_r5", "ndx_r5"]].mean(axis=1)
af["em5"] = af["eem_r5"]

A = A.merge(af, on="d", how="left")
A["hs_ret1"] = A["sh000300"].pct_change()
A["hs_ret5"] = A["sh000300"].pct_change(5)
A["hs_ret20"] = A["sh000300"].pct_change(20)
A["cyb_ret5"] = A["cyb"].pct_change(5)
A["zz1000_ret5"] = A["sh000852"].pct_change(5)

A["rel5_hs"] = A["hs_ret5"] - A["glb5"]
A["rel5_cyb"] = A["cyb_ret5"] - A["glb5"]
A["rel5_zz1000"] = A["zz1000_ret5"] - A["glb5"]
A["rel1_hs"] = A["hs_ret1"] - A["glb1"]
A["rel5_us"] = A["hs_ret5"] - A["us5"]
A["rel5_asia"] = A["hs_ret5"] - A["asia5"]

# ---------------- 4. 合并现有因子与未来收益 ----------------
F = pd.read_csv(DATA + r"\factors_full3.csv")
F["date"] = pd.to_datetime(F["date"])
M = F.merge(A, left_on="date", right_on="d", how="left")
print("merged:", len(M), "range", M["date"].min(), "~", M["date"].max())

start = pd.Timestamp("2024-06-01")
ev = M[M["date"] >= start].copy()

CANDS = [
    ("外围5日动量(美日韩新港)", "glb5"),
    ("外围1日动量", "glb1"),
    ("外围20日动量", "glb20"),
    ("美股5日", "us5"),
    ("亚洲5日(恒日韩)", "asia5"),
    ("新兴市场5日(EEM)", "em5"),
    ("A股-外围相对5日(300)", "rel5_hs"),
    ("A股-外围相对5日(创业板)", "rel5_cyb"),
    ("A股-外围相对5日(中证1000)", "rel5_zz1000"),
    ("A股-外围相对1日(300)", "rel1_hs"),
    ("A股-美股相对5日(300)", "rel5_us"),
    ("A股-亚洲相对5日(300)", "rel5_asia"),
]
print("\n===== 外围/相对强弱 单因子 IC（2024-06起） =====")
rows = []
for name, col in CANDS:
    rec = {"因子": name}
    for h in (1, 3, 5, 10):
        rec[f"IC{h}"] = sp(ev[col], ev[f"fwd{h}"])
        rec[f"IC{h}|SH"] = sp(ev[col], ev[f"fwd{h}_sh"])
    for yr in (2025, 2026):
        msk = ev["date"].dt.year == yr
        rec[f"IC5_{yr}"] = sp(ev.loc[msk, col], ev.loc[msk, "fwd5"])
    # 外盘涨/跌分段
    up = ev[ev["glb5"] > 0]; dn = ev[ev["glb5"] < 0]
    rec["IC5|外盘涨"] = sp(up[col], up["fwd5"]) if len(up) > 60 else np.nan
    rec["IC5|外盘跌"] = sp(dn[col], dn["fwd5"]) if len(dn) > 60 else np.nan
    rec["n"] = int(ev[col].notna().sum())
    rows.append(rec)
tab = pd.DataFrame(rows)
for c in tab.columns[1:]:
    tab[c] = pd.to_numeric(tab[c], errors="coerce").round(3)
print(tab.to_string(index=False))

print("\n===== 与现有因子相关性（Spearman） =====")
exist = ["z_iv_pct", "z_pcr300", "z_pcr50", "z_oi_reson", "z_vior", "z_basis_ic", "hs300_ret5"]
test_cols = ["rel5_hs", "rel5_cyb", "rel5_zz1000", "rel1_hs", "glb5", "glb1"]
corr = ev[test_cols + exist].rank().corr().round(2)
print(corr.loc[test_cols, exist].to_string())

print("\n===== 2x2 象限：外盘5日方向 × A股相对强弱 =====")
ev["rel5_tercile"] = ev["rel5_hs"].rank(pct=True)
q = []
for gl_name, gl_msk in [("外盘涨(glb5>0)", ev["glb5"] > 0), ("外盘跌(glb5<0)", ev["glb5"] < 0)]:
    for r_name, r_msk in [("A相对强(前1/3)", ev["rel5_tercile"] >= 2 / 3),
                          ("A相对中", (ev["rel5_tercile"] > 1 / 3) & (ev["rel5_tercile"] < 2 / 3)),
                          ("A相对弱(后1/3)", ev["rel5_tercile"] <= 1 / 3)]:
        s = ev[gl_msk & r_msk]
        q.append({"象限": gl_name, "相对": r_name, "n": len(s),
                  "fwd5均值%": round(s["fwd5"].mean() * 100, 2) if len(s) else None,
                  "fwd5中位%": round(s["fwd5"].median() * 100, 2) if len(s) else None,
                  "胜率%": round((s["fwd5"] > 0).mean() * 100, 1) if len(s) else None})
print(pd.DataFrame(q).to_string(index=False))

print("\n===== 条件情形（用户框架） =====")
c1 = ev[(ev["glb5"] > 0.005) & (ev["hs_ret5"] < 0)]  # 外强内弱
c2 = ev[(ev["glb5"] < -0.005) & (ev["hs_ret5"] > 0)]  # 外弱内抗
c3 = ev[(ev["glb5"] > 0.005) & (ev["hs_ret5"] < 0) & (ev["glb1"] < -0.008)]  # 外强内弱 + 外盘转跌
for lab, c in [("外强内弱(5日)", c1), ("外弱内抗(5日)", c2), ("外强内弱+外盘转跌", c3)]:
    if len(c):
        print(f"{lab}: n={len(c)} fwd1均值={c['fwd1'].mean()*100:+.2f}% fwd1胜率={(c['fwd1']>0).mean()*100:.0f}% "
              f"fwd5均值={c['fwd5'].mean()*100:+.2f}% fwd5胜率={(c['fwd5']>0).mean()*100:.0f}%")
    else:
        print(f"{lab}: n=0")

print("\n===== rel5 十分位 -> 未来5日 =====")
sub = ev.dropna(subset=["rel5_hs", "fwd5"]).copy()
sub["dec"] = pd.qcut(sub["rel5_hs"], 10, labels=False, duplicates="drop")
t = sub.groupby("dec").agg(rel5均值=("rel5_hs", "mean"), fwd5均值=("fwd5", "mean"), n=("fwd5", "size"))
t["rel5均值pp"] = (t["rel5均值"] * 100).round(1)
t["fwd5%"] = (t["fwd5均值"] * 100).round(2)
print(t[["rel5均值pp", "fwd5%", "n"]].to_string())

# ---------------- 5. 复合增量测试 ----------------
base_score = ev["score"]
ev["z_rel5_hs_rev"] = (1 - ev["rel5_hs"].rank(pct=True)) * 100  # 反转方向：相对越弱越看多
ev["z_glb5"] = ev["glb5"].rank(pct=True) * 100
print("\n===== 复合增量（rel 用反转方向负号） =====")
for label, s in [
    ("基础六因子", base_score),
    ("+相对强弱反转 0.5", (5.0 * base_score + 0.5 * ev["z_rel5_hs_rev"]) / 5.5),
    ("+相对强弱反转 1.0", (5.0 * base_score + 1.0 * ev["z_rel5_hs_rev"]) / 6.0),
    ("+外围动量 0.5", (5.0 * base_score + 0.5 * ev["z_glb5"]) / 5.5),
]:
    print(f"{label:<18} IC1={sp(s, ev['fwd1']):+.3f} IC5={sp(s, ev['fwd5']):+.3f} IC5上证={sp(s, ev['fwd5_sh']):+.3f} "
          f"IC5_2025={sp(s[ev['date'].dt.year == 2025], ev.loc[ev['date'].dt.year == 2025, 'fwd5']):+.3f} "
          f"IC5_2026={sp(s[ev['date'].dt.year == 2026], ev.loc[ev['date'].dt.year == 2026, 'fwd5']):+.3f}")

# 最新相对强弱快照
last = ev.dropna(subset=["rel5_hs"]).iloc[-1]
print(f"\n最新 {last['date'].date()}: 300 5日={last['hs_ret5']*100:+.2f}% 外围5日={last['glb5']*100:+.2f}% "
      f"相对={last['rel5_hs']*100:+.2f}pp | 创业板相对={last['rel5_cyb']*100:+.2f}pp 中证1000相对={last['rel5_zz1000']*100:+.2f}pp")
print("外围分项5日:", {k: round(float(last[v]) * 100, 2) for k, v in
      [("SPX", "spx_r5"), ("NDX", "ndx_r5"), ("HSI", "hsi_r5"), ("EWJ(日)", "ewj_r5"), ("EWY(韩)", "ewy_r5"), ("EEM(新兴)", "eem_r5")]})

# 保存供后续使用
A.to_csv(DATA + r"\global_daily.csv", index=False, encoding="utf-8-sig")
print("\nsaved -> global_daily.csv")
