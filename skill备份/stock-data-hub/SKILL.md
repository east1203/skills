---
name: stock-data-hub
description: A股全栈数据中枢 — 覆盖行情(mootdx+腾讯+百度K线MA)、财报(新浪三表+同花顺EPS)、研报(东财+同花顺+iwencai)、信号(同花顺热点+北向+龙虎榜+解禁+行业)、资金面(融资融券+大宗交易+股东户数+分红+资金流)、新闻(东财+财联社全球)、基础数据(mootdx财务/F10+东财+新浪)、公告(巨潮)、技术指标(stockstats RSI/MACD/BOLL)八层数据源。供其他 skill 通过 Skill tool 调用，所有数据源直连 HTTP API，零 Python 第三方数据封装依赖（仅 mootdx 保留 TCP）。触发词：估值、一致预期、市盈率、PEG、市值、研报、K线、盘口、公告、新闻、强势股、题材、北向资金、龙虎榜、解禁、融资融券、大宗交易、股东户数、分红、指数、ETF
origin: custom
version: 2.0
---

# A股全栈数据中枢 V2.0

统一数据获取接口，供 `company-analysis`、`industry-insight`、`buddy_stock` 等 skill 调用。

**八大数据域：** 行情 / 财报 / 研报 / 信号 / 资金面 / 新闻 / 基础信息 / 公告

> **V2.0**: 合并 a-stock-data 全部能力，iwencai NL搜索 + 百度K线MA + 全球资讯 + F10 + 全市场龙虎榜 + stockstats技术指标

## Prerequisites

```bash
pip install mootdx requests pandas stockstats PyPDF2
```

| 依赖 | 用途 |
|------|------|
| mootdx >= 0.10 | TCP 行情+财务+F10（唯一非HTTP依赖） |
| requests | 所有 HTTP API 直连 |
| pandas | 数据处理 |
| stockstats | 技术指标（RSI/MACD/BOLL 等） |
| PyPDF2 | PDF 页数验证（可选） |

> **Windows 注意：** 如果 `python` 命令不可用，改用 `py` 启动器。
>
> 腾讯/东财/同花顺/百度/新浪/巨潮/财联社全部免费，无需 API Key。iwencai 语义搜索需 API Key（可选）。

## 统一入口：args JSON

```json
{
  "action": "<动作名>",
  "code": "688017",
  "...其他参数..."
}
```

## 动作清单

### 行情数据
| action | 说明 | 必需参数 |
|--------|------|---------|
| `daily_kline` | 日K线（mootdx） | code, [limit=30] |
| `weekly_kline` | 周K线（mootdx） | code, [limit=20] |
| `monthly_kline` | 月K线（mootdx） | code, [limit=12] |
| `yearly_kline` | 年K线（月线聚合） | code, [limit=5] |
| `realtime_quote` | 实时行情(PE/PB/市值/换手) | code |
| `baidu_kline_ma` | 百度K线带MA5/10/20 | code, [start_time] |
| `batch_daily_kline` | 批量日K线 | codes, [limit=30] |
| `batch_realtime` | 批量实时行情 | codes |
| `financial_indicators` | 技术指标(RSI/MACD/BOLL) | code |

### 财报数据
| action | 说明 | 必需参数 |
|--------|------|---------|
| `income_statement` | 利润表(近10期) | code |
| `balance_sheet` | 资产负债表(近10期) | code |
| `cash_flow` | 现金流量表(近10期) | code |
| `financial_snapshot` | 季报快照(37字段) | code |
| `eps_forecast` | 一致预期EPS | code |

### 研报数据
| action | 说明 | 必需参数 |
|--------|------|---------|
| `reports_by_stock` | 按标的搜研报 | code, [begin], [end] |
| `reports_by_topic` | 按主题搜研报 | keywords, [begin], [end] |
| `download_report_pdf` | 下载单篇研报PDF | info_code, date, org, title |
| `iwencai_search` | iwencai NL语义搜索研报 | query, [channel] |

### 信号数据
| action | 说明 | 必需参数 |
|--------|------|---------|
| `hot_stocks` | 强势股+题材归因 | [date] |
| `northbound_flow` | 北向资金分钟流向 | 无 |
| `concept_blocks` | 概念板块归属 | code |
| `dragon_tiger` | 个股龙虎榜 | code, [date] |
| `daily_dragon_tiger` | 全市场龙虎榜 | [date], [min_net_buy] |
| `lockup_expiry` | 解禁日历 | code, [date] |
| `industry_ranking` | 行业板块排名 | [top_n=20] |

### 资金面数据
| action | 说明 | 必需参数 |
|--------|------|---------|
| `fund_flow_minute` | 分钟级资金流向 | code |
| `fund_flow_120d` | 120日资金流向 | code |
| `margin_trading` | 融资融券 | code, [page_size=30] |
| `block_trade` | 大宗交易 | code |
| `holder_change` | 股东户数变化 | code |
| `dividend_history` | 分红送转历史 | code |

