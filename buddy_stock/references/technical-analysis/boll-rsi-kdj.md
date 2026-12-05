# BOLL + RSI + KDJ 综合指标

## 核心理论

三指标互补：**BOLL 看波动区间，RSI 看趋势强弱，KDJ 看短期超买超卖**。

| 指标 | 核心原理 | 最适用场景 |
|------|---------|---------|
| BOLL（布林带） | 价格在标准差范围内波动，通道收窄=变盘前兆 | 震荡市做区间交易，突破确认 |
| RSI（相对强弱） | 比较一定时期内上涨和下跌幅度 | 判断趋势健康度，超买超卖 |
| KDJ（随机指标） | 价格在近期高低点中的相对位置 | 短线买卖点 |

## Python 实现

```python
# --- BOLL + RSI + KDJ（依赖 README.md 数据准备部分）---

# ===== BOLL 布林带 =====
def calc_boll(closes, period=20, std_mult=2):
    """计算布林带上中下轨"""
    upper, mid, lower = [], [], []
    for i in range(len(closes)):
        if i < period - 1:
            upper.append(None); mid.append(None); lower.append(None)
        else:
            m = sum(closes[i-period+1:i+1]) / period
            variance = sum((c - m) ** 2 for c in closes[i-period+1:i+1]) / period
            std = variance ** 0.5
            mid.append(m)
            upper.append(m + std_mult * std)
            lower.append(m - std_mult * std)
    return upper, mid, lower

boll_upper, boll_mid, boll_lower = calc_boll(closes)

# ===== RSI =====
def calc_rsi(closes, period=14):
    """计算 RSI"""
    rsi = [None] * len(closes)
    if len(closes) < period + 1:
        return rsi
    gains, losses = [], []
    for i in range(1, period + 1):
        diff = closes[i] - closes[i-1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    rsi[period] = 100 - (100 / (1 + avg_gain / avg_loss)) if avg_loss > 0 else 100
    
    for i in range(period + 1, len(closes)):
        diff = closes[i] - closes[i-1]
        avg_gain = (avg_gain * (period - 1) + max(diff, 0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-diff, 0)) / period
        rsi[i] = 100 - (100 / (1 + avg_gain / avg_loss)) if avg_loss > 0 else 100
    return rsi

rsi = calc_rsi(closes)

# ===== KDJ =====
def calc_kdj(closes, highs, lows, period=9):
    """计算 KDJ (简化版: 仅 RSV)"""
    rsv = [None] * len(closes)
    for i in range(period - 1, len(closes)):
        high_n = max(highs[i-period+1:i+1])
        low_n = min(lows[i-period+1:i+1])
        rsv[i] = (closes[i] - low_n) / (high_n - low_n) * 100 if high_n > low_n else 50
    return rsv

rsv = calc_kdj(closes, highs, lows)

# ===== 输出 =====
i = -1

# BOLL
print('=== BOLL 布林带 (20,2) ===')
print(f'上轨: {boll_upper[i]:.2f}')
print(f'中轨: {boll_mid[i]:.2f}')
print(f'下轨: {boll_lower[i]:.2f}')
print(f'带宽: {(boll_upper[i]-boll_lower[i]):.2f} ({(boll_upper[i]-boll_lower[i])/boll_mid[i]*100:.1f}%)')
bb_pos = (closes[i] - boll_lower[i]) / (boll_upper[i] - boll_lower[i]) * 100
print(f'现价: {closes[i]:.2f} (BOLL位置: {bb_pos:.1f}%)')

if bb_pos > 80:
    print('>>> 上轨附近 — 短期超买，关注压力 <<<')
elif bb_pos < 20:
    print('>>> 下轨附近 — 短期超卖，关注支撑 <<<')
elif 40 < bb_pos < 60:
    print('>>> 中轨附近 — 震荡中性 <<<')
else:
    print(f'>>> BOLL偏{"高" if bb_pos > 60 else "低"}位 — 趋势运行中 <<<')

# 带宽判断
band_pct = (boll_upper[i] - boll_lower[i]) / boll_mid[i] * 100
if band_pct < 15:
    print('>>> ⚠️ 布林带收窄 — 变盘前兆，即将选择方向 <<<')

# RSI
print(f'\n=== RSI (14) ===')
if rsi[i] is not None:
    print(f'RSI: {rsi[i]:.1f}')
    if rsi[i] > 80: print('>>> 🔴 严重超买 — 回调风险极高')
    elif rsi[i] > 70: print('>>> 🟡 超买 — 短期谨慎')
    elif rsi[i] < 20: print('>>> 🟢 严重超卖 — 反弹需求极强')
    elif rsi[i] < 30: print('>>> 🟢 超卖 — 反弹需求')
    elif rsi[i] > 50: print('>>> 中性偏强 — 多头趋势')
    else: print('>>> 中性偏弱 — 空头趋势')
    
    # RSI 趋势
    if len(rsi) >= 6:
        rsi_5d_trend = rsi[-1] - rsi[-6]
        print(f'5日RSI变化: {rsi_5d_trend:+.1f}')
else:
    print('RSI: 数据不足')

# KDJ-RSV
print(f'\n=== KDJ-RSV (9) ===')
if rsv[i] is not None:
    print(f'RSV: {rsv[i]:.1f}')
    if rsv[i] > 80: print('>>> KDJ超买区 — 短线回调压力')
    elif rsv[i] < 20: print('>>> KDJ超卖区 — 短线反弹机会')
    else: print('>>> KDJ正常区间')

# 综合判断
print('\n=== 三指标综合 ===')
signals = []
if rsi[i] is not None:
    if rsi[i] < 30: signals.append(('RSI超卖', 'bullish', 3))
    elif rsi[i] > 70: signals.append(('RSI超买', 'bearish', 3))
    elif rsi[i] > 50: signals.append(('RSI偏强', 'bullish', 1))
if rsv[i] is not None:
    if rsv[i] < 20: signals.append(('KDJ超卖', 'bullish', 2))
    elif rsv[i] > 80: signals.append(('KDJ超买', 'bearish', 2))
if bb_pos < 20: signals.append(('BOLL低位', 'bullish', 3))
elif bb_pos > 80: signals.append(('BOLL高位', 'bearish', 2))

bul = sum(s[2] for s in signals if s[1] == 'bullish')
bear = sum(s[2] for s in signals if s[1] == 'bearish')
for s in signals: print(f'  {"✅" if s[1]=="bullish" else "⚠️"} {s[0]}')
if bul > bear: print(f'>>> 综合偏多 (bull:{bul} bear:{bear})')
elif bear > bul: print(f'>>> 综合偏空 (bull:{bul} bear:{bear})')
else: print('>>> 中性')
```

