# stock-data-hub — A股数据中枢

> **Creator:** yongkang.dong
> **Version:** 1.1
> **Last Updated:** 2026-06-01

---

## 概述

`stock-data-hub` 是一个统一的 A 股数据获取中枢技能（skill），为其他 Claude Code skill（如 `company-analysis`、`daily_stock_analysis` 等）提供标准化的数据接口。

**核心定位：** 不做分析，只做数据获取。所有数据源直连 HTTP API，零第三方 Python 数据封装依赖（仅 mootdx 保留 TCP 协议），确保稳定性和可靠性。

---

## 设计原则

1. **直连优先** — 采用自主验证的直连 HTTP API 方案，不依赖 akshare/efinance/tushare 等中间封装库
2. **统一入口** — 所有数据通过 JSON `args` 参数统一调用，action 名即功能名
3. **自包含** — 所有 Python 代码内嵌在 SKILL.md 中，无需外部文件
4. **不封 IP** — 优先选择无需登录、不封 IP 的数据源

---

## 数据覆盖

| 数据域 | 说明 | 数据源 |
|--------|------|--------|
| **行情数据** | 日/周/月/年 K线、实时行情(PE/PB/市值/换手率) | mootdx + 腾讯财经 |
| **财报数据** | 利润表、资产负债表、现金流量表、季报快照、EPS一致预期 | 新浪财经 + mootdx + 同花顺 |
| **研报数据** | 按标的/按主题搜索研报、PDF下载(含反爬绕过) | 东财 reportapi |
| **信号数据** | 强势股、题材归因、北向资金、龙虎榜、解禁、行业排名 | 同花顺 + 东财 + 百度 |
| **资金面数据** | 资金流向(分钟级+120日)、融资融券、大宗交易、股东户数、分红 | 东财 push2 + datacenter |
| **基础信息** | 公司概况、概念板块、新闻、公告 | 东财 + 百度 + 财联社 + 巨潮 |

---

## 快速开始

### 安装依赖

```bash
pip install mootdx requests pandas
```

### 调用方式

其他 skill 通过 `Skill` tool 调用：

```
Skill("stock-data-hub", args='{"action": "<action名>", "<参数>": "<值>"}')
```

### 常用 action 示例

| 需求 | action | args 示例 |
|------|--------|----------|
| 获取日K线 | `daily_kline` | `{"code": "688017", "limit": 60}` |
| 获取周K线 | `weekly_kline` | `{"code": "688017", "limit": 20}` |
| 获取实时行情 | `realtime_quote` | `{"code": "688017"}` |
| 获取利润表 | `income_statement` | `{"code": "600519"}` |
| 获取资产负债表 | `balance_sheet` | `{"code": "600519"}` |
| 获取现金流量表 | `cash_flow` | `{"code": "600519"}` |
| 获取EPS一致预期 | `eps_forecast` | `{"code": "688017"}` |
| 搜研报(按标的) | `reports_by_stock` | `{"code": "688017", "begin": "2025-01-01"}` |
| 搜研报(按主题) | `reports_by_topic` | `{"keywords": ["人形机器人", "丝杠"]}` |
| 下载研报PDF | `download_report_pdf` | `{"info_code": "...", "date": "2026-05-01", "org": "中信证券", "title": "..."}` |
| 强势股+题材 | `hot_stocks` | `{}` |
| 北向资金 | `northbound_flow` | `{}` |
| 概念板块 | `concept_blocks` | `{"code": "688017"}` |
| 龙虎榜 | `dragon_tiger` | `{"code": "002475"}` |
| 解禁日历 | `lockup_expiry` | `{"code": "002475"}` |
| 行业排名 | `industry_ranking` | `{"top_n": 20}` |
| 资金流向(分钟) | `fund_flow_minute` | `{"code": "000858"}` |
| 资金流向(120日) | `fund_flow_120d` | `{"code": "600519"}` |
| 融资融券 | `margin_trading` | `{"code": "600519"}` |
| 大宗交易 | `block_trade` | `{"code": "600519"}` |
| 股东户数 | `holder_change` | `{"code": "600519"}` |
| 分红历史 | `dividend_history` | `{"code": "600519"}` |
| 个股基本信息 | `stock_info` | `{"code": "688017"}` |
| 个股新闻 | `stock_news` | `{"code": "688017"}` |
| 全市场快讯 | `market_news` | `{}` |
| 公告 | `announcements` | `{"code": "688017"}` |
| 批量实时行情 | `batch_realtime` | `{"codes": ["688017", "300476", "002463"]}` |
| 批量日K线 | `batch_daily_kline` | `{"codes": ["688017", "300476"]}` |

### 完整 action 清单

共 **30 个** action：

