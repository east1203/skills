# Buddy Stock — A 股/产业分析统一入口

## 设计理念

**一个前缀，全部能力。** 所有 A 股分析功能集成在 buddy_stock 单一 skill 中，DeepSeek 自动前缀缓存跨 session 命中，输入成本降至 0.3%。

### 缓存原理

```
之前：buddy_stock → Skill("company-analysis") → Skill("stock-data-hub")
       前缀1            前缀2 (CACHE MISS)         前缀3 (CACHE MISS)

之后：buddy_stock → Read("references/company-analysis.md")
       前缀1            追加上下文（前缀不变，CACHE HIT）
```

---

## 目录结构

```
buddy_stock/
├── SKILL.md                       # 319 行，统一前缀（核心）
├── README.md                      # 本文件
│
├── commands/                      # 快捷命令
│   ├── analyze.md                 # /analyze — 个股 15 模块深度分析
│   ├── compare.md                 # /compare — 多公司十维度对比
│   ├── industry.md                # /industry — 产业全景 HTML 看板
│   ├── quote.md                   # /quote  — 实时行情速查
│   ├── quick.md                   # /quick  — 快速估值快照
│   ├── add.md                     # /buddy add — 新增跟踪赛道
│   ├── info.md                    # /buddy info — 更新跟踪分析
│   └── info_list.md               # /buddy info_list — 查看跟踪清单
│
├── references/                    # 功能模块（按需 Read，不破坏前缀缓存）
│   ├── watchlist.md               # 跟踪标的池（锂电/PCB/光模块/化工…）
│   │
│   ├── data-implementations.md    # 全部 Python 实现（28 action, ~2100 行）
│   │
│   ├── company-analysis.md        # 公司分析：15 模块清单 + Phase 0-8 工作流
│   ├── company-workflow.md        # 图表规范 / 代码示例 / 行情输出规范
│   ├── company-valuation.md       # 多模型估值公式 + 情景定价
│   ├── company-finance.md         # 财务指标定义
│   ├── company-framework.md       # 分析框架
│   ├── company-competitors.md     # 竞争对手映射
│   ├── company-api.md             # API 映射
│   ├── company-watchlist.md       # 重要公司列表
│   │
│   ├── industry-insight.md        # 产业洞察规范（Workflow A/B）
│   ├── industry-workflow.md       # HTML 生成 / 验证脚本 / CSS 主题
│   ├── industry-list.md           # 预定义产业框架
│   ├── industry-sources.md        # 数据源映射表
│   └── industry-watchlist.md      # 产业 watchlist
│
└── assets/
    └── dashboard-template.html    # HTML SPA 看板模板 (~130KB)
```

---

## 路由规则

| 用户意图 | 触发方式 | 执行内容 |
|---------|---------|---------|
| 个股深度分析 | `/analyze 宁德时代` 或「分析宁德时代」 | 15 模块完整研报 |
| 多公司对比 | `/compare A B` 或「A和B哪个好」 | 十维度加权对比 |
| 产业全景 | `/industry AI半导体` 或「分析AI产业」 | HTML SPA 看板 |
| 24h 快讯 | 「AI 产业今天有什么消息」 | HTML 快讯看板 |
| 实时行情 | `/quote 600309` 或「万华股价」 | PE/PB/市值/换手 |
| 快速估值 | `/quick 宝丰能源` | PE+EPS+PEG+消化年数 |
| 财报查询 | 「宁德时代财报」 | 三表数据 |
| 研报搜索 | 「搜锂电研报」 | 东财 reportapi |
| 资金/北向/龙虎榜 | 「北向资金」/「龙虎榜」 | 信号/资金面数据 |
| 跟踪管理 | `/buddy add X` `/buddy info` | 赛道跟踪 |

---

## 数据能力

### 八层数据源

| 层 | 数据源 | 典型数据 |
|----|--------|---------|
| 行情 | mootdx TCP · 腾讯 HTTP · 百度 HTTP | K线(日/周/月/年) · PE/PB/市值 · K线带MA5/10/20 |
| 财报 | 新浪 HTTP · mootdx finance | 三表(利润/资产/现金) · 季报快照(37字段) |
| 研报 | 东财 reportapi · 同花顺 · iwencai | 研报列表+PDF下载 · 一致预期EPS · NL语义搜索 |
| 信号 | 同花顺热点 · 百度 · 东财 | 强势股+题材归因 · 北向资金 · 龙虎榜 · 解禁 |
| 资金 | 东财 datacenter · push2 | 融资融券 · 大宗交易 · 股东户数 · 资金流(120日) |
| 新闻 | 东财 · 财联社 | 个股新闻 · 全市场快讯 · 全球资讯7×24 |
| 基础 | mootdx F10 · 东财 push2 | 公司资料(9类) · 行业分类 · 概念板块 |
| 公告 | 巨潮 cninfo | 公告全文检索 |
| 技术 | stockstats | RSI · MACD · BOLL |

### 28 个 Action

`daily_kline` · `weekly_kline` · `monthly_kline` · `yearly_kline` · `realtime_quote` · `baidu_kline_ma` · `batch_daily_kline` · `batch_realtime` · `income_statement` · `balance_sheet` · `cash_flow` · `financial_snapshot` · `eps_forecast` · `reports_by_stock` · `reports_by_topic` · `download_report_pdf` · `iwencai_search` · `hot_stocks` · `northbound_flow` · `concept_blocks` · `dragon_tiger` · `daily_dragon_tiger` · `lockup_expiry` · `industry_ranking` · `fund_flow_minute` · `fund_flow_120d` · `margin_trading` · `block_trade` · `holder_change` · `dividend_history` · `stock_info` · `f10_info` · `stock_news` · `market_news` · `global_news` · `announcements` · `financial_indicators`

---

## 安装依赖

```bash
pip install mootdx requests pandas stockstats PyPDF2
```

| 依赖 | 版本 | 用途 |
|------|------|------|
| mootdx | >= 0.10 | TCP 行情+财务+F10 |
| requests | any | HTTP API 直连 |
| pandas | any | 数据处理 |
| stockstats | any | RSI/MACD/BOLL 技术指标 |
| PyPDF2 | any | PDF 页数验证（可选） |

> 全部数据源免费，无需 API Key。iwencai 语义搜索需 API Key（可选）。

---

## 维护指南

### 独立更新一个模块

```
改数据接口   → 编辑 references/data-implementations.md
改分析框架   → 编辑 references/company-analysis.md 或 company-*.md
改产业看板   → 编辑 references/industry-insight.md 或 industry-*.md
改路由规则   → 编辑 SKILL.md（注意：这会改变前缀，影响所有缓存）
改快捷命令   → 编辑 commands/*.md
改跟踪标的   → 编辑 references/watchlist.md
```

### 缓存安全规则

1. **SKILL.md 保持精炼**（当前 319 行）：所有细节放 references/
2. **批量更新**：改多个 references 文件时一次提交，减少前缀变化频率
3. **不重复内容**：新增内容前检查是否已在其他 reference 文件中存在
4. **Read() 而非 Skill()**：所有功能通过 Read 加载，不创建新 skill 调用

---

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| 3.0 | 2026-06-20 | 合并 company-analysis + stock-data-hub + industry-insight 为统一入口；新增 5 个快捷命令；用 Read() 替代 Skill() 彻底消除跨 skill 前缀切换 |
| 2.0 | 2026-06-18 | 标准化路由决策树 + 快速参考卡 |
| 1.0 | 2026-05-01 | 初始版本（简单 Skill() 路由） |

---

## 备份

原始三个 skill 完整备份于：
`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\skills\skill备份\`
