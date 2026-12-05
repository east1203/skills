---
name: buddy_stock
description: |
  股票/产业分析统一入口 — 集成个股深度分析(18模块含护城河/资产稀缺性)、行情数据(8层数据源)、产业洞察(SPA看板+6层深度)、多公司对比(十维度)、24h快讯看板。
  **所有 A 股/产业分析必须通过此入口，禁止直接调用其他股票 skill。**
  触发词：分析XX、XX行情、XX产业、XX估值、XX财报、XX研报、XX走势、XX股价、XX对比、XX怎么样、更新跟踪。
  **快捷命令：/analyze /compare /industry /quote /quick /macrodata /postmarket /marketline /holdings /etf /crowding /bottom /timing**
---

# Buddy Stock — 股票/产业分析统一入口

## 🚨 入口规则（最高优先级）

**所有 A 股/产业分析必须通过本入口。** 原因：统一前缀 → DeepSeek 跨 session 缓存命中 → 节省 99.7% 输入成本。

**执行方式：** 所有功能块通过 `Read("references/xxx.md")` 加载，**不使用 `Skill()` 调用子 skill**（避免前缀切换导致缓存未命中）。

### 🧠 资源控制（防止死机 — 最高优先级）

**核心原则：精准限流 Python 子进程（内存杀手），不限制网络 I/O。**

> 每个 Python 脚本 `import pandas` 消耗 500MB-1GB 内存，并行 3-4 个 = 内存耗尽 → 死机。
> WebSearch/WebFetch 只是网络请求，几乎不吃本地内存，无需严格限制。

| 资源 | 限制 | 原因 |
|------|:---:|------|
| **Bash/Python** | **严格串行，每次 1 个** | `import pandas` = 500MB-1GB/进程，内存杀手 |
| **数据合并** | 多个行情/财报查询合并到 1 个 Python 脚本 | 减少 import 次数 |
| **WebSearch** | 最多 4 个并行 | 网络 I/O，不吃内存，适度并行加速 |
| **WebFetch** | 最多 3 个并行 | 同上 |
| **Read** | 按需加载，禁止预加载全部 reference | 控制上下文体积 |
| **HTML 模板** | 禁止 Read `dashboard-template.html` | 130KB 模板撑大上下文 |

**没有限制的：** Write/Edit/Glob/Grep/Task* 等轻量操作，正常使用即可。

---

## 路由决策树

收到用户请求后，按以下决策树确定执行路径：