- **行情**: `daily_kline`, `weekly_kline`, `monthly_kline`, `yearly_kline`, `realtime_quote`, `batch_daily_kline`, `batch_realtime`
- **财报**: `income_statement`, `balance_sheet`, `cash_flow`, `financial_snapshot`, `eps_forecast`
- **研报**: `reports_by_stock`, `reports_by_topic`, `download_report_pdf`
- **信号**: `hot_stocks`, `northbound_flow`, `concept_blocks`, `dragon_tiger`, `lockup_expiry`, `industry_ranking`
- **资金面**: `fund_flow_minute`, `fund_flow_120d`, `margin_trading`, `block_trade`, `holder_change`, `dividend_history`
- **基础信息**: `stock_info`, `stock_news`, `market_news`, `announcements`

---

## 架构说明

```
stock-data-hub/
├── SKILL.md          # 技能主文件（含全部 Python 内嵌代码）
└── README.md         # 本文件
```

- **SKILL.md** 是核心文件，Claude Code 自动识别并加载
- 所有数据获取代码均内嵌在 SKILL.md 中，按 Layer 组织
- 不依赖外部 Python 文件或配置文件
- 通用 helper 函数（市场前缀、东财数据中心查询）提取为公共代码段

---

## 与其他 skill 的关系

```
                    ┌──────────────────────┐
                    │   stock-data-hub     │
                    │   （数据中枢层）        │
                    └──────┬───────────────┘
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
  ┌────────────────┐ ┌──────────┐ ┌────────────────┐
  │ company-analysis│ │ a-stock  │ │ daily_stock    │
  │ （公司深度分析） │ │ -data    │ │ _analysis      │
  └────────────────┘ └──────────┘ └────────────────┘
```

- **company-analysis** → 调用 stock-data-hub 获取行情、财报、研报等数据
- **industry-insight** → 调用 stock-data-hub 获取行情和估值数据
- **daily_stock_analysis** → 调用 stock-data-hub 获取实时行情和资金面数据

---

## 数据源说明

| 数据源 | 协议 | 是否需要 Key | 可靠性 |
|--------|------|-------------|--------|
| mootdx | TCP 7709 | 否 | 极高 |
| 腾讯财经 qt.gtimg.cn | HTTP | 否 | 高 |
| 东财 datacenter-web | HTTP | 否 | 高 |
| 东财 push2/push2his | HTTP | 否 | 高 |
| 东财 reportapi | HTTP | 否 | 高 |
| 同花顺 zx.10jqka.com.cn | HTTP | 否 | 高 |
| 同花顺 data.hexin.cn | HTTP | 否 | 高 |
| 同花顺 basic.10jqka.com.cn | HTTP | 否 | 中 |
| 百度股市通 finance.pae.baidu.com | HTTP | 否 | 高 |
| 新浪财经 quotes.sina.cn | HTTP | 否 | 高 |
| 巨潮 cninfo.com.cn | HTTP | 否 | 高 |
| 财联社 cls.cn | HTTP | 否 | 高 |

全部数据源**免费、无需 API Key**。

---

## 更新日志

### V1.1 (2026-06-01)
- **修复**：新浪财报 API 响应结构适配（`report_list` 是 dict 而非 list）
- **新增**：`_parse_sina_report()` 通用解析器，统一处理三表
- **改进**：三表返回标准化 `item_field` 键名 + 同比变化率 `_yoy` 字段
- **改进**：每行附带 `_field_names` 字段名映射，调用方无需记忆字段编码
- **验证**：603659 璞泰来利润表 20 期数据实测通过

### V1.0 (2026-06-01)
- 初始版本
- 整合 a-stock-data (V3.3) 的直连 HTTP API 方案和 daily_stock_analysis 的数据获取接口
- 六大数据域、30 个 action
- 支持日/周/月/年 K 线
- 支持财报三表（新浪）+ 季报快照（mootdx）
- 支持研报搜索（按标的/按主题）+ PDF 下载（含反爬绕过）
- 支持信号数据（强势股/北向/龙虎榜/解禁/行业排名）
- 支持资金面数据（资金流/融资融券/大宗/股东户数/分红）
- 支持基础信息（公司概况/概念板块/新闻/公告）

---

## 维护约定

1. **每次更新 SKILL.md 前，先备份当前版本**：`cp SKILL.md SKILL.md.bak`（只留一份，不冗余）
2. **每次更新 SKILL.md 时，必须同步更新本 README.md**
3. 更新内容包括：版本号、更新日期、action 增减、数据源变更、依赖变化
4. Creator 字段保持不变：**yongkang.dong**
5. 更新日志按时间倒序排列，最新版本在最前

### 文件结构
```
stock-data-hub/
├── SKILL.md          # 当前版本（V1.1）
├── SKILL.md.bak      # 上一版本备份（仅一份，不冗余）
└── README.md         # 本文件
```