## 信号判据表

### BOLL
| 现象 | 判断 | 可信度 |
|------|:---:|:---:|
| 价格触及下轨 + RSI<30 | ✅ 超卖反弹 | ⭐⭐⭐⭐ |
| 价格触及上轨 + RSI>70 | ⚠️ 超买回调 | ⭐⭐⭐⭐ |
| 布林带明显收窄（带宽<15%） | ⚠️ 变盘前兆 | ⭐⭐⭐⭐ |
| 价格沿上轨运行 | ✅ 强势多头 | ⭐⭐⭐ |
| 价格跌破中轨 | ⚠️ 短期转弱 | ⭐⭐⭐ |

### RSI
| RSI 区间 | 判断 |
|:---:|------|
| > 80 | 🔴 严重超买，回调概率极高 |
| 70-80 | 🟡 超买，短期谨慎 |
| 50-70 | 中性偏强，上升趋势 |
| 30-50 | 中性偏弱，下降趋势 |
| 20-30 | 🟢 超卖，反弹需求 |
| < 20 | 🟢 严重超卖，反弹概率极高 |

### KDJ
| RSV 区间 | 判断 |
|:---:|------|
| > 80 | 超买区，短线回调 |
| 20-80 | 正常区间 |
| < 20 | 超卖区，短线反弹 |

## 分析集成

在个股分析报告中：
1. **必做**：BOLL 上中下轨 + 现价位置 + 带宽（判断变盘）
2. **必做**：RSI(14) 数值 + 超买超卖判断
3. **必做**：KDJ-RSV 数值
4. **必做**：三指标综合表（多空信号汇总）
5. **与其他方法交叉**：BOLL 中轨 ≈ MA20（应接近），RSI 趋势 vs MACD BAR 趋势（应一致）
