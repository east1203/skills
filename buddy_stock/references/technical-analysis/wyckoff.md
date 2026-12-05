# 威科夫模型（Wyckoff Method）

## 核心理论

威科夫法是**主力行为推断框架**，核心假设：**价格由大资金驱动，通过量价关系可以推断主力的吸筹、派发和操纵行为**。

### 市场周期三定律

| 定律 | 内容 | 技术含义 |
|------|------|---------|
| 供求定律 | 供>求=跌，供<求=涨 | 成交量放大+价格不跌=需求进场 |
| 因果定律 | 横盘越久（因），突破幅度越大（果） | 底部筹码积累充分→拉升空间大 |
| 努力vs结果 | 努力（量）应与结果（价）匹配 | 放量但价不动=努力未果，方向将反转 |

### 吸筹模型（Accumulation Schematic）

```
价格
  ^
  |     PS — 初步支撑（Initial Support）
  |    /
  |   /  SC — 抛售高潮（Selling Climax）  ← 最大成交量
  |  /  /
  | /  /   AR — 自动反弹（Automatic Rally）
  |/  /   /
  |  /   /    ST — 二次测试（Secondary Test）← 缩量，确认卖压衰竭
  | /   /    /
  |/   /    /    Spring — 弹簧/空头陷阱 ← 击穿支撑后快速收回
  |    /    /   /
  |   /    /   /   SOS — 强势信号（Sign of Strength）← 放量大阳线
  |  /    /   /  /
  | /    /   /  /  LPS — 最后支撑点（Last Point of Supply）
  |/    /   /  /  /    ← 缩量回踩，最佳买点
  +--------------------------> 时间
```

### 派发模型（Distribution Schematic）— 镜像

```
  PSY — 初步供应（Initial Supply）
  BC  — 购买高潮（Buying Climax）← 最大成交量
  AR  — 自动回落
  ST  — 二次测试 ← 缩量，确认买盘枯竭
  UT  — 上冲回落（Upthrust）← 假突破
  SOW — 弱势信号（Sign of Weakness）← 放量阴线
  LPSY— 最后供应点 ← 缩量反弹，最佳卖点
```

## Python 实现