```
用户请求
├── 快捷命令
│   ├── /analyze <公司名>     → Read references/company-analysis.md
│   ├── /compare <A> <B>      → Read references/company-analysis.md §多公司对比
│   ├── /industry <产业名>    → Read references/industry-insight.md
│   ├── /quote <代码>          → 执行 data-hub §realtime_quote
│   ├── /quick <公司名>        → 执行 data-hub §realtime_quote + §eps_forecast
│   ├── /track [price|news|alert] → Read references/portfolio.md §每日跟踪
│   ├── /macro                   → Read references/macro-analysis.md
│   ├── /macrodata [日期|save]    → Read references/macro-monitor.md，过去24h宏观数据/政策+指标科普日报
│   ├── /lithium                 → Read references/industry-lithium.md
│   ├── /postmarket [日期]        → 执行 scripts/postmarket_report.py，单页常驻 盘后简报.html 原地更新（策略/本轮调整/持仓影响/关键位/作战计划/明日关注/复盘/盘后热点）+ 📓投资日志（journal+投资日志.md）+ 页内🔄刷新 → ai_agent/stock_platform/报告/A股盘后简报/
│   ├── /holdings [guide|verify]  → 执行 scripts/holdings_guide.py，早间持仓指引(含盘前外盘/开盘情景/事件与短期催化/事件日历/深度传导)/晚间验证复盘；指引/复盘单页常驻+投资日志总览+页内🔄刷新 → ai_agent/stock_platform/报告/持仓追踪/
│   ├── /etf [日期|index|refresh] → 执行 scripts/etf_flow_daily.py，每日国家队ETF买卖+逐ETF明细+日期索引 → ai_agent/stock_platform/报告/ETF资金流/
│   ├── /crowding [日期|index]    → 执行 scripts/crowding_daily.py，A股交易拥挤度日报（换手/成交分位+风格/板块/情绪/杠杆）+日期索引 → ai_agent/stock_platform/报告/A股拥挤度/
│   ├── /marketline               → 执行 scripts/market_pulse.py，市场主线多周复盘（全动态：主线/弱势/妖股/情绪周期/转折点/情景/持仓影响/建议跟踪）→ 专题研究/
│   ├── /bottom [refresh]         → 执行 scripts/bottom_stage.py，当日数据+动态阶段判断/情景概率/仓位建议+报告HTML同步 → ai_agent/stock_platform/报告/底部推演/
│   └── /timing [--bootstrap|--open|--refresh] → 执行 scripts/deriv_timing.py，期权期货+跨市场七因子大盘择时评分日报（0-100分+仓位建议+跨市场相对强弱）→ ai_agent/stock_platform/报告/大盘择时/
│
├── 包含「分析/研究/尽调/怎么样」+ 公司名
│   → Read references/company-analysis.md，按 18 模块完整执行
│
├── 包含「行情/价格/PE/PB/市值/K线/走势」+ 公司名
│   → Read references/data-implementations.md §行情层，按 action 表执行
│
├── 包含「产业/行业/赛道/产业链/看板/全景」+ 产业名
│   → Read references/industry-insight.md，按 Workflow A 生成 HTML 看板
│
├── 包含「24h/快讯/今日/今天」+ 产业名
│   → Read references/industry-insight.md §Workflow B，生成快讯看板
│
├── 包含「比较/对比/VS/vs/哪个更好」+ 多个公司名
│   → Read references/company-analysis.md §多公司对比（十维度框架）
│
├── 包含「财报/三表/利润表/现金流」+ 公司名
│   → Read references/data-implementations.md §财报层
│
├── 包含「研报/机构观点/评级」+ 公司名/关键词
│   → Read references/data-implementations.md §研报层
│
├── 包含「国家队ETF/ETF资金流/ETF申赎/ETF买入/汇金ETF」或 etf
│   → 执行 scripts/etf_flow_daily.py，生成每日买卖报告+逐ETF明细+日期索引 → ai_agent/stock_platform/报告/ETF资金流/
│
├── 包含「交易拥挤度/拥挤度/换手率分位/成交拥挤」或 crowding
│   → 执行 scripts/crowding_daily.py，生成拥挤度日报（可逐日更新）→ ai_agent/stock_platform/报告/A股拥挤度/
│
├── 包含「底部/底部推演/市场底/政策底/阶段①」或 bottom
│   → Read references/bottom-stage.md；执行 scripts/bottom_stage.py（当日成交额/涨停+动态判断+报告同步）→ ai_agent/stock_platform/报告/底部推演/
│
├── 包含「大盘择时/期权期货择时/基差/PCR/隐含波动率/波指/QVIX/股指期货持仓/derivatives timing」或 timing
│   → Read references/derivative-timing.md；执行 scripts/deriv_timing.py（七因子0-100评分+仓位建议+跨市场相对强弱面板+HTML日报）→ ai_agent/stock_platform/报告/大盘择时/
│
├── 包含「资金流向/北向/龙虎榜/融资融券/大宗交易/解禁/分红」
│   → Read references/data-implementations.md §信号层 / §资金面
│
├── 包含「技术分析/量价/走势/主力/吸筹/洗盘/均线/支撑/阻力/超买超卖/买点/抄底/黄金坑/超跌反弹/卖点/止盈/止损/离场」+ 公司名
│   → Read references/technical-analysis/README.md，按 6 种方法执行（买卖点另加 buy-points/sell-points）
│
├── 包含「碳酸锂/锂矿/锂行业/锂产业」+ 不含具体公司名
│   → Read references/industry-lithium.md，按 15 维度分析碳酸锂行业
│   → 📁 输出：C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\碳酸锂\碳酸锂行业深度研究报告_YYYY-MM-DD.md
│
├── 包含「追踪持仓/持仓跟踪/每日追踪/track/扫描持仓」
│   → Read references/portfolio.md，按 8 维度扫描全部持仓
│   → 📁 输出：C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\持仓追踪\持仓追踪日报_YYYY-MM-DD.md
│
├── 包含「宏观数据监控/每日宏观数据/过去24小时宏观/今日宏观数据」或 /macrodata
│   → Read references/macro-monitor.md，生成过去24小时宏观数据日报（每指标必附科普；save 可落盘）
│
├── 包含「宏观/宏观周报/每周宏观/宏观分析/macro」+ 不含公司名/产业名
│   → Read references/macro-analysis.md，生成 8 维度宏观周报 → 保存到 ai_agent/每周宏观/
│
├── 「buddy info」→ 执行 commands/info.md（更新跟踪赛道）
├── 「buddy add X」→ 执行 commands/add.md（新增跟踪赛道）
│
└── 其他 → 判断是否属于以上类别，若是则路由；若不是则告知能力边界
```

### 快速参考卡

