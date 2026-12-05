# MACD 指标（Moving Average Convergence Divergence）

## 核心理论

MACD 是趋势跟踪+动量指标。三要素：
- **DIF（快线）**：EMA12 - EMA26，反映短期与长期价格关系
- **DEA（慢线/信号线）**：DIF 的 9 日 EMA，平滑处理
- **BAR（柱状线）**：(DIF - DEA) × 2，反映多空动能

核心用法：**金叉死叉看方向，柱状线看动能，背离看反转**。

## Python 实现

```python
# --- MACD 指标（依赖 README.md 数据准备部分）---

# 1. EMA 计算
def calc_ema(data, period):
    """计算指数移动平均"""
    ema = [data[0]]
    k = 2 / (period + 1)
    for i in range(1, len(data)):
        ema.append(data[i] * k + ema[-1] * (1 - k))
    return ema

ema12 = calc_ema(closes, 12)
ema26 = calc_ema(closes, 26)

# DIF = EMA12 - EMA26
dif = [e12 - e26 for e12, e26 in zip(ema12, ema26)]

# DEA = DIF 的 9 日 EMA
dea = [dif[0]]
for i in range(1, len(dif)):
    dea.append(dif[i] * 2/10 + dea[-1] * (1 - 2/10))

# BAR = (DIF - DEA) × 2
bar = [(dif[i] - dea[i]) * 2 for i in range(len(dif))]

i = -1  # 最新日
prev = -2

print('=== MACD 指标 ===')
print(f'DIF: {dif[i]:.3f}')
print(f'DEA: {dea[i]:.3f}')
print(f'BAR: {bar[i]:.3f}')
print(f'状态: {"金叉(多头)" if dif[i] > dea[i] else "死叉(空头)"}')

# 2. 金叉/死叉检测
def detect_macd_cross(dif, dea, dates, lookback=10):
    """检测 MACD 金叉/死叉"""
    for j in range(len(dif)-1, max(len(dif)-lookback, 1), -1):
        # 金叉
        if dif[j-1] <= dea[j-1] and dif[j] > dea[j]:
            print(f'🟢 MACD金叉: {dates[j]} — 买入信号')
            return ('golden', j)
        # 死叉
        if dif[j-1] >= dea[j-1] and dif[j] < dea[j]:
            print(f'🔴 MACD死叉: {dates[j]} — 卖出信号')
            return ('death', j)
    return (None, None)

cross_type, cross_i = detect_macd_cross(dif, dea, dates)
if cross_type is None:
    print('近期无金叉/死叉事件')

# 3. 零轴位置判断
print(f'\n=== 零轴位置 ===')
print(f'DIF零轴: {"上方(多头区域)" if dif[i] > 0 else "下方(空头区域)"}')
print(f'DEA零轴: {"上方" if dea[i] > 0 else "下方"}')
if dif[i] > 0 and dea[i] > 0:
    print('>>> 双线零上 — 多头主导 <<<')
elif dif[i] < 0 and dea[i] < 0:
    print('>>> 双线零下 — 空头主导 <<<')
else:
    print('>>> 零轴附近 — 多空拉锯 <<<')

# 4. BAR 柱状线分析（动能）
print(f'\n=== BAR 动能分析 ===')
bar_recent = bar[-5:]
bar_trend = '持续放大' if all(bar_recent[i] >= bar_recent[i-1] for i in range(1, len(bar_recent))) else \
            '持续缩小' if all(bar_recent[i] <= bar_recent[i-1] for i in range(1, len(bar_recent))) else \
            '震荡'
print(f'近5日BAR趋势: {bar_trend}')
if bar[i] > 0 and bar_trend == '持续放大':
    print('>>> 红柱放大 — 多头动能增强 <<<')
elif bar[i] > 0 and bar_trend == '持续缩小':
    print('>>> 红柱缩小 — 多头动能衰减，警惕回调 <<<')
elif bar[i] < 0 and bar_trend == '持续放大':
    print('>>> 绿柱放大(绝对值) — 空头动能增强 <<<')
elif bar[i] < 0 and bar_trend == '持续缩小':
    print('>>> 绿柱缩小(绝对值) — 空头动能衰减，反弹临近 <<<')

# 5. 顶背离/底背离检测（简化版）
def detect_divergence(closes, dif, lookback=30):
    """检测 MACD 背离"""
    recent_c = closes[-lookback:]
    recent_d = dif[-lookback:]
    
    # 顶背离：价格创新高但 DIF 不创新高
    c_high_idx = recent_c.index(max(recent_c))
    price_rising = closes[-1] >= max(closes[-10:]) * 0.98  # 接近新高
    dif_falling = dif[-1] < max(recent_d) * 0.9  # DIF 显著低于最高
    
    if price_rising and dif_falling:
        print('\n⚠️ 疑似顶背离 — 价格高位但动能不足，反转风险')
        return 'top_divergence'
    
    # 底背离：价格创新低但 DIF 不创新低
    c_low_idx = recent_c.index(min(recent_c))
    price_falling = closes[-1] <= min(closes[-10:]) * 1.02
    dif_rising = dif[-1] > min(recent_d) * 1.1
    
    if price_falling and dif_rising:
        print('\n✅ 疑似底背离 — 价格低位但动能转强，反弹信号')
        return 'bottom_divergence'
    
    return None

divergence = detect_divergence(closes, dif)
```

## 信号判据表

| 现象 | 判断 | 可信度 | 操作含义 |
|------|:---:|:---:|------|
| DIF 金叉 DEA（零轴下方） | ✅ 空头减弱，反弹信号 | ⭐⭐⭐ | 试探性做多 |
| DIF 金叉 DEA（零轴上方） | ✅ 多头加速 | ⭐⭐⭐⭐ | 加仓 |
| DIF 死叉 DEA（零轴上方） | ⚠️ 多头减弱 | ⭐⭐⭐⭐ | 减仓 |
| DIF 死叉 DEA（零轴下方） | ❌ 空头加速 | ⭐⭐⭐ | 观望/止损 |
| 红柱持续放大 | ✅ 多头动能增强 | ⭐⭐⭐ | 持有 |
| 红柱缩小→翻绿 | ⚠️ 动能转空 | ⭐⭐⭐⭐ | 警惕 |
| 底背离（价新低+DIF不新低） | ✅ 反转买入信号 | ⭐⭐⭐⭐⭐ | 重要！ |
| 顶背离（价新高+DIF不新高） | ⚠️ 反转卖出信号 | ⭐⭐⭐⭐⭐ | 重要！ |
| DIF 上穿零轴 | ✅ 中期转多 | ⭐⭐⭐⭐ | 趋势确认 |

## 分析集成

在个股分析报告中：
1. **必做**：DIF/DEA/BAR 当前值 + 金叉/死叉状态
2. **必做**：零轴位置（双线上/双线下/零轴附近）
3. **必做**：BAR 近 5 日趋势（放大/缩小）
4. **建议**：底背离/顶背离检查（如果数据足够）
5. **与其他方法交叉**：MACD 金叉 + MA5 金叉 = 双确认；BAR 放大 + 放量上涨 = 动能+资金一致
