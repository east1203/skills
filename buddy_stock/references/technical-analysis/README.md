# 短期技术分析 — 方法索引

> 所有方法通过 `Read("references/technical-analysis/xxx.md")` 加载，同前缀，不破坏缓存。

## 方法清单

| # | 方法 | 文件 | 行数 | 适用场景 |
|---|------|------|:---:|------|
| 1 | 量价关系 | `volume-price.md` | ~180 | 识别主力吸筹/出货，判断趋势强度 |
| 2 | 均线系统 | `moving-averages.md` | ~160 | 判断趋势方向、支撑阻力、多空排列 |
| 3 | MACD | `macd.md` | ~150 | 趋势转折点、金叉死叉、背离 |
| 4 | BOLL+RSI+KDJ | `boll-rsi-kdj.md` | ~170 | 超买超卖、波动率、短期方向 |
| 5 | 威科夫模型 | `wyckoff.md` | ~180 | 主力行为推演、吸筹/派发阶段判断 |
| 6 | 买点识别 | `buy-points.md` | ~410 | 6种经回测验证的买点（20日新高突破/MACD零上金叉/涨停回踩/强势浅回调/二波/黄金坑）+ 回测否定清单 |

> 配套：卖点体系（与买点配对使用）→ `Read("references/technical-analysis/sell-points.md")` — 551笔入场回测的卖出规则（放量滞涨/MA20/MA60/移动止损/目标止盈+误区）

## 加载策略

### 全部加载（公司深度分析时）
```
Read("references/technical-analysis/volume-price.md")
Read("references/technical-analysis/moving-averages.md")
Read("references/technical-analysis/macd.md")
Read("references/technical-analysis/boll-rsi-kdj.md")
Read("references/technical-analysis/wyckoff.md")
Read("references/technical-analysis/buy-points.md")
```

### 按需加载（特定问题）
| 用户问题特征 | 加载方法 |
|------------|---------|
| 「主力/吸筹/出货/洗盘」 | `volume-price.md` + `wyckoff.md` |
| 「支撑/阻力/均线/金叉/死叉」 | `moving-averages.md` + `macd.md` |
| 「超买/超卖/RSI/布林带/KDJ」 | `boll-rsi-kdj.md` |
| 「技术分析/量价/走势」 | 全部 6 种 |
| 「买点/抄底/回调买/第二波/黄金坑/超跌反弹/跌到位没」 | `buy-points.md` + `moving-averages.md` |
| 「卖点/止盈/止损/离场/持仓怎么卖/要不要卖」 | `sell-points.md` + `moving-averages.md` |

## 数据准备

所有方法共享同一个数据获取步骤。Python 脚本通过腾讯财经 API 获取前复权日 K 线：

```python
import urllib.request, json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

code = '600346'  # 替换为目标股票代码
prefix = 'sh' if code.startswith(('6','9')) else 'sz'
url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix}{code},day,,,60,qfq'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
r = urllib.request.urlopen(req, timeout=15)
d = json.loads(r.read().decode('utf-8'))
data = d.get('data', {}).get(f'{prefix}{code}', {})
klines_raw = data.get('qfqday', data.get('day', []))

# 解析: [date, open, close, high, low, volume]
klines = []
for k in klines_raw:
    if len(k) >= 6 and isinstance(k[0], str):
        try:
            klines.append([k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])])
        except: pass

dates = [k[0] for k in klines]
opens = [k[1] for k in klines]
closes = [k[2] for k in klines]
highs = [k[3] for k in klines]
lows = [k[4] for k in klines]
volumes = [k[5] for k in klines]
```

> ⚠️ **资源纪律**：所有方法合并到一个 Python 脚本中执行（单次 import，避免多进程内存爆炸）。数据处理完成后，按各方法的判据表解读结果。

## 分析输出规范

每种方法输出以下结构：
1. **关键数值表**（2-5 行核心指标）
2. **信号判据**（✅多头 / ⚠️空头，带权重 ★）
3. **一句话结论**

五种方法汇总后：
- 统计多空信号比
- 判断一致/分歧
- 给出关键技术位（支撑/压力/止损）

## 个股深度报告中的双轨输出（强制）

公司深度分析（`/analyze`）除估值配置建议外，必须把六法结论落成**短线技术买卖轨**：方向、≥3 种方法信号、触发条件、买入区间、技术止损（MA20/前低/ATR）、目标1/2、短线仓位、持有周期、失效/不交易条件；并与估值轨给出共振/冲突结论。

> 完整模板与一致性矩阵 → `Read("references/company-trade-plan.md")`

## 可扩展性

后续可新增方法，遵循统一规范：
- 文件命名：`{method-name}.md`
- 结构：理论 → 代码 → 判据表 → 集成说明
- 在本文 `方法清单` 表中追加一行
- 在加载策略中补充触发词