| 用户说 | 执行 |
|--------|------|
| 「/analyze 宁德时代」或「分析一下宁德时代」 | Read references/company-analysis.md → 18模块 + 8a 一手资料 + 16a 题材催化 + 13a 双轨买卖建议 |
| 「/quote 600309」或「万华化学什么价格」 | 实时行情（PE/PB/市值/换手） |
| 「/quick 宝丰能源」 | 快速估值快照（PE/市值/EPS/PEG） |
| 「/compare 宁德时代 比亚迪」或「哪个更好」 | 十维度对比表 |
| 「/industry AI半导体」 | HTML 产业看板（panel-advice 含四档个股 + ≥3 只 ETF/基金） |
| 「AI 产业今天有什么消息」 | HTML 快讯看板 |
| 「宁德时代财报」 | 三表数据（新浪/利润+资产+现金） |
| 「搜一下锂电研报」 | 东财 reportapi 研报列表 |
| 「北向资金/龙虎榜/融资融券」 | 对应数据表格 |
| 「技术分析/量价/走势/主力」+ 公司名 | 6种方法全部加载，多维度交叉验证 |
| 「现在能不能买/是不是买点/抄底/黄金坑」+ 公司名 | 买点识别（二波回调修复 / 黄金坑超跌反弹）+ 均线 |
| 「要不要卖/止盈止损/离场」+ 公司名 | 卖点体系（放量滞涨/破MA20减半/破MA60清仓/移动止损）+ 均线 |
| 「追踪持仓」或「/track」 | 8维度扫描17只持仓股（公告/政策/价格/异动/研报） |
| 「宏观周报」或「/macro」 | 8维度全球宏观分析（央行/数据/汇率/商品/地缘）→ 保存每周宏观/ |
| 「宏观数据监控」「每日宏观数据」或「/macrodata」 | 过去24小时国内外数据+政策+指标科普日报（可指定日期，save 保存） |
| 「盘后简报」「收盘复盘」或「/postmarket」 | 单页常驻 盘后简报.html（原地更新，不新增每日HTML）：大盘策略/本轮调整/📌持仓影响/关键价位/条件化作战计划/未来1–3日关注/自动复盘/盘后热点 + 📓投资日志（journal+投资日志.md）+ 页内🔄刷新 → ai_agent/stock_platform/报告/A股盘后简报/ |
| 「市场主线」「主线复盘」「妖股生态」或「/marketline」 | 市场主线多周复盘（全动态：主线/弱势/妖股/情绪周期/转折点/情景/持仓影响/建议跟踪）→ ai_agent/stock_platform/报告/分析报告/专题研究/ |
| 「持仓操作指引」「持仓验证」「/holdings」 | 早间持仓指引（含盘前外盘/开盘情景/持仓隔夜影响/事件与短期催化/事件日历/深度传导）+逐股操作；收盘后验证评分；指引/复盘单页常驻原地更新 + 投资日志总览 + 页内🔄刷新 → ai_agent/stock_platform/报告/持仓追踪/ |
| 「国家队ETF」「ETF资金流」「/etf」 | 每日宽基ETF净买入/净卖出+逐ETF明细+日期索引 → ai_agent/stock_platform/报告/ETF资金流/ |
| 「交易拥挤度」「拥挤度报告」「/crowding」 | 每日拥挤度 HTML（综合评分+换手/成交分位+风格/板块/情绪/杠杆，可逐日更新）→ ai_agent/stock_platform/报告/A股拥挤度/ |
| 「底部」「底部推演」「市场底」「/bottom」 | 当日最新数据重算四阶段/18项信号/三情景概率/仓位建议，动态判断+报告HTML同步 → ai_agent/stock_platform/报告/底部推演/ |
| 「大盘择时」「期权期货择时」「相对强弱/外强内弱怎么用」「/timing」 | 期权期货+跨市场七因子综合评分（隐波分位/PCR×2/增仓共振/成交持仓比/IC基差/跨市场相对强弱反转）→ 0-100分+状态+参考仓位+跨市场面板+HTML日报 → ai_agent/stock_platform/报告/大盘择时/ |
| 「分析碳酸锂」或「/lithium」 | 15维度碳酸锂行业分析（价格/供给/需求/库存/非洲锁矿/政策/预测） |

---

# Part A：数据中枢（~50 行摘要）

> 完整 Python 实现 → `Read("references/data-implementations.md")`

## 28 个 Action 速查

| 域 | Action | 说明 | 必需参数 |
|----|--------|------|---------|
| **行情** | `daily_kline` | 日K线(mootdx) | code, [limit=30] |
| | `weekly_kline` / `monthly_kline` | 周/月K线 | code, [limit] |
| | `realtime_quote` | 实时行情(PE/PB/市值) | code |
| | `baidu_kline_ma` | K线带MA5/10/20 | code |
| | `batch_daily_kline` / `batch_realtime` | 批量 | codes |
| **财报** | `income_statement` | 利润表 | code |
| | `balance_sheet` | 资产负债表 | code |
| | `cash_flow` | 现金流量表 | code |
| | `financial_snapshot` | 季报快照(37字段) | code |
| | `eps_forecast` | 一致预期EPS | code |
| **研报** | `reports_by_stock` | 按标的搜研报 | code |
| | `reports_by_topic` | 按主题搜研报 | keywords |
| | `download_report_pdf` | 下载研报PDF | info_code, date, org, title |
| | `iwencai_search` | NL语义搜索(需Key) | query |
| **信号** | `hot_stocks` | 强势股+题材归因 | [date] |
| | `northbound_flow` | 北向资金 | 无 |
| | `concept_blocks` | 概念板块归属 | code |
| | `dragon_tiger` / `daily_dragon_tiger` | 个股/全市场龙虎榜 | code / [date] |
| | `lockup_expiry` | 解禁日历 | code |
| | `industry_ranking` | 行业板块排名 | [top_n=20] |
| **资金** | `fund_flow_minute` / `fund_flow_120d` | 分钟/120日资金流 | code |
| | `margin_trading` | 融资融券 | code |
| | `block_trade` | 大宗交易 | code |
| | `holder_change` | 股东户数变化 | code |
| | `dividend_history` | 分红送转 | code |
| **基础** | `stock_info` | 个股基本信息 | code |
| | `f10_info` | F10公司资料(9类) | code |
| | `stock_news` / `market_news` / `global_news` | 新闻 | code / 无 |
| | `announcements` | 巨潮公告 | code |
| **技术** | `financial_indicators` | RSI/MACD/BOLL | code |

## 通用 Helper

