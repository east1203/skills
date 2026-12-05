# 量价关系分析（Volume-Price Analysis）

## 核心理论

量价关系是技术分析最底层的语言——**价格是表象，成交量是内因**。

| 基本原理 | 说明 |
|---------|------|
| 量在价先 | 成交量的异常变化往往领先于价格的转折 |
| 量价配合 | 上涨放量=健康，下跌缩量=正常 |
| 量价背离 | 上涨缩量=虚涨，下跌放量=恐慌/主力出货 |

## Python 实现

```python
# --- 量价关系分析（依赖 README.md 数据准备部分） ---

# 1. 量比（Volume Ratio）—— 与前 N 日均量比较
def vol_ratio(volumes, period=5):
    """返回逐日量比（当日量 / 前period日均量）"""
    ratios = [1.0] * len(volumes)
    for i in range(period, len(volumes)):
        avg = sum(volumes[i-period:i]) / period
        ratios[i] = volumes[i] / avg if avg > 0 else 1.0
    return ratios

# 2. 量价分区——低价区 vs 高价区放量对比
def volume_by_price_zone(klines):
    """将数据分为低价1/3和高价1/3，比较均量"""
    sorted_klines = sorted(klines, key=lambda k: k[2])  # 按收盘价排序
    n = len(sorted_klines) // 3
    low_zone = sorted_klines[:n]
    high_zone = sorted_klines[-n:]
    avg_v_low = sum(k[5] for k in low_zone) / n
    avg_v_high = sum(k[5] for k in high_zone) / n
    return avg_v_low, avg_v_high, avg_v_low / avg_v_high

# 3. 单日量价信号
def classify_day(k_today, k_yesterday, ratios, i):
    """返回单日量价信号"""
    vol_chg = k_today[5] / k_yesterday[5] if k_yesterday[5] > 0 else 1.0
    pct_chg = (k_today[2] - k_yesterday[2]) / k_yesterday[2] * 100
    
    signal = ''
    if vol_chg > 2.0 and pct_chg > 4:
        signal = '🔥 巨量突破 — 主力大举买入'
    elif vol_chg > 1.5 and pct_chg > 2:
        signal = '✅ 放量上涨 — 资金进场'
    elif vol_chg > 1.5 and pct_chg < -2:
        signal = '⚠️ 放量下跌 — 主力出货/恐慌抛售'
    elif vol_chg > 1.3 and abs(pct_chg) < 2:
        signal = '🔄 放量滞涨 — 多空激战，关注方向选择'
    elif vol_chg < 0.6 and pct_chg > 0:
        signal = '✅ 缩量上涨 — 筹码高度锁定（极强信号）'
    elif vol_chg < 0.6 and pct_chg < -1:
        signal = '➡️ 缩量下跌 — 自然洗盘，无人接盘'
    else:
        signal = '→ 正常量价'
    
    # 影线分析
    upper_shadow = (k_today[3] - max(k_today[1], k_today[2])) / max(k_today[1], k_today[2]) * 100
    lower_shadow = (min(k_today[1], k_today[2]) - k_today[4]) / min(k_today[1], k_today[2]) * 100
    if lower_shadow > 3 and pct_chg >= 0:
        signal += ' | 长下影=下方承接力强'
    if upper_shadow > 4:
        signal += ' | 长上影=上方抛压较大'
    
    return signal, vol_chg, pct_chg, upper_shadow, lower_shadow

# 4. 运行分析
ratios = vol_ratio(volumes)
avg_v_low, avg_v_high, v_zone_ratio = volume_by_price_zone(klines)

print('=== 量价分区分析 ===')
print(f'低价1/3区均量: {avg_v_low:.0f}')
print(f'高价1/3区均量: {avg_v_high:.0f}')
if v_zone_ratio > 1.1:
    print(f'>>> 低位放量(vs高位 {v_zone_ratio:.2f}x) — 主力吸筹特征 <<<')
elif v_zone_ratio < 0.9:
    print(f'>>> 高位放量(vs低位 {1/v_zone_ratio:.2f}x) — 追涨/出货特征 <<<')
else:
    print(f'>>> 量价均衡(ratio={v_zone_ratio:.2f}x)')

print('\n=== 近15日逐日量价信号 ===')
for i in range(max(len(klines)-15, 1), len(klines)):
    signal, vc, pc, us, ls = classify_day(klines[i], klines[i-1], ratios, i)
    print(f'{klines[i][0]}: V-ratio={vc:.2f}x  Price={pc:+.2f}%  [{signal}]')

# 5. 成交量趋势
avg_v_10d = sum(volumes[-10:]) / 10
avg_v_20d = sum(volumes[-20:]) / 10
print(f'\n=== 成交量趋势 ===')
print(f'近10日均量: {avg_v_10d:.0f}')
print(f'前10日均量(第11-20日): {avg_v_20d:.0f}')
print(f'量比: {avg_v_10d/avg_v_20d:.2f}x')
if avg_v_10d > avg_v_20d * 1.3:
    print('>>> 近期明显放量 — 资金活跃度提升 <<<')
elif avg_v_10d < avg_v_20d * 0.7:
    print('>>> 近期明显缩量 — 交投清淡，方向待选择 <<<')
```

## 信号判据表

| 盘面现象 | 量价组合 | 主力意图 | 可信度 |
|---------|---------|---------|:---:|
| 低位 + 放量 + 大阳线 | ↑价↑量 | **吸筹** — 主力底部扫货 | ⭐⭐⭐⭐⭐ |
| 低位 + 缩量 + 小阴线 | ↓价↓量 | 抛压衰竭 — 底部临近 | ⭐⭐⭐⭐ |
| 上涨后 + 缩量 + 阴线 | ↓价↓量 | **洗盘** — 洗掉跟风盘（不是出货！） | ⭐⭐⭐⭐⭐ |
| 上涨后 + 放量 + 阴线 | ↓价↑量 | **出货** — 警惕反转 | ⭐⭐⭐⭐⭐ |
| 高位 + 放量 + 小阳/十字星 | →价↑量 | 滞涨 — 多空分歧加大 | ⭐⭐⭐ |
| 低位 + 放量 + 长下影 | ↑量+影线 | **空头陷阱** — Spring测试 | ⭐⭐⭐⭐ |
| 上涨中 + 缩量 + 阳线 | ↑价↓量 | **筹码锁定** — 浮筹极少 | ⭐⭐⭐⭐ |

## 分析集成

在个股分析报告中：
1. **必做**：近 45 日量价逐日表（含量比/涨跌/信号诊断）
2. **必做**：量价分区对比（低价区 vs 高价区均量）
3. **必做**：识别 1-2 个关键量价信号日（如"放量突破""缩量洗盘"）
4. **与其他方法交叉**：量价信号 + 威科夫模型（吸筹/派发阶段）+ 均线（趋势方向）