```python
# --- 威科夫模型分析（依赖 README.md 数据准备部分）---
# 注意：量价关系函数（classify_day, volume_by_price_zone, vol_ratio）
# 来自 volume-price.md，需将两个文件的代码合并到一个 Python 脚本中执行。

# 以下为威科夫专用函数，量价函数请从 volume-price.md 一并复制。

# 1. 识别 PS（初步支撑）和 SC（抛售高潮）
def find_selling_climax(klines, lookback=45):
    """在 lookback 日范围内寻找抛售高潮（最大量+大跌后反转）"""
    recent = klines[-lookback:]
    max_vol_idx = max(range(len(recent)), key=lambda i: recent[i][5])
    max_vol_day = recent[max_vol_idx]
    
    # SC 特征：最大量+价格在低位+当日或次日反转
    is_low_price = max_vol_day[2] <= sorted([k[2] for k in recent])[len(recent)//4]
    next_day = recent[max_vol_idx + 1] if max_vol_idx + 1 < len(recent) else None
    reversal = next_day and next_day[2] > max_vol_day[2] and next_day[5] > max_vol_day[5] * 0.7
    
    return {
        'sc_date': max_vol_day[0],
        'sc_price': max_vol_day[2],
        'sc_volume': max_vol_day[5],
        'is_sc': is_low_price and (max_vol_day[2] > max_vol_day[1] or reversal)
    }

# 2. 识别 SOS（强势信号）
def find_sos(klines, lookback=20):
    """寻找放量突破大阳线"""
    sos_days = []
    recent = klines[-lookback:]
    for i in range(1, len(recent)):
        vol_chg = recent[i][5] / recent[i-1][5]
        pct_chg = (recent[i][2] - recent[i-1][2]) / recent[i-1][2] * 100
        if vol_chg > 1.8 and pct_chg > 3:
            sos_days.append({
                'date': recent[i][0],
                'vol_ratio': vol_chg,
                'pct_chg': pct_chg,
                'close': recent[i][2]
            })
    return sos_days

# 3. 识别 LPS（最后支撑点）
def find_lps(klines, sos_dates, lookback=15):
    """在 SOS 之后寻找缩量回踩=最佳买点"""
    if not sos_dates:
        return []
    first_sos_date = sos_dates[0]['date']
    lps_candidates = []
    recent = klines[-lookback:]
    
    for i in range(1, len(recent)):
        if recent[i][0] <= first_sos_date:
            continue
        vol_chg = recent[i][5] / recent[i-1][5]
        pct_chg = (recent[i][2] - recent[i-1][2]) / recent[i-1][2] * 100
        # LPS: 缩量下跌但未破前低
        if vol_chg < 0.7 and pct_chg < 0:
            lps_candidates.append({
                'date': recent[i][0],
                'vol_ratio': vol_chg,
                'pct_chg': pct_chg,
                'price': recent[i][2],
                'type': '缩量回踩=洗盘'
            })
    return lps_candidates

# 4. 判断当前处于哪个阶段
def wyckoff_phase(klines):
    """推断当前威科夫阶段"""
    closes_30 = [k[2] for k in klines[-30:]]
    volumes_30 = [k[5] for k in klines[-30:]]
    
    # 趋势方向
    chg_5d = (closes_30[-1] - closes_30[-6]) / closes_30[-6] * 100
    chg_20d = (closes_30[-1] - closes_30[-21]) / closes_30[-21] * 100 if len(closes_30) >= 21 else 0
    
    # 量能
    avg_v_5d = sum(volumes_30[-5:]) / 5
    avg_v_20d = sum(volumes_30[-20:]) / 20
    vol_expanding = avg_v_5d > avg_v_20d * 1.3
    
    # 查找关键事件
    sc = find_selling_climax(klines)
    sos_days = find_sos(klines)
    lps_days = find_lps(klines, sos_days)
    
    phase = 'UNKNOWN'
    confidence = 'low'
    
    if chg_20d < -15 and sc['is_sc']:
        phase = 'MARKDOWN 下跌尾段 / 接近 SC'
        confidence = 'medium'
    elif chg_20d < -10:
        phase = 'MARKDOWN 下跌中'
        confidence = 'low'
    elif sos_days and not lps_days:
        phase = 'ACCUMULATION Phase D — SOS 后等待回踩'
        confidence = 'medium'
    elif sos_days and lps_days and chg_5d > 3 and vol_expanding:
        phase = 'MARKUP 拉升初期（SOS→LPS→二次SOS确认后）'
        confidence = 'high'
    elif lps_days and chg_5d > -2 and chg_5d < 3:
        phase = 'ACCUMULATION Phase E — LPS 最后支撑确认中'
        confidence = 'medium'
    elif chg_20d > 20 and vol_expanding:
        phase = 'MARKUP 拉升中 — 注意寻找 Buying Climax'
        confidence = 'medium'
    
    return {
        'phase': phase,
        'confidence': confidence,
        'sc': sc,
        'sos_days': sos_days,
        'lps_days': lps_days,
        'chg_5d': chg_5d,
        'chg_20d': chg_20d,
        'vol_expanding': vol_expanding
    }

# 运行分析
result = wyckoff_phase(klines)
print('=== 威科夫模型分析 ===')
print(f'当前阶段: {result["phase"]}')
print(f'判断可信度: {result["confidence"]}')
print(f'5日涨幅: {result["chg_5d"]:+.2f}%')
print(f'20日涨幅: {result["chg_20d"]:+.2f}%')

sc = result['sc']
print(f'\n=== 抛售高潮(SC) ===')
print(f'日期/价格/量: {sc["sc_date"]} / {sc["sc_price"]:.2f} / {sc["sc_volume"]:.0f}')
print(f'是SC吗? {"是" if sc["is_sc"] else "不确定"}')

print(f'\n=== 强势信号(SOS) ===')
for s in result['sos_days']:
    print(f'{s["date"]}: 量比{s["vol_ratio"]:.2f}x, +{s["pct_chg"]:.1f}%')

print(f'\n=== 最后支撑点(LPS) ===')
for l in result['lps_days']:
    print(f'{l["date"]}: {l["type"]}, 价{l["price"]:.2f}')

# 综合判断
print(f'\n=== 阶段判断 ===')
phase_map = {
    'MARKDOWN': ('⚠️ 下跌趋势 — 观望，等待 SC 和 Spring', 0),
    'MARKDOWN 下跌尾段': ('🟡 下跌尾声 — 关注放量反转信号', 1),
    'ACCUMULATION Phase D': ('🟡 吸筹确认中 — SOS已出，等LPS确认后介入', 2),
    'ACCUMULATION Phase E': ('🟢 LPS确认中 — 最安全买点区域', 3),
    'MARKUP 拉升初期': ('🟢🟢 拉升初期 — 主力已控盘，趋势向上', 4),
    'MARKUP 拉升中': ('🟢 趋势延续 — 注意寻找 BC 高潮信号', 3),
}
info = phase_map.get(result['phase'], ('未知', -1))
print(f'>>> {info[0]} <<<')
```

## 各阶段特征与交易含义

| 阶段 | 量价特征 | 交易策略 |
|------|---------|---------|
| **SC 抛售高潮** | 巨量+大跌+长下影 | 🟡 左侧试探性建仓 |
| **Spring 弹簧** | 击穿支撑→快速收回 | 🟢 加仓，止损设 Spring 低点 |
| **SOS 强势信号** | 放量1.5x+大阳线3%+ | 🟢 确认吸筹完成，可追 |
| **LPS 最后支撑** | 缩量<0.7x回踩不破前低 | 🟢🟢 **最佳买点** |
| **SOS2 二次确认** | 再次放量大涨 | 🟢 加仓/确认趋势 |
| **BC 购买高潮** | 巨量+长上影+滞涨 | 🔴 减仓，警惕反转 |
| **SOW 弱势信号** | 放量阴线跌破支撑 | 🔴 止损离场 |

## 真假信号辨别

| 真信号特征 | 假信号特征 |
|-----------|-----------|
| ✅ SOS后缩量回踩（甩掉散户） | ❌ SOS后放量回踩（资金离场） |
| ✅ Spring低点缩量（没人愿意卖） | ❌ Spring低点放量（还有抛压） |
| ✅ LPS量比<0.7（浮筹已尽） | ❌ LPS量比>1.0（抛压未衰竭） |
| ✅ 二次SOS量>首次SOS量（主力加仓） | ❌ 二次SOS量<首次SOS量（动能衰减） |

## 分析集成

在个股分析报告中：
1. **必做**：SC（抛售高潮）识别 + Spring（弹簧/空头陷阱）识别
2. **必做**：SOS（强势信号）列表 + LPS（最后支撑点）列表
3. **必做**：当前阶段判断 + 可信度评估
4. **必做**：量价关键信号日与威科夫阶段的对应关系
5. **与其他方法交叉**：
   - 威科夫 SOS = 量价分析的「放量突破阳线」
   - 威科夫 LPS = 量价分析的「缩量回踩」
   - 威科夫 SC = 低价区最大成交量日
   - Spring 低点 = 技术分析最低价 + MACD 底背离