```python
import requests, urllib.request, re, json, time, math
from datetime import datetime, timedelta, date as date_type
from pathlib import Path
import pandas as pd

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

def get_prefix(code: str) -> str:
    if code.startswith(("6", "9")): return "sh"
    elif code.startswith("8"): return "bj"
    else: return "sz"

DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
def eastmoney_datacenter(report_name, columns="ALL", filter_str="", page_size=50,
                          sort_columns="", sort_types="-1") -> list:
    params = {"reportName": report_name, "columns": columns, "filter": filter_str,
              "pageNumber": "1", "pageSize": str(page_size),
              "sortColumns": sort_columns, "sortTypes": sort_types,
              "source": "WEB", "client": "WEB"}
    r = requests.get(DATACENTER_URL, params=params, headers={"User-Agent": UA}, timeout=15)
    d = r.json()
    return d["result"]["data"] if d.get("result") and d["result"].get("data") else []
```

### 腾讯财经字段索引

| 索引 | 含义 | 索引 | 含义 |
|------|------|------|------|
| 3 | 当前价 | 4 | 昨收 |
| 31 | 涨跌额 | 32 | 涨跌幅% |
| **38** | **换手率%** | **39** | **PE(TTM)** |
| **43** | **振幅%（⚠️不是PB!）** | **44** | 流通市值(亿) |
| **45** | **总市值(亿)（A+H用此）** | **46** | **PB** |
| 47 | 涨停价 | 48 | 跌停价 |
| 52 | PE(静) | 49 | 量比 |

---

# Part B：公司深度分析（~80 行摘要）

> 完整工作流 → `Read("references/company-analysis.md")`
> 详细代码/图表规范 → `Read("references/company-workflow.md")`
> 多模型估值公式 → `Read("references/company-valuation.md")`
> 竞争对手映射 → `Read("references/company-competitors.md")`

## 18 模块 + 8a/13a/16a 必选清单

| # | 模块 | 最低要求 |
|---|------|---------|
| 1 | 行业趋势与周期 | ≥3个子行业 + 周期位置判断 |
| 2 | 公司成长史 | 时间轴≥6个里程碑 + 竞争力演变 |
| 3 | 核心业务与产品 | 业务结构表 + 各产品5年趋势 |
| 3a | **🔎 最近两个季度深度拆解** | 最新2份财报拆到**单季**：营收/利润/毛利率/现金流 + 分部 + 产销/订单/开工/库存/价格 + 指引 + 财报后股价反应（**所有公司必做，独立成节**） |
| 4 | 产品价格/成本追踪 | 近5年价格/销量/毛利率逐年数据 + 原材料走势 |
| 4a | 矿产品/金属属性(资源型) | 属性→用途推导链 + 终端应用全景表 |
| 5 | 海外业务 | 收入占比趋势 + 区域布局 + 风险 |
| 6 | 成本结构 | 成本拆解≥5项 + 行业对标 + 2年预测 |
| 7 | 竞争对手分析 | 全球/国内排名 + 3-5家深度对比≥8指标 |
| 8 | 近5年财务 | 年度≥10指标 + 逐季度20期 + Mermaid折线图 |
| 8a | **📚 近3-5年年报经营复盘** | 年报财务+分业务/地区+产销/产能/库存+客户/供应商+研发/员工+MD&A/风险原文；近24个月公告时间轴；公司官网核对（所有公司必做） |
| 9 | 多模型估值 | ≥3营收模型 + ≥3利润模型 + 情景定价(3档概率) |
| 10 | 高管与股权 | 核心管理层 + 前十大股东 + 股东户数趋势 |
| 11 | 风险与展望 | 风险矩阵≥6项 + 催化剂≥4项 |
| 12 | 综合评估 | 亮点≥4 + 风险≥3 + 一句话总结 |
| 13 | 历史行情复盘 | 近1-2年重大波段 + β vs α 对标 + **🆕 6种短期技术分析（量价/均线/MACD/BOLL-RSI-KDJ/威科夫/买点识别）** |
| **13a** | **🎯 双轨买卖建议** | 估值/配置轨（评级/合理价/配置区间/目标/基本面止损/仓位）+ 短线/技术轨（≥3种信号/触发/买入区/技术止损/目标1·2/仓位/周期/失效）+ 一致性结论（**所有公司必做**） |
| 14 | 行业供需与产业链 | 供需格局表 + 产能利用率 + **行业扩产/产能出清四态/集中度/内卷低价竞争 + 提价降价三情景** + 定价权分析 |
| 15 | 绿电与能源(高能耗) | 绿电直连/绿证 + 电价弹性 + 碳足迹合规 |
| 16 | 科技属性/AI映射 | 产品×AI/芯片映射 + 三层战略规划（所有公司必做） |
| **16a** | **🎭 题材图谱与催化弹性** | 主营/延伸/概念三层题材 + 收入/订单证据 + 真伪验证 + 历史 beta/胜率/超额 + 大波动归因 + 未来1–3个月催化日历（**所有公司必做**） |
| 17 | **🏰 护城河** | 五类护城河判定 + ROIC-WACC/毛利率溢价/份额趋势量化 + 宽窄评级 + 趋势 + 估值含义（**所有公司必做**） |
| 18 | **💎 资产盘点与稀缺性** | 五类资产清单（有形/无形/金融/人力组织/生态流量）+ 逐项稀缺性评级（独占/寡头/稀缺/充足/过剩）+ 量化证据 + 可复制性/替代风险 + 稀缺性趋势 + 估值含义（**所有公司必做**） |