### 基础信息 / 新闻 / 公告
| action | 说明 | 必需参数 |
|--------|------|---------|
| `stock_info` | 个股基本信息 | code |
| `f10_info` | mootdx F10公司资料(9类) | code |
| `stock_news` | 个股新闻（东财） | code |
| `market_news` | 全市场快讯（财联社） | 无 |
| `global_news` | 东财全球资讯 7×24 | [page_size=50] |
| `announcements` | 巨潮公告 | code |

## Ticker 格式归一化

所有接口统一支持多种输入格式，内部归一化为纯 6 位数字：

| 输入 | 归一化结果 |
|------|-----------|
| `688017` | `688017` |
| `SH688017` / `sh688017` | `688017` |
| `688017.SH` / `688017.sh` | `688017` |
| `SZ000001` | `000001` |
| `BJ832000` | `832000` |

## 通用 Helper

```python
import requests, urllib.request, re, json, time, math
from datetime import datetime, timedelta, date as date_type
from pathlib import Path
import pandas as pd

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

# 市场前缀
def get_prefix(code: str) -> str:
    if code.startswith(("6", "9")): return "sh"
    elif code.startswith("8"): return "bj"
    else: return "sz"

# 东财数据中心统一查询
DATACENTER_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

def eastmoney_datacenter(report_name: str, columns: str = "ALL",
                          filter_str: str = "", page_size: int = 50,
                          sort_columns: str = "", sort_types: str = "-1") -> list:
    params = {
        "reportName": report_name, "columns": columns,
        "filter": filter_str, "pageNumber": "1", "pageSize": str(page_size),
        "sortColumns": sort_columns, "sortTypes": sort_types,
        "source": "WEB", "client": "WEB",
    }
    r = requests.get(DATACENTER_URL, params=params, headers={"User-Agent": UA}, timeout=15)
    d = r.json()
    return d["result"]["data"] if d.get("result") and d["result"].get("data") else []
```

## 关键数据源速查

| 数据 | 来源 | 格式 |
|------|------|------|
| 日/周/月K线 | mootdx TCP (端口 7709) | category: 4=日,5=周,6=月 |
| K线带MA5/10/20 | 百度 `finance.pae.baidu.com` | JSON, keys 含 ma5avgprice |
| 实时行情(PE/PB/市值) | 腾讯 `qt.gtimg.cn` | GBK, `~` 分隔, 53+ 字段 |
| 三表(利润/资产/现金) | 新浪 `quotes.sina.cn` | JSON, report_list 为 dict |
| 一致预期 EPS | 同花顺 `basic.10jqka.com.cn` | JSON |
| 研报列表 | 东财 `reportapi.eastmoney.com` | JSON, TotalPage 不可靠 |
| 研报 PDF | 东财 `pdf.dfcfw.com` | 需反爬 Cookie |
| NL语义搜索研报 | iwencai `openapi.iwencai.com` | 需 API Key（可选） |
| 强势股+题材 | 同花顺热点 API | JSON, 零鉴权 |
| 北向资金 | 同花顺 hsgtApi | JSON |
| 全市场龙虎榜 | 东财 datacenter | RPT_DAILYBILLBOARD_DETAILSNEW |
| 财联社快讯 | `cls.cn` | JSON |
| 全球资讯 7×24 | 东财 `np-weblist` | JSON |
| 技术指标 | stockstats | RSI/MACD/BOLL |
| F10公司资料 | mootdx F10 | 9大类文本 |

### 腾讯财经字段索引速查

| 索引 | 含义 | 说明 |
|------|------|------|
| 1 | 名称 | 股票简称 |
| 3 | 当前价 | 实时价格 |
| 4 | 昨收 | 前收盘价 |
| 31 | 涨跌额 | 较昨收变动 |
| 32 | 涨跌幅% | 涨跌百分比 |
| **38** | **换手率%** | 当日换手 |
| **39** | **PE(TTM)** | 滚动市盈率 |
| **43** | **振幅%（不是PB!）** | ⚠️ 网上教程常误标为PB |
| **44** | **流通市值(亿)** | A股流通市值 |
| **45** | **总市值(亿)** | ⚠️ A+H公司必须用此字段获取含H股总市值 |
| **46** | **PB(市净率)** | 市净率 |
| **47** | **涨停价** | 当日涨停价 |
| **48** | **跌停价** | 当日跌停价 |
| **52** | **PE(静)** | 静态市盈率 |

## 详细实现

所有 action 的完整 Python 代码（含 mootdx K线/百度K线MA/腾讯行情/新浪三表解析器/东财反爬/同花顺 EPS/iwencai NL搜索/全市场龙虎榜/全球资讯/F10/stockstats技术指标等）见：
→ **`references/implementations.md`**

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| 2.0 | 2026-06-20 | 合并 a-stock-data 全部能力：+iwencai NL搜索 +百度K线MA +全球资讯 +F10 +全市场龙虎榜 +stockstats技术指标 +腾讯字段索引；a-stock-data skill 已删除，统一使用 stock-data-hub |
| 1.2 | 2026-06-20 | 精简 SKILL.md，详细代码移至 references/implementations.md |
| 1.1 | 2026-06-01 | 新浪财报 API 解析器修复（适配实际响应结构） |
| 1.0 | 2026-05-01 | 初始版本 |
