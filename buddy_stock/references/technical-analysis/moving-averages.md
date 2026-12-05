# 均线系统（Moving Averages）

## 核心理论

均线是价格的平均值曲线，反映持仓成本和趋势方向。核心用法：**排列方向 > 金叉死叉 > 单线支撑**。

| 均线 | 代表意义 | 交易含义 |
|------|---------|---------|
| MA5 | 周线，短期情绪 | 短线多空分界 |
| MA10 | 双周线，短期趋势 | 短线持仓成本 |
| MA20 | 月线，中期趋势 | **最重要的中期均线** |
| MA30 | 中期成本 | 中期多空分水岭 |
| MA60 | 季线，长期趋势 | 牛熊分界线 |

## Python 实现

```python
# --- 均线系统（依赖 README.md 数据准备部分）---

# 1. 计算各周期均线
def calc_ma(data, period):
    """返回逐日移动平均线"""
    result = [None] * len(data)
    for i in range(period-1, len(data)):
        result[i] = sum(data[i-period+1:i+1]) / period
    return result

ma5 = calc_ma(closes, 5)
ma10 = calc_ma(closes, 10)
ma20 = calc_ma(closes, 20)
ma30 = calc_ma(closes, 30)

idx = -1  # 最新一天
print('=== 均线系统 ===')
for name, ma in [('MA5', ma5), ('MA10', ma10), ('MA20', ma20), ('MA30', ma30)]:
    if ma[idx] is not None:
        position = '站上 ✅' if closes[idx] > ma[idx] else '压制 ❌'
        diff_pct = (closes[idx] - ma[idx]) / ma[idx] * 100
        print(f'{name}: {ma[idx]:.2f}  现价{closes[idx]:.2f} (距离{diff_pct:+.2f}%)  {position}')

# 2. 均线排列判断
ma_vals = [ma5[idx], ma10[idx], ma20[idx], ma30[idx]]
valid_mas = [m for m in ma_vals if m is not None]

if len(valid_mas) >= 3:
    # 多头排列：MA5 > MA10 > MA20 > MA30（短期在上，长期在下）
    bullish = all(valid_mas[i] >= valid_mas[i+1] for i in range(len(valid_mas)-1))
    # 空头排列：MA5 < MA10 < MA20 < MA30
    bearish = all(valid_mas[i] <= valid_mas[i+1] for i in range(len(valid_mas)-1))
    
    if bullish:
        print('\n>>> 多头排列（MA5>MA10>MA20>MA30）— 上升趋势确认 <<<')
    elif bearish:
        print('\n>>> 空头排列（MA5<MA10<MA20<MA30）— 下降趋势确认 <<<')
    else:
        print('\n>>> 均线缠绕 — 震荡整理，等待方向选择 <<<')

# 3. 金叉/死叉检测（最近5日）
def detect_cross(fast_ma, slow_ma, lookback=5):
    """检测最近lookback日内的金叉/死叉"""
    for i in range(len(fast_ma)-1, max(len(fast_ma)-lookback, 1), -1):
        if fast_ma[i] is None or slow_ma[i] is None:
            continue
        if fast_ma[i-1] is None or slow_ma[i-1] is None:
            continue
        # 金叉：快线从下方上穿慢线
        if fast_ma[i-1] <= slow_ma[i-1] and fast_ma[i] > slow_ma[i]:
            print(f'🟢 金叉: {dates[i]} — {dates[i]} MA快线上穿MA慢线')
            return ('golden_cross', i)
        # 死叉：快线从上方下穿慢线
        if fast_ma[i-1] >= slow_ma[i-1] and fast_ma[i] < slow_ma[i]:
            print(f'🔴 死叉: {dates[i]} — {dates[i]} MA快线下穿MA慢线')
            return ('death_cross', i)
    return (None, None)

print('\n=== 金叉/死叉扫描 ===')
detect_cross(ma5, ma10)
detect_cross(ma5, ma20)
detect_cross(ma10, ma20)

# 4. 均线支撑/阻力
print('\n=== 支撑与阻力 ===')
for name, ma in [('MA20(月线)', ma20), ('MA10(双周线)', ma10), ('MA5(周线)', ma5)]:
    if ma[idx] is not None:
        dist = (closes[idx] - ma[idx]) / ma[idx] * 100
        if dist > 0:
            print(f'{name}={ma[idx]:.2f} — 支撑位（距现价 {dist:.1f}%）')
        else:
            print(f'{name}={ma[idx]:.2f} — 阻力位（距现价 {dist:.1f}%）')

# 5. 均线发散/收敛
if ma5[idx] and ma20[idx]:
    spread = (ma5[idx] - ma20[idx]) / ma20[idx] * 100
    print(f'\n=== 均线离散度 ===')
    print(f'MA5-MA20乖离率: {spread:.2f}%')
    if abs(spread) < 2:
        print('>>> 均线粘合 — 即将选择方向（变盘前兆）<<<')
    elif abs(spread) > 10:
        print('>>> 均线大幅发散 — 趋势极端，注意回调/反弹 <<<')
```

## 信号判据表

| 现象 | 判断 | 可信度 |
|------|:---:|:---:|
| 多头排列（短>中>长） | ✅ 上升趋势，持仓为主 | ⭐⭐⭐⭐ |
| 空头排列（短<中<长） | ❌ 下降趋势，观望为主 | ⭐⭐⭐⭐ |
| 价格站上全部均线 | ✅ 短期强势 | ⭐⭐⭐ |
| MA5 金叉 MA10/20 | ✅ 短期买入信号 | ⭐⭐⭐ |
| MA10 金叉 MA20 | ✅ 中期趋势转多 | ⭐⭐⭐⭐ |
| MA5 死叉 MA10 | ⚠️ 短期卖出信号 | ⭐⭐⭐ |
| 均线粘合（乖离<2%） | ⚠️ 变盘前兆，密切关注 | ⭐⭐⭐⭐ |
| 回踩 MA20 不破 | ✅ 中期支撑确认 | ⭐⭐⭐⭐ |
| 跌破 MA20 且 MA5 死叉 MA10 | ❌ 趋势转弱 | ⭐⭐⭐ |

## 分析集成

在个股分析报告中：
1. **必做**：MA5/MA10/MA20/MA30 数值表 + 站上/压制状态
2. **必做**：多头/空头排列判断
3. **必做**：最近的金叉/死叉事件及日期
4. **与其他方法交叉**：均线支撑位 vs BOLL 中轨（应接近），均线排列 vs MACD 金叉死叉（应一致）