## 执行流程（Phase 0-8 摘要）

```
Phase 0: 公司识别 → Step 0.6 检查已有研报(Glob公司资料/) → 增量更新 or 新建
Phase 0: 行情数据 → stock-data-hub realtime_quote + kline + baidu_kline_ma
Phase 0.5: 一手资料 → 近3-5年年报（财务+经营/MD&A/风险原文）+ 近24个月公告时间轴 + 公司官网核对（详见 references/company-primary-sources.md）
Phase 0.8: 历史行情复盘 → WebSearch 涨跌波段 + 催化因素 + β vs α
Phase 1: 行业趋势 → 子行业分析 + 周期位置 + 政策监管
Phase 2: 公司成长史 → 创始人/里程碑/竞争力演变
Phase 3.0: 最近两季拆解 → 最新2份财报拆单季 + 生产经营（产销/订单/开工/库存/价格/指引）→ 详见 references/company-analysis.md §Phase 3.0
Phase 3: 核心业务 → 产品线价格/产量/供需 + 月度折线图 + 海外业务
Phase 3.5: 题材图谱与催化弹性 → 主营/延伸/概念三层 + 真伪验证 + 历史 beta/胜率 + 大波动归因 + 未来1–3个月催化日历（详见 references/company-theme-catalysts.md）
Phase 4: 成本结构 → 原料采购 + 成本拆解 + 行业对标 + 绿电分析
Phase 5: 竞争对手 → 全球/国内排名 + 8指标深度对比
Phase 5.5: 护城河 → 五类判定 + 量化锚 + 宽窄评级 + 趋势 + 估值含义
Phase 5.6: 资产盘点与稀缺性 → 五类资产清单 + 稀缺性评级 + 可变性 + 估值含义 → 详见 references/company-analysis.md §Phase 5.6
Phase 6: 近5年财务 → 三表 + 现金流 + 7组Mermaid折线图
Phase 6.5: 多模型估值 → ≥3营收模型 + ≥3利润模型 + 三档情景定价
Phase 7: 高管股权 → 管理层 + 前十大股东 + 机构持仓
Phase 8: 风险展望 → 风险矩阵 + 催化剂 + 监管处罚搜索
Phase 8.5: 双轨买卖建议 → 估值/配置轨 + 短线/技术轨（触发/买入区/止损/目标/仓位/周期/失效）+ 一致性结论（详见 references/company-trade-plan.md）
```

## 多公司对比：十维度框架

| # | 维度 | 权重 | 评分要点 |
|---|------|:---:|------|
| 1 | 基本面 | 15% | 行业地位、业务结构、成长性 |
| 2 | 估值 | 15% | PE/PB/PEG、历史分位、行业对比 |
| 3 | 商业模式/护城河 | 15% | 品牌/技术/网络效应/规模/转换成本 |
| 4 | 盈利质量 | 10% | 毛利率/净利率/ROE/现金流质量 |
| 5 | 成长性 | 15% | 收入/利润增速、产能规划、新业务 |
| 6 | 管理层 | 8% | 经验/稳定性/激励机制/诚信记录 |
| 7 | 资产负债 | 7% | 负债率/偿债能力/融资需求 |
| 8 | 筹码/情绪 | 7% | 股东户数趋势/机构持仓/北向资金 |
| 9 | 风险矩阵 | 5% | 行业风险/公司风险/估值风险 |
| 10 | ESG/治理 | 3% | 环保/社会责任/公司治理 |

## 报告输出规范

- MD 默认路径：`C:\Users\dongyongkang\OneDrive\2. 学习\5. 投资\公司资料`
- 文件名：`[公司名]_深度研究报告_[模型名].md`
- 子目录：锂电→`1. 电池/`、化工→`2. 化工/`、有色→`3. 有色/`…
- **HTML 成品统一输出**：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\分析报告\公司深度\`（平台报告中心与 /catalog 自动收录）

---

# Part C：产业洞察（~50 行摘要）

> 完整规范 → `Read("references/industry-insight.md")`
> HTML生成/验证脚本 → `Read("references/industry-workflow.md")`
> 产业框架定义 → `Read("references/industry-list.md")`
> 数据源映射 → `Read("references/industry-sources.md")`

## Workflow A：产业全景洞察

```
Step 0: 本地研报优先（PyPDF2 提取 3-5 份核心研报）
Step 1: 确认产业框架（references/industry-list.md 预定义 or WebSearch 动态生成）
Step 2: 逐维度串行采集（政策→行业数据→技术→公司动态→产业链），每维度≥2来源，一次一个
Step 3: 整合6层深度（产业定位/市场体量/产品零件/技术路线/供需格局/核心公司）
Step 4: 生成 HTML SPA 看板 → 运行验证脚本 → 打开预览
Step 5: 必选投资建议面板 panel-advice（四档个股分层 + ≥3只ETF/基金配置 + 具体买卖价/仓位上限/条件化指令/逐票持仓动作/事件日历）
```

📁 HTML 成品输出：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\分析报告\产业洞察\`（专题/宏观等分析 HTML → `分析报告\专题研究\`）

## 6 层深度结构

| # | 层 | 核心内容 |
|---|-----|---------|
| 1 | 产业定位与重要性 | 战略地位 + 驱动逻辑链 |
| 2 | 市场体量与用量 | 全球/中国规模 + CAGR + 用量数据 |
| 3 | 产品零件/材料及价格 | 零部件表（用量/单价/供应商/国产化率/趋势） |
| 4 | 技术路线与竞争格局 | 主流路线 + CR3/CR5 + 国产vs外资 |
| 5 | 供需格局 | ⚖供给端 + 📈需求端 2列卡片 |
| 6 | 核心公司分析 | 公司表（PE/EPS/毛利率/评分）+ Modal弹窗 |

## SPA 面板 + Modal 规范

| 面板 ID | 内容 |
|---------|------|
| `panel-home` | Hero 首页（Logo + 关键数字卡片） |
| `panel-overview` | 📋 总览（各赛道概览） |
| `panel-{sector}` | 6 层深度分析 |
| `panel-news24h` | 📡 24h 快讯（红点提示） |
| `panel-advice` | 💰 投资建议（必选）：四档分层+买入/目标/止损价位+仓位与批次+条件化指令+持仓动作+事件日历 |

**Modal 弹窗：** 每个核心公司可点击 → 10项指标 + AI建议（通过 stock-data-hub 实时估值多因子计算）+ ✅优势 ⚠️劣势 ⚡催化剂

## CSS 主题（浅色默认 + 深色可切换，必选）

- **默认浅色**（暖白纸感）；导航栏右侧提供「🌙 夜间 / ☀️ 白天」切换，localStorage 持久化（key: `theme`），首屏内联脚本防闪烁。
- 禁止只做单一深色主题；深色为可选覆盖（`body.dark`）。
- 完整变量与实现 → `references/industry-workflow.md` §样式变量。

> HTML 看板模板 → `assets/dashboard-template.html`

---

# Part D：短期技术分析（~30 行摘要）

> 完整方法 → `Read("references/technical-analysis/README.md")`
> 量价关系 → `Read("references/technical-analysis/volume-price.md")`
> 均线系统 → `Read("references/technical-analysis/moving-averages.md")`
> MACD → `Read("references/technical-analysis/macd.md")`
> BOLL+RSI+KDJ → `Read("references/technical-analysis/boll-rsi-kdj.md")`
> 威科夫模型 → `Read("references/technical-analysis/wyckoff.md")`
> 买点识别 → `Read("references/technical-analysis/buy-points.md")`
> 卖点体系 → `Read("references/technical-analysis/sell-points.md")`

## 触发规则

| 用户说 | 执行 |
|--------|------|
| 「技术分析/量价/走势/主力/吸筹/洗盘」+ 股票 | 加载全部 6 种方法，多维度交叉验证 |
| 「均线/支撑/阻力/金叉/死叉」+ 股票 | 量价 + 均线 + MACD |
| 「超买/超卖/RSI/布林带」+ 股票 | BOLL/RSI/KDJ + 量价 |
| 「买点/抄底/回调买/第二波/黄金坑/超跌反弹/跌到位没」+ 股票 | 买点识别 + 均线 |
| 「卖点/止盈/止损/离场/持仓怎么卖/要不要卖」+ 股票 | 卖点体系 + 均线 |
| 个股深度分析（/analyze 或「分析XX」） | 模块13（历史行情复盘）必须使用全部 6 种方法 |

## 六种方法清单

| # | 方法 | 文件 | 核心判断 |
|---|------|------|---------|
| 1 | 量价关系 | `volume-price.md` | 放量涨=主力买；缩量跌=洗盘；低位放量>高位放量=吸筹 |
| 2 | 均线系统 | `moving-averages.md` | 多头排列(短>中>长)=上升趋势；MA20是最重要中期均线 |
| 3 | MACD | `macd.md` | 金叉=转多；底背离=强反转信号；BAR放大=动能增强 |
| 4 | BOLL+RSI+KDJ | `boll-rsi-kdj.md` | RSI<30超卖反弹；BOLL收窄变盘；三者综合判断 |
| 5 | 威科夫模型 | `wyckoff.md` | SC→Spring→SOS→LPS→Markup 吸筹到拉升的完整路径 |
| 6 | 买点识别 | `buy-points.md` | 6种经10股回测验证：20日新高放量/MACD零上金叉/涨停回踩MA5/浅回调/二波(需牛市环境)/黄金坑(严格版小仓)；双底/粘合/破年线已证伪 |

## 执行流程

```
Step 1: 数据准备 → 腾讯财经API获取60-120日前复权日K线（买点识别需≥120日）
Step 2: 六法并行计算（1个Python脚本，单次import）
Step 3: 逐法输出：关键数值表 + 信号判据 + 一句话结论
Step 4: 六法交叉验证：统计多空信号比，判断一致性
Step 5: 输出关键技术位：支撑/压力/止损
Step 6: 与基本面交叉：技术信号 vs 公司事件（业绩/制裁/增持等）
```

## 分析纪律（技术面）

1. **必须六种方法全部使用**：个股深度分析不得只用1-2种方法，必须六维交叉验证
2. **量价是底层语言**：所有技术分析必须以量价关系为基础，其他指标为辅助
3. **背离是最强信号**：量价背离 > MACD背离 > RSI背离，出现背离必须重点标注
4. **与基本面互相印证**：技术信号必须与公司事件时间线交叉（如SOS日=业绩预告日？Spring日=制裁利空出尽？）
5. **不单独给交易建议**：技术分析结论必须声明「纯技术判断，需结合基本面综合决策」

---

## 分析纪律

### 执行纪律（精准限流：卡 Python，放网络）
1. **Bash/Python 严格串行**：每次 1 个 Python 脚本，等完成再发下一个（内存杀手）
2. **合并数据查询**：多个行情/财报请求合并为一个 Python 脚本（单次 import pandas）
3. **WebSearch ≤4 并行**：网络 I/O 不吃内存，适度并行加速
4. **WebFetch ≤3 并行**：同上
5. **Read 按需加载**：用到哪个读哪个，禁止预加载全部 reference；禁止 Read HTML 模板

### 时效与记忆纪律（每次股票问答必守）

**记忆目录：本 skill 的 `memory/`（股票记忆随 skill 存放，索引 `memory/MEMORY.md`）。**

1. **先读记忆再取最新**：分析前先 `Read("memory/MEMORY.md")` 定位相关快照并按需读取，然后抓最新行情/资讯/公告/政策（realtime_quote、news、announcements、研报、WebSearch）；**价格/估值/目标价一律以最新数据为准**，记忆只提供背景、判断与历史脉络
2. **陈旧即更新**：核对快照日期 vs 最新财报/公告/重大事件；跨财报季、目标价被穿越、逻辑被事件改变 → 先更新记忆再作答，并在回答中标注「已更新」
3. **分析后沉淀**：每次深度分析/追踪结束，创建或更新 `memory/{公司}-{YYYY-MM}-snapshot.md`（已有则原地更新）：行情快照+核心判断+目标价/买卖区间+止损+跟踪点+报告路径；同步刷新 `memory/MEMORY.md` 索引行

### 内容纪律
5. **必须查询机构观点**：分析结论前搜索券商研报交叉验证
6. **数据交叉验证**：关键指标（产能/价格/销量/市占率）≥2个独立来源
7. **优先增量更新**：Glob 检查已有研报 → 刷新而非重写
8. **报告自动保存**：MD → `C:\Users\dongyongkang\OneDrive\2. 学习\5. 投资\公司资料\`；**所有分析类 HTML 成品 → `...\stock_platform\报告\分析报告\{公司深度|产业洞察|专题研究}\`**（公司深度/产业洞察 HTML 生成后必须运行 `py scripts/inject_report_refresh.py --file <html>` 注入刷新控件，详见 references/report-refresh.md）
9. **禁止压缩终端数据**：产能/项目列表/价格序列必须完整逐条写入
10. **高能耗行业必须分析绿电**：绿电直连/绿证/源网荷储 + 碳足迹合规
11. **必须深挖最近两个季度**：以最新 2 份财报的**单季**数据为核心展开，单季环比拐点必须标注；HK/互联网公司用 DAU/MAU/GMV/ARPU/ECPM 替代产销口径，禁止只写累计数
12. **必须盘点资产与稀缺性**：列出有形/无形/金融/人力组织/生态流量五类资产，逐项判定稀缺性（独占/寡头/稀缺/充足/过剩）并给出量化证据；有资产 ≠ 稀缺，须排除伪稀缺
13. **任何报告必须参考用户持仓**：生成报告前先运行 `py scripts/holdings_context.py`（或读取 `报告/持仓追踪/持仓快照_latest.json`），并在报告中加入「📌 持仓影响/持仓视角」小节——按主题列出受影响持仓、今日涨跌与方向判断（详见 references/holdings-context.md）
14. **产业报告必须给可执行建议**：独立 `panel-advice`，含四档个股分层（核心/弹性/主题/回避）、**≥3 只 ETF/基金配置**（代码/规模/成交/费率/仓位/买入区间或定投）、具体买入/目标/止损价位（MA20/60、前高前低交叉验证）、仓位上限与分批、条件化买卖指令、逐票持仓动作、事件日历；禁止「逢低关注」式表述（详见 references/industry-insight.md §Step 5）
15. **公司分析必须读一手资料**：近 3–5 年年报的财务+经营信息（分业务/地区、产销/产能、客户/供应商、研发/员工、MD&A、风险原文）+ 近 24 个月公告时间轴 + 公司官网核对，报告设「📚 一手资料与经营复盘」独立章节；关键数据 ≥2 源，缺失须标注（详见 references/company-primary-sources.md）
16. **公司分析必须给双轨买卖建议**：估值/配置轨（评级/合理价/配置区间/目标/基本面止损/仓位周期）+ 短线/技术轨（方向/≥3种方法信号/触发条件/买入区/技术止损/目标1·2/短线仓位/持有周期/失效条件）+ 双轨一致性结论（共振/配置可交易等/只做短线/回避）；禁止只给目标价、不给短线触发与止损（详见 references/company-trade-plan.md）
17. **公司分析必须梳理题材与催化**：主营/延伸/概念三层题材、收入/订单证据、真伪验证、历史 beta/胜率/超额、个股大波动归因、未来 1–3 个月催化日历；纯概念不得给估值溢价，结论与估值/双轨建议一致（详见 references/company-theme-catalysts.md）
18. **公司分析必须判断供需与价格趋势**：分产品供需 + 行业扩产（在建/拟建/投产节奏、产能-需求增速差）+ 产能出清（亏损面/现金成本/开工率/资本开支→四态）+ 集中度（CR3/CR5 趋势、新进入者）+ 内卷/低价竞争评估 + 提价/持平/降价三情景及盈利弹性；价格假设必须进入估值并与风险/催化/结论互咬（详见 references/company-workflow.md §Phase 3.6）

---

## 关联资源索引

### 此 Skill 内部（通过 Read 加载，同前缀，不破坏缓存）

| 文件 | 内容 | 行数 |
|------|------|------|
| `references/data-implementations.md` | 全部 Python 实现代码（28 action） | ~2100 |
| `references/company-analysis.md` | 15 模块详细工作流 + Phase 0-8 | 待创建 |
| `references/company-primary-sources.md` | 🆕 公司一手资料：近年年报经营信息/公告时间轴/官网核对 | ~120 |
| `references/company-trade-plan.md` | 🆕 双轨买卖建议：估值轨+技术短线轨+一致性矩阵 | ~120 |
| `references/company-theme-catalysts.md` | 🆕 题材图谱与催化弹性：三层题材/真伪/事件研究/催化日历 | ~130 |
| `references/company-workflow.md` | 图表规范/代码示例/行情输出规范 | ~1560 |
| `references/company-valuation.md` | 多模型估值公式 | ~460 |
| `references/company-finance.md` | 财务指标定义 | ~380 |
| `references/company-framework.md` | 分析框架 | ~190 |
| `references/company-competitors.md` | 竞争对手映射 | ~180 |
| `references/industry-insight.md` | 产业洞察规范 + 24h快讯工作流 | 待创建 |
| `references/industry-workflow.md` | HTML生成细节/验证脚本/CSS | ~730 |
| `references/industry-list.md` | 预定义产业框架 | ~250 |
| `references/industry-sources.md` | 数据源映射表 | ~130 |
| `references/technical-analysis/README.md` | 🆕 技术分析方法索引（6种） | ~120 |
| `references/technical-analysis/volume-price.md` | 🆕 量价关系分析 | ~180 |
| `references/technical-analysis/moving-averages.md` | 🆕 均线系统 | ~160 |
| `references/technical-analysis/macd.md` | 🆕 MACD指标 | ~150 |
| `references/technical-analysis/boll-rsi-kdj.md` | 🆕 BOLL+RSI+KDJ | ~170 |
| `references/technical-analysis/wyckoff.md` | 🆕 威科夫吸筹/派发模型 | ~180 |
| `references/technical-analysis/buy-points.md` | 🆕 买点识别（6种回测验证买点+证伪清单） | ~410 |
| `references/technical-analysis/sell-points.md` | 🆕 卖点体系（551笔卖出规则回测+买卖配对矩阵） | ~140 |
| `references/watchlist.md` | 研究跟踪池（锂电/PCB/光模块/化工…） | ~200 |
| `references/portfolio.md` | 🆕 持仓跟踪清单（17只/8维度每日扫描） | ~250 |
| `references/macro-analysis.md` | 🆕 每周宏观分析方法论（8维度/持仓映射） | ~120 |
| `references/macro-monitor.md` | 🆕 每日宏观数据监控（24h采集/科普库/输出模板） | ~330 |
| `references/holdings-context.md` | 🆕 持仓上下文（任何报告必读：持仓清单/实时快照/主题→板块映射/持仓影响写法） | ~90 |
| `references/report-refresh.md` | 🆕 报告刷新控件（公司+产业报告必注入：脚本/API/排障） | ~55 |
| `references/industry-lithium.md` | 🆕 碳酸锂行业分析方法论（15维度/矿端全景） | ~100 |
| `references/bottom-stage.md` | 🆕 底部四阶段/18项信号/动态判断与刷新口径 | ~120 |
| `references/derivative-timing.md` | 🆕 大盘择时：期权期货+跨市场七因子/权重/验证/纪律/缓存口径（/timing） | ~160 |
| `skill-guide.html` | 👀 可视化完整使用指南（浏览器打开） | HTML |
| `assets/dashboard-template.html` | HTML 看板模板 | ~130KB |

### Commands

| 命令 | 文件 |
|------|------|
| `/analyze <公司名>` | `commands/analyze.md` |
| `/compare <A> <B>` | `commands/compare.md` |
| `/industry <产业名>` | `commands/industry.md` |
| `/quote <代码>` | `commands/quote.md` |
| `/quick <公司名>` | `commands/quick.md` |
| `/postmarket [日期]` | `commands/postmarket.md` |
| `/holdings [guide|verify] [日期]` | `commands/holdings.md` |
| `/etf [日期|index|refresh]` | `commands/etf.md` |
| `/crowding [日期|index]` | `commands/crowding.md` |
| `/bottom [refresh]` | `commands/bottom.md` |
| `/timing [--bootstrap|--open]` | `commands/timing.md` |
| `/marketline` | `commands/marketline.md` |
| `/macrodata [日期|save]` | `commands/macrodata.md` |
