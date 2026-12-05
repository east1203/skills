---
name: stock-data-hub
description: A股数据中枢 — 统一获取每日/每周/每月/每年交易行情、财报三表、研报搜索下载。供其他 skill 通过 Skill tool 调用，所有数据源直连 HTTP API，零 Python 第三方数据封装依赖（仅 mootdx 保留 TCP）。
origin: custom
version: 1.1
---

# A股数据中枢 V1.1

统一数据获取接口，供 `company-analysis`、`industry-insight`、`buddy_stock` 等 skill 调用。

**六大数据域：**
1. **行情数据** — 日/周/月/年 K线 + 实时行情（mootdx + 腾讯 + 百度）
2. **财报数据** — 三表（利润表/资产负债表/现金流量表）+ 季报快照 + EPS一致预期
3. **研报数据** — 按标的/按主题检索 + PDF下载 + 评级 + EPS预测
4. **信号数据** — 强势股/题材归因/北向资金/龙虎榜/解禁/行业排名
5. **资金面数据** — 资金流向/融资融券/大宗交易/股东户数/分红
6. **基础信息** — 公司概况/行业分类/概念板块/公告/新闻

**使用方式：** 其他 skill 通过 `Skill` tool 调用 `stock-data-hub`，args 传 JSON 指定 action 和参数。

---

## Prerequisites

```bash
pip install mootdx requests pandas
```

| 依赖 | 用途 |
|------|------|
| mootdx >= 0.10 | TCP行情+财务+F10（唯一非HTTP依赖） |
| requests | 所有HTTP API直连 |
| pandas | 数据处理 |

> 腾讯/东财/同花顺/百度/新浪/巨潮/财联社全部免费，无需 API Key。

---

## 统一入口：args JSON 格式

调用方通过 `Skill` tool 传入 `args`：

```json
{
  "action": "<动作名>",
  "code": "688017",
  "...其他参数..."
}
```

## 动作清单

| action | 说明 | 必需参数 |
|--------|------|---------|
| `daily_kline` | 日K线 | code, [limit=30] |
| `weekly_kline` | 周K线 | code, [limit=20] |
| `monthly_kline` | 月K线 | code, [limit=12] |
| `yearly_kline` | 年K线 | code, [limit=5] |
| `realtime_quote` | 实时行情(PE/PB/市值) | code |
| `income_statement` | 利润表(近10期) | code |
| `balance_sheet` | 资产负债表(近10期) | code |
| `cash_flow` | 现金流量表(近10期) | code |
| `financial_snapshot` | 季报快照(37字段) | code |
| `eps_forecast` | 一致预期EPS | code |
| `reports_by_stock` | 按标的搜研报 | code, [begin], [end] |
| `reports_by_topic` | 按主题搜研报 | keywords, [begin], [end] |
| `download_report_pdf` | 下载单篇研报PDF | info_code, date, org, title |
| `hot_stocks` | 当日强势股+题材归因 | [date] |
| `northbound_flow` | 北向资金分钟流向 | 无 |
| `concept_blocks` | 概念板块归属 | code |
| `dragon_tiger` | 龙虎榜 | code, [date] |
| `lockup_expiry` | 解禁日历 | code, [date] |
| `industry_ranking` | 行业板块排名 | [top_n=20] |
| `fund_flow_minute` | 分钟级资金流向 | code |
| `fund_flow_120d` | 120日资金流向 | code |
| `margin_trading` | 融资融券 | code, [page_size=30] |
| `block_trade` | 大宗交易 | code |
| `holder_change` | 股东户数变化 | code |
| `dividend_history` | 分红送转历史 | code |
| `stock_info` | 个股基本信息 | code |
| `stock_news` | 个股新闻 | code |
| `market_news` | 全市场快讯(财联社) | 无 |
| `announcements` | 巨潮公告 | code |
| `batch_daily_kline` | 批量日K线 | codes, [limit=30] |
| `batch_realtime` | 批量实时行情 | codes |

---

## 通用 Helper 代码

以下 helper 函数被所有 action 共用，执行时先运行此段：

```python
import requests
import urllib.request
import re
import json
import time
import math
from datetime import datetime, timedelta, date as date_type
from pathlib import Path
import pandas as pd

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

# === 市场前缀 ===
def get_prefix(code: str) -> str:
    if code.startswith(("6", "9")):
        return "sh"
    elif code.startswith("8"):
        return "bj"
    else:
        return "sz"

# === 东财数据中心统一查询 ===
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
    if d.get("result") and d["result"].get("data"):
        return d["result"]["data"]
    return []
```

---

### 新浪财报 API 通用解析器（V1.1 修复）

新浪 `getFinanceReport2022` 实际响应结构（2026-06-01 实测）：

```python
# 实际响应结构:
# result.data = {
#   "report_count": 42,
#   "report_date": [{date_value, date_description, date_type}, ...],
#   "report_list": {
#       "20251231": {                     # 日期为 key 的 dict（非 list!）
#           "rType": "合并期末",
#           "rCurrency": "CNY",
#           "data_source": "定期报告",
#           "is_audit": "已审计",
#           "publish_date": "20260423",
#           "data": [                     # 字段列表
#               {"item_field": "BIZTOTINCO", "item_title": "营业总收入",
#                "item_value": "4350809049.14", "item_tongbi": 0.35325, ...},
#               ...
#           ]
#       },
#       ...
#   }
# }
```

```python
def _parse_sina_report(code: str, source: str) -> list:
    """
    新浪财报通用解析器（V1.1 修复：适配实际 API 响应结构）。

    code: 6位股票代码
    source: "lrb"(利润表) / "fzb"(资产负债表) / "llb"(现金流量表)
    返回: [{report_date, field1: value1, field2: value2, ...}, ...]

    实测发现 report_list 是 dict（key=报告期日期），不是 list。
    每个报告期数据嵌套在 data 数组中，需按 item_field 提取。
    """
    prefix = "sh" if code.startswith("6") else "sz"
    paper_code = f"{prefix}{code}"
    url = "https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    params = {
        "paperCode": paper_code,
        "source": source,
        "type": "0",
        "page": "1",
        "num": "20",
    }
    headers = {"User-Agent": UA}
    r = requests.get(url, params=params, headers=headers, timeout=15)
    d = r.json()

    data_block = d.get("result", {}).get("data", {})
    report_list = data_block.get("report_list", {})

    # report_list 是 dict，key 为报告期日期（如 "20251231"）
    if not isinstance(report_list, dict) or len(report_list) == 0:
        # fallback: 尝试旧版 list 格式
        items = data_block.get(source, [])
        if isinstance(items, list) and len(items) > 0:
            return items
        return []

    # 获取报告期描述（年报/中报/季报）
    report_dates = data_block.get("report_date", [])
    date_desc_map = {}
    for rd in report_dates:
        date_desc_map[rd.get("date_value", "")] = rd.get("date_description", "")

    rows = []
    for date_key in sorted(report_list.keys(), reverse=True):
        report = report_list[date_key]
        if not isinstance(report, dict):
            continue
        data_items = report.get("data", [])
        if not isinstance(data_items, list):
            continue

        row = {
            "report_date": date_key,
            "report_desc": date_desc_map.get(date_key, ""),
            "rType": report.get("rType", ""),
            "is_audit": report.get("is_audit", ""),
            "publish_date": report.get("publish_date", ""),
        }

        # 按 item_field 提取值和同比变化率
        for item in data_items:
            field = item.get("item_field", "")
            title = item.get("item_title", "")
            value = item.get("item_value")
            yoy = item.get("item_tongbi", "")

            # 存储原始值（字符串）
            row[field] = value
            # 存储同比变化率
            if yoy != "" and yoy is not None:
                row[f"{field}_yoy"] = yoy
            # 存储字段名映射
            if field and title:
                row.setdefault("_field_names", {})[field] = title

        rows.append(row)

    return rows
```

---

## Layer 1: 行情数据（日/周/月/年 K线 + 实时行情）

### 1.1 日K线 — mootdx TCP

```python
from mootdx.quotes import Quotes

def fetch_daily_kline(code: str, limit: int = 30) -> list:
    """
    获取日K线数据。
    code: 6位股票代码
    limit: 返回最近多少根K线
    返回: [{date, open, close, high, low, vol, amount}]
    """
    client = Quotes.factory(market='std')
    # category: 4=日线
    market = 1 if code.startswith("6") else 0
    klines = client.bars(symbol=code, category=4, offset=limit)
    if klines is None or len(klines) == 0:
        return []
    rows = []
    for _, row in klines.iterrows():
        rows.append({
            "date": str(row.get("datetime", ""))[:10],
            "open": float(row.get("open", 0)),
            "close": float(row.get("close", 0)),
            "high": float(row.get("high", 0)),
            "low": float(row.get("low", 0)),
            "vol": float(row.get("vol", 0)),
            "amount": float(row.get("amount", 0)),
        })
    return rows
```

### 1.2 周K线 — mootdx TCP

```python
def fetch_weekly_kline(code: str, limit: int = 20) -> list:
    """
    获取周K线数据。
    返回: [{date, open, close, high, low, vol, amount}]
    """
    client = Quotes.factory(market='std')
    # category: 5=周线
    klines = client.bars(symbol=code, category=5, offset=limit)
    if klines is None or len(klines) == 0:
        return []
    rows = []
    for _, row in klines.iterrows():
        rows.append({
            "date": str(row.get("datetime", ""))[:10],
            "open": float(row.get("open", 0)),
            "close": float(row.get("close", 0)),
            "high": float(row.get("high", 0)),
            "low": float(row.get("low", 0)),
            "vol": float(row.get("vol", 0)),
            "amount": float(row.get("amount", 0)),
        })
    return rows
```

### 1.3 月K线 — mootdx TCP

```python
def fetch_monthly_kline(code: str, limit: int = 12) -> list:
    """
    获取月K线数据。
    返回: [{date, open, close, high, low, vol, amount}]
    """
    client = Quotes.factory(market='std')
    # category: 6=月线
    klines = client.bars(symbol=code, category=6, offset=limit)
    if klines is None or len(klines) == 0:
        return []
    rows = []
    for _, row in klines.iterrows():
        rows.append({
            "date": str(row.get("datetime", ""))[:10],
            "open": float(row.get("open", 0)),
            "close": float(row.get("close", 0)),
            "high": float(row.get("high", 0)),
            "low": float(row.get("low", 0)),
            "vol": float(row.get("vol", 0)),
            "amount": float(row.get("amount", 0)),
        })
    return rows
```

### 1.4 年K线 — mootdx TCP（从月线聚合）

```python
def fetch_yearly_kline(code: str, limit: int = 5) -> list:
    """
    获取年K线数据（从月线聚合）。
    返回: [{year, open, close, high, low, vol, amount, change_pct}]
    """
    monthly = fetch_monthly_kline(code, limit=limit * 12 + 6)
    if not monthly:
        return []
    # 按年聚合
    yearly = {}
    for row in monthly:
        year = row["date"][:4]
        if year not in yearly:
            yearly[year] = {
                "year": year,
                "open": row["open"],
                "close": row["close"],
                "high": row["high"],
                "low": row["low"],
                "vol": row["vol"],
                "amount": row["amount"],
            }
        else:
            y = yearly[year]
            y["close"] = row["close"]
            y["high"] = max(y["high"], row["high"])
            y["low"] = min(y["low"], row["low"])
            y["vol"] += row["vol"]
            y["amount"] += row["amount"]
    
    result = sorted(yearly.values(), key=lambda x: x["year"])
    # 计算涨跌幅
    for i, r in enumerate(result):
        if i > 0:
            prev_close = result[i-1]["close"]
            if prev_close > 0:
                r["change_pct"] = round((r["close"] / prev_close - 1) * 100, 2)
            else:
                r["change_pct"] = None
        else:
            r["change_pct"] = None
    return result[-limit:]
```

### 1.5 实时行情 — 腾讯财经 API（PE/PB/市值/换手率）

```python
def fetch_realtime_quote(code: str) -> dict:
    """
    获取实时行情，含 PE(TTM)、PB、总市值、流通市值、换手率、涨跌停价。
    """
    prefix = "sh" if code.startswith(("6","9")) else ("bj" if code.startswith("8") else "sz")
    url = f"https://qt.gtimg.cn/q={prefix}{code}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    resp = urllib.request.urlopen(req, timeout=10)
    data = resp.read().decode("gbk")
    
    for line in data.strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line:
            continue
        vals = line.split('"')[1].split("~")
        if len(vals) < 53:
            continue
        return {
            "code": code,
            "name": vals[1],
            "price": float(vals[3]) if vals[3] else 0,
            "last_close": float(vals[4]) if vals[4] else 0,
            "open": float(vals[5]) if vals[5] else 0,
            "change_amt": float(vals[31]) if vals[31] else 0,
            "change_pct": float(vals[32]) if vals[32] else 0,
            "high": float(vals[33]) if vals[33] else 0,
            "low": float(vals[34]) if vals[34] else 0,
            "amount_wan": float(vals[37]) if vals[37] else 0,
            "turnover_pct": float(vals[38]) if vals[38] else 0,
            "pe_ttm": float(vals[39]) if vals[39] else None,
            "amplitude_pct": float(vals[43]) if vals[43] else 0,
            "mcap_yi": float(vals[45]) if vals[45] else 0,       # ⚠️ 总市值=Field[45]
            "float_mcap_yi": float(vals[44]) if vals[44] else 0,   # 流通市值=Field[44]
            "pb": float(vals[46]) if vals[46] else None,
            "limit_up": float(vals[47]) if vals[47] else 0,
            "limit_down": float(vals[48]) if vals[48] else 0,
            "vol_ratio": float(vals[49]) if vals[49] else 0,
            "pe_static": float(vals[52]) if vals[52] else None,
        }
    return {"error": f"Failed to parse quote for {code}"}
```

### 1.6 批量日K线 — 多只股票

```python
def fetch_batch_daily_kline(codes: list, limit: int = 30) -> dict:
    """
    批量获取多只股票的日K线。
    返回: {code: [kline_rows], ...}
    """
    result = {}
    for code in codes:
        try:
            result[code] = fetch_daily_kline(code, limit)
        except Exception as e:
            result[code] = {"error": str(e)}
    return result
```

### 1.7 批量实时行情 — 腾讯财经 API

```python
def fetch_batch_realtime(codes: list) -> dict:
    """
    批量获取多只股票的实时行情。
    返回: {code: {name, price, pe_ttm, pb, mcap_yi, ...}}
    """
    prefixed = []
    for c in codes:
        if c.startswith(("6", "9")):
            prefixed.append(f"sh{c}")
        elif c.startswith("8"):
            prefixed.append(f"bj{c}")
        else:
            prefixed.append(f"sz{c}")
    
    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    resp = urllib.request.urlopen(req, timeout=10)
    data = resp.read().decode("gbk")
    
    result = {}
    for line in data.strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line:
            continue
        key = line.split("=")[0].split("_")[-1]
        vals = line.split('"')[1].split("~")
        if len(vals) < 53:
            continue
        code = key[2:]
        result[code] = {
            "name": vals[1],
            "price": float(vals[3]) if vals[3] else 0,
            "last_close": float(vals[4]) if vals[4] else 0,
            "open": float(vals[5]) if vals[5] else 0,
            "change_pct": float(vals[32]) if vals[32] else 0,
            "high": float(vals[33]) if vals[33] else 0,
            "low": float(vals[34]) if vals[34] else 0,
            "amount_wan": float(vals[37]) if vals[37] else 0,
            "turnover_pct": float(vals[38]) if vals[38] else 0,
            "pe_ttm": float(vals[39]) if vals[39] else None,
            "mcap_yi": float(vals[45]) if vals[45] else 0,       # ⚠️ 总市值=Field[45]
            "float_mcap_yi": float(vals[44]) if vals[44] else 0,   # 流通市值=Field[44]
            "pb": float(vals[46]) if vals[46] else None,
            "limit_up": float(vals[47]) if vals[47] else 0,
            "limit_down": float(vals[48]) if vals[48] else 0,
        }
    return result
```

---

## Layer 2: 财报数据

### 2.1 利润表 — 新浪财经（V1.1 修复）

```python
# 利润表关键字段映射（item_field → 中文名）
LRB_KEY_FIELDS = {
    "BIZTOTINCO": "营业总收入",
    "BIZINCO": "营业收入",
    "BIZTOTCOST": "营业总成本",
    "BIZCOST": "营业成本",
    "DEVEEXPE": "研发费用",
    "SALESEXPE": "销售费用",
    "MANAEXPE": "管理费用",
    "FINEXPE": "财务费用",
    "INVEINCO": "投资收益",
    "PERPROFIT": "营业利润",
    "TOTPROFIT": "利润总额",
    "INCOTAXEXPE": "所得税费用",
    "NETPROFIT": "净利润",
    "PARENETP": "归母净利润",
    "MINYSHARRIGH": "少数股东损益",
    "BASICEPS": "基本每股收益",
    "DILUTEDEPS": "稀释每股收益",
}

def fetch_income_statement(code: str) -> list:
    """
    获取利润表（近20期，含同比变化率）。

    V1.1 修复：适配新浪 API 实际响应结构（report_list 是 dict，
    data 数组嵌套在每期中）。返回稳定的 item_field 键名，
    同时提供 _field_names 映射和 _yoy 同比字段。

    返回: [{report_date, report_desc, BIZINCO, BIZINCO_yoy, PERPROFIT, ...}, ...]
    """
    raw = _parse_sina_report(code, "lrb")
    rows = []
    for r in raw:
        row = {
            "report_date": r.get("report_date", ""),
            "report_desc": r.get("report_desc", ""),
            "rType": r.get("rType", ""),
            "is_audit": r.get("is_audit", ""),
            "publish_date": r.get("publish_date", ""),
        }
        for field, name in LRB_KEY_FIELDS.items():
            val = r.get(field)
            row[field] = float(val) if val and val != "None" else None
            yoy_key = f"{field}_yoy"
            yoy_val = r.get(yoy_key)
            if yoy_val is not None and yoy_val != "" and yoy_val != "None":
                try:
                    row[yoy_key] = float(yoy_val) * 100
                except (ValueError, TypeError):
                    row[yoy_key] = None
        row["_field_names"] = LRB_KEY_FIELDS
        rows.append(row)
    return rows
```

### 2.2 资产负债表 — 新浪财经（V1.1 修复）

```python
# 资产负债表关键字段映射
FZB_KEY_FIELDS = {
    "MONEFUND": "货币资金",
    "TRADFINASSET": "交易性金融资产",
    "ACCOUNTRECE": "应收账款",
    "INVENTORIES": "存货",
    "TOTALCURLIASSETS": "流动资产合计",
    "FIXEDASSET": "固定资产",
    "CONSINPROG": "在建工程",
    "INTANASSET": "无形资产",
    "GOODWILL": "商誉",
    "TOTALNONCURLIASSET": "非流动资产合计",
    "TOTALASSET": "资产总计",
    "SHORTTERMBORR": "短期借款",
    "ACCOUNTPAYABLE": "应付账款",
    "TOTALCURLIAB": "流动负债合计",
    "LONGTERMBORR": "长期借款",
    "TOTALNONCURLIAB": "非流动负债合计",
    "TOTALLIAB": "负债合计",
    "PARESHARRIGH": "归母股东权益",
    "MINORITYINT": "少数股东权益",
    "TOTALSHARRIGH": "股东权益合计",
    "TOTALLIABSHARRIGH": "负债和股东权益总计",
}

def fetch_balance_sheet(code: str) -> list:
    """
    获取资产负债表（近20期，含同比变化率）。

    V1.1 修复：适配新浪 API 实际响应结构。
    返回: [{report_date, report_desc, MONEFUND, ACCOUNTRECE, TOTALASSET, ...}, ...]
    """
    raw = _parse_sina_report(code, "fzb")
    rows = []
    for r in raw:
        row = {
            "report_date": r.get("report_date", ""),
            "report_desc": r.get("report_desc", ""),
            "rType": r.get("rType", ""),
            "is_audit": r.get("is_audit", ""),
            "publish_date": r.get("publish_date", ""),
        }
        for field, name in FZB_KEY_FIELDS.items():
            val = r.get(field)
            row[field] = float(val) if val and val != "None" else None
            yoy_key = f"{field}_yoy"
            yoy_val = r.get(yoy_key)
            if yoy_val is not None and yoy_val != "" and yoy_val != "None":
                try:
                    row[yoy_key] = float(yoy_val) * 100
                except (ValueError, TypeError):
                    row[yoy_key] = None
        row["_field_names"] = FZB_KEY_FIELDS
        rows.append(row)
    return rows
```

### 2.3 现金流量表 — 新浪财经（V1.1 修复）

```python
# 现金流量表关键字段映射
LLB_KEY_FIELDS = {
    "SALEGOODSSERVICERECECASH": "销售商品提供劳务收到的现金",
    "MANAOPCASHINFL": "经营活动现金流入小计",
    "MANAOPCASHOUTFL": "经营活动现金流出小计",
    "NETCASHFLOWOP": "经营活动现金流量净额",
    "INVCASHINFL": "投资活动现金流入小计",
    "INVCASHOUTFL": "投资活动现金流出小计",
    "NETCASHFLOWINV": "投资活动现金流量净额",
    "FINACASHINFL": "筹资活动现金流入小计",
    "FINACASHOUTFL": "筹资活动现金流出小计",
    "NETCASHFLOWFINA": "筹资活动现金流量净额",
    "CASHEQUINCNET": "现金及现金等价物净增加额",
    "CASHEQUBEGBAL": "期初现金及现金等价物余额",
    "CASHEQUENDBAL": "期末现金及现金等价物余额",
}

def fetch_cash_flow(code: str) -> list:
    """
    获取现金流量表（近20期，含同比变化率）。

    V1.1 修复：适配新浪 API 实际响应结构。
    返回: [{report_date, report_desc, NETCASHFLOWOP, NETCASHFLOWINV, ...}, ...]
    """
    raw = _parse_sina_report(code, "llb")
    rows = []
    for r in raw:
        row = {
            "report_date": r.get("report_date", ""),
            "report_desc": r.get("report_desc", ""),
            "rType": r.get("rType", ""),
            "is_audit": r.get("is_audit", ""),
            "publish_date": r.get("publish_date", ""),
        }
        for field, name in LLB_KEY_FIELDS.items():
            val = r.get(field)
            row[field] = float(val) if val and val != "None" else None
            yoy_key = f"{field}_yoy"
            yoy_val = r.get(yoy_key)
            if yoy_val is not None and yoy_val != "" and yoy_val != "None":
                try:
                    row[yoy_key] = float(yoy_val) * 100
                except (ValueError, TypeError):
                    row[yoy_key] = None
        row["_field_names"] = LLB_KEY_FIELDS
        rows.append(row)
    return rows
```

### 2.4 季报财务快照 — mootdx finance（37字段）

```python
def fetch_financial_snapshot(code: str) -> dict:
    """
    获取季报财务快照，含 EPS/ROE/净利/营收 等37个字段。
    """
    from mootdx.quotes import Quotes
    client = Quotes.factory(market='std')
    fin = client.finance(symbol=code)
    if fin is None or len(fin) == 0:
        return {"error": f"No financial data for {code}"}
    # 返回最新一期
    row = fin.iloc[0] if hasattr(fin, 'iloc') else fin
    return {
        "code": code,
        "liutongguben": float(row.get("liutongguben", 0)),
        "zongguben": float(row.get("zongguben", 0)),
        "eps": float(row.get("eps", 0)),
        "bvps": float(row.get("bvps", 0)),
        "roe": float(row.get("roe", 0)),
        "profit": float(row.get("profit", 0)),
        "income": float(row.get("income", 0)),
        "meigujingzichan": float(row.get("meigujingzichan", 0)),
        "meigugongjijin": float(row.get("meigugongjijin", 0)),
        "meiguweifeipeili": float(row.get("meiguweifeipeili", 0)),
        "report_date": str(row.get("report_date", "")),
    }
```

### 2.5 一致预期EPS — 同花顺

```python
def fetch_eps_forecast(code: str) -> dict:
    """
    获取机构一致预期EPS（同花顺直连）。
    返回: {current_year_eps, next_year_eps, analyst_count, cagr_pct}
    """
    url = f"https://basic.10jqka.com.cn/new/{code}/worth.html"
    headers = {
        "User-Agent": UA,
        "Referer": "https://basic.10jqka.com.cn/",
    }
    r = requests.get(url, headers=headers, timeout=15)
    r.encoding = "gbk"
    
    dfs = pd.read_html(r.text)
    result = {"code": code, "current_year_eps": None, "next_year_eps": None, "analyst_count": 0}
    
    # 找含"每股收益"的表格
    target_df = None
    for df in dfs:
        cols = [str(c) for c in df.columns]
        if any("每股收益" in c or "均值" in c for c in cols):
            target_df = df
            break
    if target_df is None and dfs:
        target_df = dfs[0]
    if target_df is None:
        return result
    
    try:
        for i, row in target_df.iterrows():
            if i == 0:
                result["current_year_eps"] = float(row.iloc[2]) if pd.notna(row.iloc[2]) else None
                result["analyst_count"] = int(row.iloc[1]) if pd.notna(row.iloc[1]) else 0
            elif i == 1:
                result["next_year_eps"] = float(row.iloc[2]) if pd.notna(row.iloc[2]) else None
    except (ValueError, IndexError):
        pass
    
    # 计算 CAGR
    cur = result["current_year_eps"]
    nxt = result["next_year_eps"]
    if cur and nxt and cur > 0:
        result["cagr_pct"] = round((nxt / cur - 1) * 100, 1)
    else:
        result["cagr_pct"] = None
    
    return result
```

---

## Layer 3: 研报数据

### 3.1 按标的搜索研报 — 东财 reportapi

```python
REPORT_API = "https://reportapi.eastmoney.com/report/list"

def fetch_reports_by_stock(code: str, begin: str = "2020-01-01", end: str = "2030-01-01", max_pages: int = 5) -> list:
    """
    拉取指定股票的研报列表。
    返回: [{title, publishDate, orgSName, infoCode, predictThisYearEps, predictNextYearEps, emRatingName, attachPages}]
    """
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
    all_records = []
    for page in range(1, max_pages + 1):
        params = {
            "industryCode": "*", "pageSize": "100", "industry": "*",
            "rating": "*", "ratingChange": "*",
            "beginTime": begin, "endTime": end,
            "pageNo": str(page), "fields": "", "qType": "0",
            "orgCode": "", "code": code, "rcode": "",
            "p": str(page), "pageNum": str(page), "pageNumber": str(page),
        }
        r = session.get(REPORT_API, params=params, timeout=30)
        d = r.json()
        rows = d.get("data") or []
        if not rows:
            break
        for rec in rows:
            all_records.append({
                "title": rec.get("title", ""),
                "publishDate": (rec.get("publishDate") or "")[:10],
                "orgSName": rec.get("orgSName", ""),
                "infoCode": rec.get("infoCode", ""),
                "predictThisYearEps": rec.get("predictThisYearEps"),
                "predictNextYearEps": rec.get("predictNextYearEps"),
                "predictNextTwoYearEps": rec.get("predictNextTwoYearEps"),
                "emRatingName": rec.get("emRatingName", ""),
                "attachPages": rec.get("attachPages", 0),
                "indvInduName": rec.get("indvInduName", ""),
                "stockCode": rec.get("stockCode", ""),
                "stockName": rec.get("stockName", ""),
            })
        time.sleep(0.3)
    return all_records
```

### 3.2 按主题搜索研报 — 全量拉取 + 本地关键词过滤

```python
def fetch_reports_by_topic(keywords: list, begin: str = "2025-11-30", end: str = "2026-05-30",
                            min_pages: int = 0, qtypes: list = None) -> list:
    """
    主题研报搜索 — 东财 reportapi 全量拉取 + 本地关键词过滤。
    
    keywords: 关键词列表，匹配任意一个即命中（title 大小写不敏感）
    begin/end: 时间范围 YYYY-MM-DD
    min_pages: 最小页数过滤
    qtypes: 研报类型 ["0"=个股, "1"=行业, "2"=策略]，默认全部
    """
    if qtypes is None:
        qtypes = ["0", "1", "2"]
    
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
    
    all_records = []
    for qt in qtypes:
        for page in range(1, 200):
            params = {
                "industryCode": "*", "pageSize": "100", "industry": "*",
                "rating": "*", "ratingChange": "*",
                "beginTime": begin, "endTime": end,
                "pageNo": str(page), "fields": "", "qType": qt,
                "orgCode": "", "code": "", "rcode": "",
                "p": str(page), "pageNum": str(page), "pageNumber": str(page),
            }
            r = session.get(REPORT_API, params=params, timeout=30)
            try:
                d = r.json()
            except Exception:
                continue
            data = d.get("data") or []
            if not data:
                break
            
            for rec in data:
                title = rec.get("title", "")
                if any(kw.lower() in title.lower() for kw in keywords):
                    pg = int(rec.get("attachPages", 0))
                    if pg >= min_pages:
                        all_records.append({
                            "title": title,
                            "publishDate": (rec.get("publishDate") or "")[:10],
                            "orgSName": rec.get("orgSName", ""),
                            "infoCode": rec.get("infoCode", ""),
                            "attachPages": pg,
                            "qType": qt,
                        })
            
            time.sleep(0.15)
            if len(data) < 100:
                break
    
    # 按 infoCode 去重
    seen = set()
    unique = []
    for r in all_records:
        ic = r.get("infoCode", "")
        if ic and ic not in seen:
            seen.add(ic)
            unique.append(r)
    return unique
```

### 3.3 下载研报 PDF

```python
PDF_TPL = "https://pdf.dfcfw.com/pdf/H3_{info_code}_1.pdf"

def fetch_download_report_pdf(info_code: str, date: str, org: str, title: str, 
                               target_dir: str = "./reports") -> str:
    """
    下载单份研报PDF，返回保存路径或错误信息。
    
    命名规则: {日期}_{机构}_{标题}.pdf（不加序号前缀，方便按日期排序浏览）
    自动绕东财 TencentEdgeOne JS 反爬（__tst_status + EO_Bot_Ssid Cookie）
    """
    fname = f"{date}_{org}_{title}.pdf"
    fname = re.sub(r'[\\/:*?"<>|]', "_", fname)[:200]
    target = Path(target_dir) / fname
    if target.exists():
        return str(target)
    
    url = PDF_TPL.format(info_code=info_code)
    session = requests.Session()
    # 绕过 TencentEdgeOne JS 反爬
    session.cookies.set("__tst_status", "3600805288#;")
    session.cookies.set("EO_Bot_Ssid", "2545221632;")
    r = session.get(
        url,
        headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"},
        timeout=60,
    )
    if (r.status_code == 200
            and len(r.content) >= 2048
            and r.content[:4] == b"%PDF"):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(r.content)
        return str(target)
    return f"ERROR: PDF download failed, status={r.status_code}, size={len(r.content)}"
```

---

## Layer 4: 信号数据

### 4.1 当日强势股 + 题材归因 — 同花顺

```python
def fetch_hot_stocks(date: str = None) -> list:
    """
    同花顺当日强势股归因。
    date: 'YYYY-MM-DD'，None=今天
    返回: [{code, name, reason, close, change_pct, turnover_pct, ...}]
    """
    if date is None:
        date = date_type.today().strftime("%Y-%m-%d")
    
    url = (
        f"http://zx.10jqka.com.cn/event/api/getharden/"
        f"date/{date}/orderby/date/orderway/desc/charset/GBK/"
    )
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0"
    }
    r = requests.get(url, headers=headers, timeout=10)
    data = r.json()
    if data.get("errocode", 0) != 0:
        return []
    
    rows = data.get("data") or []
    result = []
    for row in rows:
        result.append({
            "code": row.get("code", ""),
            "name": row.get("name", ""),
            "reason": row.get("reason", ""),
            "close": row.get("close", ""),
            "change_pct": row.get("zhangfu", ""),
            "turnover_pct": row.get("huanshou", ""),
            "amount": row.get("chengjiaoe", ""),
            "dde_net": row.get("ddejingliang", ""),
            "market": row.get("market", ""),
        })
    return result
```

### 4.2 北向资金分钟流向 — 同花顺 hsgtApi

```python
def fetch_northbound_flow() -> list:
    """
    沪深股通当日实时分钟流向。
    返回: [{time, hgt_yi(沪股通累计净买入), sgt_yi(深股通累计净买入)}]
    单位: 亿元
    """
    url = "https://data.hexin.cn/market/hsgtApi/method/dayChart/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0",
        "Host": "data.hexin.cn",
        "Referer": "https://data.hexin.cn/",
    }
    r = requests.get(url, headers=headers, timeout=10)
    d = r.json()
    times = d.get("time", [])
    hgt = d.get("hgt", [])
    sgt = d.get("sgt", [])
    
    n = len(times)
    result = []
    for i in range(n):
        result.append({
            "time": times[i],
            "hgt_yi": hgt[i] if i < len(hgt) else None,
            "sgt_yi": sgt[i] if i < len(sgt) else None,
        })
    return result
```

### 4.3 概念板块归属 — 百度股市通

```python
def fetch_concept_blocks(code: str) -> dict:
    """
    百度股市通概念板块归属。
    返回: {industry: [...], concept: [...], region: [...], concept_tags: [...]}
    """
    url = (
        f"https://finance.pae.baidu.com/api/getrelatedblock"
        f"?code={code}&market=ab"
        f"&typeCode=all&finClientType=pc"
    )
    headers = {
        "Host": "finance.pae.baidu.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0",
        "Accept": "application/vnd.finance-web.v1+json",
        "Origin": "https://gushitong.baidu.com",
        "Referer": "https://gushitong.baidu.com/",
    }
    r = requests.get(url, headers=headers, timeout=10)
    d = r.json()
    if str(d.get("ResultCode", -1)) != "0":
        return {"industry": [], "concept": [], "region": [], "concept_tags": []}
    
    result = {"industry": [], "concept": [], "region": [], "concept_tags": []}
    for block in d.get("Result", []):
        block_type = block.get("type", "")
        for item in block.get("list", []):
            entry = {
                "name": item.get("name", ""),
                "change_pct": item.get("increase", ""),
                "desc": item.get("desc", ""),
            }
            if "行业" in block_type:
                result["industry"].append(entry)
            elif "概念" in block_type:
                result["concept"].append(entry)
                result["concept_tags"].append(entry["name"])
            elif "地域" in block_type:
                result["region"].append(entry)
    return result
```

### 4.4 龙虎榜

```python
def fetch_dragon_tiger(code: str, date: str = None) -> dict:
    """
    龙虎榜数据。
    date: YYYY-MM-DD，None=今天
    look_back: 回看天数
    返回: {records: [...], institution: {...}}
    """
    if date is None:
        date = date_type.today().strftime("%Y-%m-%d")
    start = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=60)).strftime("%Y-%m-%d")
    
    # 上榜记录
    data = eastmoney_datacenter(
        "RPT_DAILYBILLBOARD_DETAILSNEW",
        filter_str=f"(TRADE_DATE>='{start}')(TRADE_DATE<='{date}')(SECURITY_CODE=\"{code}\")",
        page_size=50,
        sort_columns="TRADE_DATE", sort_types="-1",
    )
    records = []
    for row in data:
        records.append({
            "date": str(row.get("TRADE_DATE", ""))[:10],
            "reason": row.get("EXPLANATION", ""),
            "net_buy_wan": round((row.get("BILLBOARD_NET_AMT") or 0) / 10000, 1),
            "turnover": round(float(row.get("TURNOVERRATE") or 0), 2),
            "change_pct": round(float(row.get("CHANGE_RATE") or 0), 2),
        })
    
    # 机构买卖统计
    institution = {"buy_amt_wan": 0, "sell_amt_wan": 0}
    if records:
        latest_date = records[0]["date"]
        buy_data = eastmoney_datacenter(
            "RPT_BILLBOARD_DAILYDETAILSBUY",
            filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
            page_size=10,
        )
        sell_data = eastmoney_datacenter(
            "RPT_BILLBOARD_DAILYDETAILSSELL",
            filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
            page_size=10,
        )
        for row in buy_data:
            if str(row.get("OPERATEDEPT_CODE", "")) == "0":
                institution["buy_amt_wan"] += round((row.get("BUY") or 0) / 10000, 1)
        for row in sell_data:
            if str(row.get("OPERATEDEPT_CODE", "")) == "0":
                institution["sell_amt_wan"] += round((row.get("SELL") or 0) / 10000, 1)
    
    institution["net_amt_wan"] = round(institution["buy_amt_wan"] - institution["sell_amt_wan"], 1)
    return {"records": records, "institution": institution}
```

### 4.5 限售解禁日历

```python
def fetch_lockup_expiry(code: str, date: str = None) -> dict:
    """
    限售解禁日历。
    返回: {history: [...], upcoming: [...]}
    """
    if date is None:
        date = date_type.today().strftime("%Y-%m-%d")
    forward_end = (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=90)).strftime("%Y-%m-%d")
    
    # 历史解禁
    hist_data = eastmoney_datacenter(
        "RPT_LIFT_STAGE",
        filter_str=f"(SECURITY_CODE=\"{code}\")",
        page_size=15,
        sort_columns="FREE_DATE", sort_types="-1",
    )
    history = []
    for row in hist_data:
        history.append({
            "date": str(row.get("FREE_DATE", ""))[:10],
            "type": row.get("LIMITED_STOCK_TYPE", ""),
            "shares": row.get("FREE_SHARES_NUM", 0),
            "ratio": row.get("FREE_RATIO", 0),
        })
    
    # 未来待解禁
    upcoming_data = eastmoney_datacenter(
        "RPT_LIFT_STAGE",
        filter_str=f"(SECURITY_CODE=\"{code}\")(FREE_DATE>='{date}')(FREE_DATE<='{forward_end}')",
        page_size=20,
        sort_columns="FREE_DATE", sort_types="1",
    )
    upcoming = []
    for row in upcoming_data:
        upcoming.append({
            "date": str(row.get("FREE_DATE", ""))[:10],
            "type": row.get("LIMITED_STOCK_TYPE", ""),
            "shares": row.get("FREE_SHARES_NUM", 0),
            "ratio": row.get("FREE_RATIO", 0),
        })
    
    return {"history": history, "upcoming": upcoming}
```

### 4.6 行业板块排名

```python
def fetch_industry_ranking(top_n: int = 20) -> dict:
    """
    全行业涨跌幅排名（东财行业板块，~100个行业）。
    返回: {top: [...], bottom: [...], total: int}
    """
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    params = {
        "pn": "1", "pz": "100", "po": "1", "np": "1",
        "fltt": "2", "invt": "2",
        "fs": "m:90+t:2",
        "fields": "f2,f3,f4,f12,f13,f14,f104,f105,f128,f136,f140,f141,f207",
    }
    headers = {"User-Agent": UA}
    r = requests.get(url, params=params, headers=headers, timeout=15)
    d = r.json()
    items = d.get("data", {}).get("diff", [])
    if not items:
        return {"top": [], "bottom": [], "total": 0}
    
    rows = []
    for i, item in enumerate(items):
        rows.append({
            "rank": i + 1,
            "name": item.get("f14", ""),
            "change_pct": item.get("f3", 0),
            "code": item.get("f12", ""),
            "up_count": item.get("f104", 0),
            "down_count": item.get("f105", 0),
            "leader": item.get("f140", ""),
            "leader_change": item.get("f136", 0),
        })
    
    return {
        "top": rows[:top_n],
        "bottom": rows[-top_n:],
        "total": len(rows),
    }
```

---

## Layer 5: 资金面数据

### 5.1 分钟级资金流向

```python
def fetch_fund_flow_minute(code: str) -> list:
    """
    个股资金流向（分钟级，当日盘中）。
    返回: [{time, main_net, small_net, mid_net, large_net, super_net}]
    单位: 元
    """
    secid = f"1.{code}" if code.startswith("6") else f"0.{code}"
    url = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
    params = {
        "secid": secid, "klt": 1,
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57",
    }
    headers = {
        "User-Agent": UA,
        "Referer": "https://quote.eastmoney.com/",
        "Origin": "https://quote.eastmoney.com",
    }
    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        d = r.json()
    except Exception:
        return []
    
    rows = []
    for line in d.get("data", {}).get("klines", []):
        parts = line.split(",")
        if len(parts) >= 6:
            rows.append({
                "time": parts[0],
                "main_net": float(parts[1]),
                "small_net": float(parts[2]),
                "mid_net": float(parts[3]),
                "large_net": float(parts[4]),
                "super_net": float(parts[5]),
            })
    return rows
```

### 5.2 120日资金流向（日级）

```python
def fetch_fund_flow_120d(code: str) -> list:
    """
    个股资金流（日级，最近120个交易日）。
    返回: [{date, main_net, small_net, mid_net, large_net, super_net}]
    单位: 元
    """
    market_code = 1 if code.startswith("6") else 0
    url = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
    params = {
        "secid": f"{market_code}.{code}",
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
        "lmt": "120",
    }
    headers = {
        "User-Agent": UA,
        "Referer": "https://quote.eastmoney.com/",
        "Origin": "https://quote.eastmoney.com",
    }
    try:
        r = requests.get(url, params=params, headers=headers, timeout=15)
        d = r.json()
    except Exception:
        return []
    
    klines = d.get("data", {}).get("klines", [])
    rows = []
    for line in klines:
        parts = line.split(",")
        if len(parts) >= 7:
            rows.append({
                "date": parts[0],
                "main_net": float(parts[1]) if parts[1] != "-" else 0,
                "small_net": float(parts[2]) if parts[2] != "-" else 0,
                "mid_net": float(parts[3]) if parts[3] != "-" else 0,
                "large_net": float(parts[4]) if parts[4] != "-" else 0,
                "super_net": float(parts[5]) if parts[5] != "-" else 0,
            })
    return rows
```

### 5.3 融资融券明细

```python
def fetch_margin_trading(code: str, page_size: int = 30) -> list:
    """
    融资融券明细（日级）。
    返回: [{date, rzye(融资余额), rzmre(融资买入), rqye(融券余额), ...}]
    """
    data = eastmoney_datacenter(
        "RPTA_WEB_RZRQ_GGMX",
        filter_str=f'(SCODE="{code}")',
        page_size=page_size,
        sort_columns="DATE", sort_types="-1",
    )
    rows = []
    for row in data:
        rows.append({
            "date": str(row.get("DATE", ""))[:10],
            "rzye": row.get("RZYE", 0),
            "rzmre": row.get("RZMRE", 0),
            "rzche": row.get("RZCHE", 0),
            "rqye": row.get("RQYE", 0),
            "rqmcl": row.get("RQMCL", 0),
            "rqchl": row.get("RQCHL", 0),
            "rzrqye": row.get("RZRQYE", 0),
        })
    return rows
```

### 5.4 大宗交易

```python
def fetch_block_trade(code: str, page_size: int = 20) -> list:
    """
    大宗交易记录。
    返回: [{date, price, vol, amount, buyer, seller, premium_pct}]
    """
    data = eastmoney_datacenter(
        "RPT_DATA_BLOCKTRADE",
        filter_str=f'(SECURITY_CODE="{code}")',
        page_size=page_size,
        sort_columns="TRADE_DATE", sort_types="-1",
    )
    rows = []
    for row in data:
        close = row.get("CLOSE_PRICE") or 0
        deal_price = row.get("DEAL_PRICE") or 0
        premium = ((deal_price / close - 1) * 100) if close else 0
        rows.append({
            "date": str(row.get("TRADE_DATE", ""))[:10],
            "price": deal_price,
            "close": close,
            "premium_pct": round(premium, 2),
            "vol": row.get("DEAL_VOLUME", 0),
            "amount": row.get("DEAL_AMT", 0),
            "buyer": row.get("BUYER_NAME", ""),
            "seller": row.get("SELLER_NAME", ""),
        })
    return rows
```

### 5.5 股东户数变化

```python
def fetch_holder_change(code: str, page_size: int = 10) -> list:
    """
    股东户数变化（季度级）。
    返回: [{date, holder_num, change_num, change_ratio, avg_shares}]
    """
    data = eastmoney_datacenter(
        "RPT_HOLDERNUMLATEST",
        filter_str=f'(SECURITY_CODE="{code}")',
        page_size=page_size,
        sort_columns="END_DATE", sort_types="-1",
    )
    rows = []
    for row in data:
        rows.append({
            "date": str(row.get("END_DATE", ""))[:10],
            "holder_num": row.get("HOLDER_NUM", 0),
            "change_num": row.get("HOLDER_NUM_CHANGE", 0),
            "change_ratio": row.get("HOLDER_NUM_RATIO", 0),
            "avg_shares": row.get("AVG_FREE_SHARES", 0),
        })
    return rows
```

### 5.6 分红送转历史

```python
def fetch_dividend_history(code: str, page_size: int = 20) -> list:
    """
    分红送转历史。
    返回: [{date, bonus_rmb(每股派息), transfer_ratio(转增), bonus_ratio(送股)}]
    """
    data = eastmoney_datacenter(
        "RPT_SHAREBONUS_DET",
        filter_str=f'(SECURITY_CODE="{code}")',
        page_size=page_size,
        sort_columns="EX_DIVIDEND_DATE", sort_types="-1",
    )
    rows = []
    for row in data:
        rows.append({
            "date": str(row.get("EX_DIVIDEND_DATE", ""))[:10],
            "bonus_rmb": row.get("PRETAX_BONUS_RMB", 0),
            "transfer_ratio": row.get("TRANSFER_RATIO", 0),
            "bonus_ratio": row.get("BONUS_RATIO", 0),
            "plan": row.get("ASSIGN_PROGRESS", ""),
        })
    return rows
```

---

## Layer 6: 基础信息

### 6.1 个股基本信息 — 东财 push2

```python
def fetch_stock_info(code: str) -> dict:
    """
    东财个股基本面信息。
    返回: {code, name, industry, total_shares, float_shares, mcap, float_mcap, list_date, price}
    """
    market_code = 1 if code.startswith("6") else 0
    url = "https://push2.eastmoney.com/api/qt/stock/get"
    params = {
        "fltt": "2", "invt": "2",
        "fields": "f57,f58,f84,f85,f127,f116,f117,f189,f43",
        "secid": f"{market_code}.{code}",
    }
    headers = {"User-Agent": UA}
    r = requests.get(url, params=params, headers=headers, timeout=10)
    d = r.json().get("data", {})
    return {
        "code": d.get("f57", ""),
        "name": d.get("f58", ""),
        "industry": d.get("f127", ""),
        "total_shares": d.get("f84", 0),
        "float_shares": d.get("f85", 0),
        "mcap": d.get("f116", 0),
        "float_mcap": d.get("f117", 0),
        "list_date": str(d.get("f189", "")),
        "price": d.get("f43", 0),
    }
```

### 6.2 个股新闻 — 东财

```python
def fetch_stock_news(code: str, page_size: int = 20) -> list:
    """
    东财个股新闻。
    返回: [{title, content, time, source, url}]
    """
    cb = "jQuery_news"
    url = "https://search-api-web.eastmoney.com/search/jsonp"
    inner_params = json.dumps({
        "uid": "",
        "keyword": code,
        "type": ["cmsArticleWebOld"],
        "client": "web",
        "clientType": "web",
        "clientVersion": "curr",
        "param": {"cmsArticleWebOld": {"searchScope": "default", "sort": "default",
                  "pageIndex": 1, "pageSize": page_size, "preTag": "", "postTag": ""}},
    }, separators=(',', ':'))
    params = {"cb": cb, "param": inner_params}
    headers = {"User-Agent": UA, "Referer": "https://so.eastmoney.com/"}
    r = requests.get(url, params=params, headers=headers, timeout=15)
    
    text = r.text
    json_str = text[text.index("(") + 1 : text.rindex(")")]
    d = json.loads(json_str)
    
    rows = []
    articles = d.get("result", {}).get("cmsArticleWebOld", {}).get("list", [])
    for a in articles:
        rows.append({
            "title": re.sub(r'<[^>]+>', '', a.get("title", "")),
            "content": re.sub(r'<[^>]+>', '', a.get("content", ""))[:200],
            "time": a.get("date", ""),
            "source": a.get("mediaName", ""),
            "url": a.get("url", ""),
        })
    return rows
```

### 6.3 全市场快讯 — 财联社

```python
def fetch_market_news(page_size: int = 50) -> list:
    """
    财联社电报（全市场实时快讯）。
    返回: [{title, content, time}]
    """
    url = "https://www.cls.cn/nodeapi/telegraphList"
    params = {"rn": str(page_size), "page": "1"}
    headers = {"User-Agent": UA, "Referer": "https://www.cls.cn/"}
    r = requests.get(url, params=params, headers=headers, timeout=10)
    d = r.json()
    
    rows = []
    for item in d.get("data", {}).get("roll_data", []):
        rows.append({
            "title": item.get("title", "") or item.get("brief", ""),
            "content": item.get("content", "") or item.get("brief", ""),
            "time": item.get("ctime", ""),
        })
    return rows
```

### 6.4 巨潮公告

```python
def fetch_announcements(code: str, page_size: int = 30) -> list:
    """
    巨潮公告全文检索。
    返回: [{title, type, date, url}]
    """
    url = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
    if code.startswith("6"):
        org_id = f"gssh0{code}"
    elif code.startswith("8") or code.startswith("4"):
        org_id = f"gsbj0{code}"
    else:
        org_id = f"gssz0{code}"
    
    payload = {
        "stock": f"{code},{org_id}",
        "tabName": "fulltext",
        "pageSize": str(page_size),
        "pageNum": "1",
        "column": "",
        "category": "",
        "plate": "",
        "seDate": "",
        "searchkey": "",
        "secid": "",
        "sortName": "",
        "sortType": "",
        "isHLtitle": "true",
    }
    headers = {
        "User-Agent": UA,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": "https://www.cninfo.com.cn/new/disclosure",
        "Origin": "https://www.cninfo.com.cn",
    }
    r = requests.post(url, data=payload, headers=headers, timeout=15)
    d = r.json()
    
    rows = []
    for item in d.get("announcements", []) or []:
        ts = item.get("announcementTime")
        if isinstance(ts, (int, float)):
            date_str = datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d")
        else:
            date_str = str(ts)[:10] if ts else ""
        rows.append({
            "title": item.get("announcementTitle", ""),
            "type": item.get("announcementTypeName", ""),
            "date": date_str,
            "url": f"https://www.cninfo.com.cn/new/disclosure/detail?annoId={item.get('announcementId', '')}",
        })
    return rows
```

---

## 估值计算工具

```python
def calc_forward_pe(price: float, eps_forecast: float) -> float:
    """前向PE = 当前股价 / 一致预期EPS"""
    if eps_forecast <= 0:
        return float("inf")
    return price / eps_forecast

def calc_peg(pe: float, cagr: float) -> float:
    """PEG = 前向PE / (CAGR * 100)"""
    if cagr <= 0:
        return float("inf")
    return pe / (cagr * 100)

def calc_pe_digestion(current_pe: float, cagr: float, target_pe: float = 30) -> float:
    """当前PE消化到目标PE需要多少年（target_pe默认30x）"""
    if current_pe <= target_pe:
        return 0.0
    if cagr <= 0:
        return float("inf")
    return math.log(current_pe / target_pe) / math.log(1 + cagr)
```

---

## 数据源可靠性速查

| 优先级 | 数据源 | 用途 | 封IP风险 |
|--------|--------|------|---------|
| 1 | mootdx (TCP) | K线+盘口+财务快照+F10 | 极低 |
| 2 | 腾讯财经 (HTTP) | PE/PB/市值/换手率/指数/ETF | 低 |
| 3 | 东财 datacenter (HTTP) | 龙虎榜/解禁/融资融券/大宗/股东/分红 | 低 |
| 4 | 东财 push2 (HTTP) | 资金流分钟级+120日/行业板块 | 低 |
| 5 | 东财 reportapi (HTTP) | 研报列表+PDF下载 | 低 |
| 6 | 同花顺热点 (HTTP) | 强势股+题材归因 | 极低 |
| 7 | 同花顺 hsgtApi (HTTP) | 北向资金分钟级 | 极低 |
| 8 | 同花顺 basic (HTTP) | 一致预期EPS | 低 |
| 9 | 百度股市通 (HTTP) | 概念板块+K线带MA | 极低 |
| 10 | 新浪财经 (HTTP) | 三表（利润/资产/现金） | 低 |
| 11 | 巨潮 cninfo (HTTP) | 公告全文 | 低 |
| 12 | 财联社 (HTTP) | 全市场电报 | 低 |

---

## 常见问题

### Q: 交易时间段和非交易时间有什么区别？
A: mootdx 在非交易时间无法获取实时盘口和逐笔成交，但 K线和财务数据不受影响。腾讯财经 24 小时可用。

### Q: 周K线/月K线/年K线的数据从哪里来？
A: 周K线和月K线直接来自 mootdx（category=5/6），年K线从月线聚合计算。所有周期数据保持一致。

### Q: 财报数据更新频率？
A: 新浪三表按季报/中报/年报更新，一般报告期后1-4周内上线。mootdx 季报快照也同步更新。

### Q: 研报 PDF 下载需要什么特殊处理？
A: 东财 PDF 服务器有 TencentEdgeOne JS 反爬，需预设 `__tst_status` + `EO_Bot_Ssid` Cookie（当前为静态值）。同时建议验证 PDF 魔术字节 `%PDF`。

### Q: 哪些功能需要付费/API Key？
A: 全部功能免费，无需任何 API Key。只有 iwencai 语义搜索需要 Key（可选，详见下方 iwencai 章节）。

### Q: Windows 上运行注意什么？
A: `python` 命令可能指向 Windows Store 空壳（exit code 49），使用 `py` 启动器：`py -m pip install ...`。

---

## 版本历史

- **V1.2** (2026-06-09): 新增「实战经验」章节 — 研报下载完整工作流、Windows环境踩坑、PDF反爬Cookie维护、新浪API dict结构适配、批量下载策略、与company-analysis协同最佳实践。
- **V1.1** (2026-06-01): 修复新浪财报 API — 适配实际 `report_list` dict 结构（非旧版 list），新增 `_parse_sina_report()` 通用解析器。三表函数改为返回标准化 `item_field` 键名 + 同比变化率 `_yoy` 字段。已实测验证 603659 利润表。
- **V2.0** (2026-06-20): 合并 a-stock-data 全部能力。新增：百度K线MA、iwencai NL搜索、东财全球资讯、mootdx F10、全市场龙虎榜、stockstats技术指标、完整调研流程。a-stock-data skill 已删除。
- **V1.0** (2026-06-01): 初始版本，整合 a-stock-data (V3.3) 和 daily_stock_analysis 的数据获取能力。六层数据域，30+ 个 action，全部直连 HTTP API。

---

## 实战经验（V1.2 增量，2026-06-09 更新）

以下为在实战使用中发现的关键经验，**未在以上代码中体现但极其重要**。

### 1. 研报下载完整工作流（已验证可靠）

**Step 1: 搜索 → Step 2: 下载 PDF，两步走。**

```python
# Step 1: 用 reportapi 全量拉取 + 本地关键词过滤
# 必须遍历 qType=0,1,2 三种类型，每种类型的数据不同
# 去重：按 infoCode 去重（同一份研报可能出现在多个 qType）
# 时间范围：建议 3-6 个月窗口，太宽拉取慢

# Step 2: 下载时 Cookie 是必须的
session.cookies.set("__tst_status", "3600805288#;")
session.cookies.set("EO_Bot_Ssid", "2545221632;")

# Step 3: 验证 PDF — magic bytes + 最小文件大小
if r.content[:4] == b"%PDF" and len(r.content) >= 2048:
```

### 2. 东财 reportapi 的关键细节

- **关键词必须是** `title` 内匹配（不是 content/body），东财API不返回正文
- **qType=0（个股）**：覆盖某只股票的研报，附带 EPS 预测和评级
- **qType=1（行业）**：行业策略/深度报告，通常页数更多、质量更高
- **qType=2（策略）**：市场策略报告，宏观+资产配置
- **不要对单个 qType 请求超过 200 页**，每页 100 条，超了会被限流
- **page sleep 0.15-0.3 秒**，请求过快会触发风控返回空数据

### 3. Windows 环境实战坑

| 坑 | 现象 | 解决 |
|----|------|------|
| **`python` 命令** | `exit code 49`，无任何输出 | 用 `py` 启动器（`py script.py` 或 `py -c "code"`） |
| **GBK 编码** | `UnicodeEncodeError: 'gbk' codec can't encode character '✅'` | 在脚本开头加 `sys.stdout.reconfigure(encoding='utf-8')` 或使用 ASCII 替代 emoji |
| **中文文件名 + bash mv** | `Device or resource busy` | Windows bash 对中文文件名处理不稳，建议下载时用英文名，最后用 `py` 脚本批量重命名 |
| **curl 无法下载东财PDF** | 返回 0 字节 | 东财 `pdf.dfcfw.com` 需要完整的 Cookie + Referer header，curl 传递 Cookie 困难，**必须用 Python requests + Session** |

### 4. PDF 下载成功率关键

- **Cookie 当前有效值**（2026-06-09实测）：`__tst_status=3600805288#;` / `EO_Bot_Ssid=2545221632;`
- ⚠️ Cookie 可能定期过期，若突然全部下载失败 → 从浏览器重新抓取 Cookie
- **Referer 必须带**：`https://data.eastmoney.com/`
- **info_code 格式**：`AP202606091823399406`（AP开头，不要带 H3_ 前缀，URL 模板会自动拼接）
- **并发下载会导致封 IP**，建议串行或间隔 1 秒以上

### 5. 财报数据（新浪API）V1.1 关键修复

- 新浪 `getFinanceReport2022` 的 `report_list` **不是 list 而是 dict**（key=报告期日期如"20251231"）
- 每个报告期的 `data` 数组嵌套在 report 对象内部，不是平铺
- 同比变化率字段 `item_tongbi` 是**小数**（0.35325=35.3%），需 `×100` 转换为百分比
- 部分字段的 `item_tongbi` 可能为 `None` 或空字符串，需判空

### 6. 批量下载研报的高效策略

```
目标：下载"N篇关于X主题的最新研报"

1. 用 reportapi 搜索 X 关键词 → 得到 N_candidates 篇
2. 按 attachPages 排序，优先下载页数多的（通常质量更高）
3. 过滤 orgSName 排除自媒体/咨询公司（保留券商+期货）
4. 去重（同 title + 同 org → 保留最新 date）
5. 串行下载，每篇间隔 0.5-1 秒
6. 命名规范：{YYYYMMDD}_{机构简称}_{标题前30字}.pdf
```

### 7. 与 company-analysis skill 的协同

- `company-analysis` 调用行情数据 → 用 `realtime_quote`（腾讯）获取 PE/PB/市值
- `company-analysis` 需要研报数据 → 用 `reports_by_stock` 获取该股票的覆盖情况
- `company-analysis` 需要 EPS 预测 → 用 `eps_forecast`（同花顺）获取一致预期
- **最佳实践**：company-analysis 先调用 stock-data-hub 拿数据，再 WebSearch 补足文本类信息

---

## V2.0 新增能力（合并自 a-stock-data）

### 百度K线带MA5/10/20

**核心价值：** 返回时自带均线数据，无需本地计算。

```python
def baidu_kline_with_ma(code: str, start_time: str = "") -> dict:
    """百度股市通K线 — 返回时自带 ma5/ma10/ma20 均价"""
    url = "https://finance.pae.baidu.com/selfselect/getstockquotation"
    params = {
        "all": "1", "isIndex": "false", "isBk": "false", "isBlock": "false",
        "isFutures": "false", "isStock": "true", "newFormat": "1",
        "group": "quotation_kline_ab", "finClientType": "pc",
        "code": code, "start_time": start_time, "ktype": "1",
    }
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/vnd.finance-web.v1+json",
        "Origin": "https://gushitong.baidu.com",
        "Referer": "https://gushitong.baidu.com/",
    }
    r = requests.get(url, params=params, headers=headers, timeout=10)
    d = r.json()
    result = d.get("Result", {})
    md = result.get("newMarketData", {})
    keys = md.get("keys", [])  # includes: ma5avgprice, ma10avgprice, ma20avgprice
    rows = md.get("marketData", "").split(";")
    return {"keys": keys, "rows": rows}

# 用法
data = baidu_kline_with_ma("600519")
print("字段:", data["keys"][:10])
print("最近5根K线:", data["rows"][-5:])
# keys 包含: time, open, close, high, low, volume, amount, ma5avgprice, ma10avgprice, ma20avgprice 等
```

### iwencai NL语义搜索研报

需要 API Key + X-Claw Headers（SkillHub 2.0 强制要求）。

```python
import os, json, secrets

IWENCAI_BASE = os.environ.get("IWENCAI_BASE_URL", "https://openapi.iwencai.com")
IWENCAI_KEY = os.environ.get("IWENCAI_API_KEY", "")

def _claw_headers(call_type: str = "normal") -> dict:
    """SkillHub 2.0 必须的 X-Claw 鉴权头"""
    return {
        "X-Claw-Call-Type": call_type,
        "X-Claw-Skill-Id": "report-search",
        "X-Claw-Skill-Version": "2.0.0",
        "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none",
        "X-Claw-Trace-Id": secrets.token_hex(32),
    }

def iwencai_search(query: str, channel: str = "report", size: int = 50) -> list:
    """
    iwencai 语义搜索。
    channel: "report"(研报) / "announcement"(公告) / "news"(新闻)
    size: 默认10, 实测可调到50（隐藏参数）
    """
    headers = {
        "Authorization": f"Bearer {IWENCAI_KEY}",
        "Content-Type": "application/json",
        **_claw_headers(),
    }
    payload = {
        "channels": [channel],
        "app_id": "AIME_SKILL",
        "query": query,
        "size": size,
    }
    r = requests.post(
        f"{IWENCAI_BASE}/v1/comprehensive/search",
        json=payload, headers=headers, timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"iwencai HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    if data.get("status_code", 0) != 0:
        raise RuntimeError(f"iwencai error: {data.get('status_msg', '')}")
    return data.get("data") or []

def iwencai_query(query: str, page: int = 1, limit: int = 50) -> list:
    """iwencai NL数据查询（结构化字段）。例: "贵州茅台 ROE" → DataFrame-like rows"""
    headers = {
        "Authorization": f"Bearer {IWENCAI_KEY}",
        "Content-Type": "application/json",
        **_claw_headers(),
    }
    payload = {
        "query": query,
        "page": str(page),
        "limit": str(limit),
        "is_cache": "1",
        "expand_index": "true",
    }
    r = requests.post(
        f"{IWENCAI_BASE}/v1/query2data",
        json=payload, headers=headers, timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"iwencai HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    if data.get("status_code", 0) != 0:
        raise RuntimeError(f"iwencai error: {data.get('status_msg', '')}")
    return data.get("datas") or []

def dedup_articles(articles: list) -> list:
    """同一uid仅保留score最高的段落"""
    best = {}
    for a in articles:
        uid = a.get("uid", "") or f"{a.get('title','')}|{a.get('publish_date','')}"
        score = float(a.get("score", 0))
        if uid not in best or score > float(best[uid].get("score", 0)):
            best[uid] = a
    return sorted(best.values(), key=lambda x: x.get("publish_date", ""), reverse=True)

# 用法: NL语义搜索研报
articles = iwencai_search("人形机器人 行星滚柱丝杠 2026", channel="report", size=50)
articles = dedup_articles(articles)
for a in articles[:5]:
    extra = a.get("extra") or {}
    if isinstance(extra, str):
        extra = json.loads(extra)
    print(f"{a.get('publish_date','')[:10]} | {extra.get('organization','')} | {a.get('title','')[:60]}")
```

**iwencai 的唯一价值：** NL 主题搜索。"人形机器人 行星滚柱丝杠" 这种跨主题检索只有 iwencai 能做。按标的搜研报走东财 reportapi 更稳定。无 API Key 时可用 `reports_by_topic` 替代（全量拉取+本地关键词过滤）。

### 东财全球资讯 7×24

```python
import uuid

def fetch_global_news(page_size: int = 50) -> list:
    """
    东方财富全球财经资讯（7x24 滚动）。
    返回: [{title, summary, time}]
    """
    url = "https://np-weblist.eastmoney.com/comm/web/getFastNewsList"
    params = {
        "client": "web", "biz": "web_724",
        "fastColumn": "102", "sortEnd": "",
        "pageSize": str(page_size),
        "req_trace": str(uuid.uuid4()),
    }
    headers = {"User-Agent": UA, "Referer": "https://kuaixun.eastmoney.com/"}
    r = requests.get(url, params=params, headers=headers, timeout=10)
    d = r.json()

    rows = []
    for item in d.get("data", {}).get("fastNewsList", []):
        rows.append({
            "title": item.get("title", ""),
            "summary": item.get("summary", "")[:200],
            "time": item.get("showTime", ""),
        })
    return rows
```

### mootdx F10 公司资料

```python
from mootdx.quotes import Quotes

def fetch_f10_info(code: str, category: str = None) -> dict:
    """
    mootdx F10 公司文本资料（9大类）。
    category: 不传返回全部；可选 "最新提示"/"公司概况"/"财务分析"/"股东研究"/
             "股本结构"/"资本运作"/"业内点评"/"行业分析"/"公司大事"
    """
    client = Quotes.factory(market='std')
    if category:
        text = client.F10(symbol=code, name=category)
        return {"category": category, "text": text}
    
    categories = [
        "最新提示", "公司概况", "财务分析",
        "股东研究", "股本结构", "资本运作",
        "业内点评", "行业分析", "公司大事",
    ]
    result = {}
    for cat in categories:
        text = client.F10(symbol=code, name=cat)
        result[cat] = text[:500] if text else "(空)"
    return result
```

> **优化提示：** "股东研究" 中的【4.股东变化】章节含大量历史十大股东列表，实测 16000+ chars。建议只保留最新一期（-70% token）。

### 全市场龙虎榜

```python
def fetch_daily_dragon_tiger(trade_date: str = None, min_net_buy: float = None) -> dict:
    """
    全市场龙虎榜。
    trade_date: YYYY-MM-DD（默认当日）
    min_net_buy: 净买入下限（万元），None 不过滤
    返回: {date, total_records, stocks: [{code, name, reason, close, change_pct,
           net_buy_wan, buy_wan, sell_wan, turnover_pct}]}
    """
    if trade_date is None:
        trade_date = datetime.now().strftime("%Y-%m-%d")

    data = eastmoney_datacenter(
        "RPT_DAILYBILLBOARD_DETAILSNEW",
        filter_str=f"(TRADE_DATE>='{trade_date}')(TRADE_DATE<='{trade_date}')",
        page_size=500,
        sort_columns="BILLBOARD_NET_AMT", sort_types="-1",
    )
    if not data:
        return {"date": trade_date, "total_records": 0, "stocks": [],
                "note": "无数据（非交易日或盘后未更新）"}

    actual_date = str(data[0].get("TRADE_DATE", ""))[:10] if data else trade_date
    stocks = []
    for row in data:
        net_buy = (row.get("BILLBOARD_NET_AMT") or 0) / 10000
        if min_net_buy is not None and net_buy < min_net_buy:
            continue
        stocks.append({
            "code": row.get("SECURITY_CODE", ""),
            "name": row.get("SECURITY_NAME_ABBR", ""),
            "reason": row.get("EXPLANATION", ""),
            "close": row.get("CLOSE_PRICE") or 0,
            "change_pct": round(float(row.get("CHANGE_RATE") or 0), 2),
            "net_buy_wan": round(net_buy, 1),
            "buy_wan": round((row.get("BILLBOARD_BUY_AMT") or 0) / 10000, 1),
            "sell_wan": round((row.get("BILLBOARD_SELL_AMT") or 0) / 10000, 1),
            "turnover_pct": round(float(row.get("TURNOVERRATE") or 0), 2),
        })
    return {"date": actual_date, "total_records": len(stocks), "stocks": stocks}

# 用法
data = fetch_daily_dragon_tiger("2026-05-16")
print(f"{data['date']} 龙虎榜共 {data['total_records']} 条记录")
for s in data["stocks"][:10]:
    print(f"  {s['code']} {s['name']}: {s['reason']} | 净买{s['net_buy_wan']}万 涨跌{s['change_pct']}%")

# 只看净买入 > 5000 万的
data = fetch_daily_dragon_tiger("2026-05-16", min_net_buy=5000)
print(f"\n净买入 > 5000万: {data['total_records']} 条")
```

### 龙虎榜详细席位（增强版）

含买卖席位 TOP5 + 机构动向：

```python
def fetch_dragon_tiger_detail(code: str, trade_date: str, look_back: int = 30) -> dict:
    """
    龙虎榜数据聚合（含详细席位）。
    返回: {records: [...], seats: {buy: [...], sell: [...]}, institution: {...}}
    """
    start = datetime.strptime(trade_date, "%Y-%m-%d") - timedelta(days=look_back)
    start_str = start.strftime("%Y-%m-%d")

    # 1. 上榜记录
    data = eastmoney_datacenter(
        "RPT_DAILYBILLBOARD_DETAILSNEW",
        filter_str=f"(TRADE_DATE>='{start_str}')(TRADE_DATE<='{trade_date}')(SECURITY_CODE=\"{code}\")",
        page_size=50,
        sort_columns="TRADE_DATE", sort_types="-1",
    )
    records = []
    for row in data:
        records.append({
            "date": str(row.get("TRADE_DATE", ""))[:10],
            "reason": row.get("EXPLANATION", ""),
            "net_buy": round((row.get("BILLBOARD_NET_AMT") or 0) / 10000, 1),
            "turnover": round(float(row.get("TURNOVERRATE") or 0), 2),
        })

    # 2. 最近上榜的买卖席位 TOP5
    seats = {"buy": [], "sell": []}
    institution = {"buy_amt": 0, "sell_amt": 0, "net_amt": 0}
    if records:
        latest_date = records[0]["date"]
        # 买入席位
        buy_data = eastmoney_datacenter(
            "RPT_BILLBOARD_DAILYDETAILSBUY",
            filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
            page_size=10,
            sort_columns="BUY", sort_types="-1",
        )
        for row in buy_data[:5]:
            seats["buy"].append({
                "name": row.get("OPERATEDEPT_NAME", ""),
                "buy_amt": round((row.get("BUY") or 0) / 10000, 1),
                "sell_amt": round((row.get("SELL") or 0) / 10000, 1),
                "net": round((row.get("NET") or 0) / 10000, 1),
            })
            if str(row.get("OPERATEDEPT_CODE", "")) == "0":
                institution["buy_amt"] += row.get("BUY") or 0
        # 卖出席位
        sell_data = eastmoney_datacenter(
            "RPT_BILLBOARD_DAILYDETAILSSELL",
            filter_str=f"(TRADE_DATE='{latest_date}')(SECURITY_CODE=\"{code}\")",
            page_size=10,
            sort_columns="SELL", sort_types="-1",
        )
        for row in sell_data[:5]:
            seats["sell"].append({
                "name": row.get("OPERATEDEPT_NAME", ""),
                "buy_amt": round((row.get("BUY") or 0) / 10000, 1),
                "sell_amt": round((row.get("SELL") or 0) / 10000, 1),
                "net": round((row.get("NET") or 0) / 10000, 1),
            })
            if str(row.get("OPERATEDEPT_CODE", "")) == "0":
                institution["sell_amt"] += row.get("SELL") or 0

    institution["buy_amt"] = round(institution["buy_amt"] / 10000, 1)
    institution["sell_amt"] = round(institution["sell_amt"] / 10000, 1)
    institution["net_amt"] = round(institution["buy_amt"] - institution["sell_amt"], 1)

    return {"records": records, "seats": seats, "institution": institution}
```

### stockstats 技术指标

```python
from stockstats import StockDataFrame

def fetch_financial_indicators(code: str, limit: int = 60) -> dict:
    """
    计算常用技术指标。
    返回: {rsi_6, rsi_12, rsi_24, macd, macds, macdh, boll, boll_ub, boll_lb, ...}
    """
    # 先获取日K线数据
    klines = fetch_daily_kline(code, limit=limit)
    if not klines:
        return {"error": "No kline data"}
    
    # 转为 stockstats 需要的格式
    df = pd.DataFrame(klines)
    df = df.rename(columns={"date": "date", "open": "open", "close": "close",
                             "high": "high", "low": "low", "vol": "volume"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")
    
    stock = StockDataFrame.retype(df)
    
    # RSI
    rsi_6 = stock.get("rsi_6").iloc[-1] if "rsi_6" in stock else None
    rsi_12 = stock.get("rsi_12").iloc[-1] if "rsi_12" in stock else None
    rsi_24 = stock.get("rsi_24").iloc[-1] if "rsi_24" in stock else None
    
    # MACD
    macd = stock.get("macd").iloc[-1] if "macd" in stock else None
    macds = stock.get("macds").iloc[-1] if "macds" in stock else None
    macdh = stock.get("macdh").iloc[-1] if "macdh" in stock else None
    
    # BOLL
    boll = stock.get("boll").iloc[-1] if "boll" in stock else None
    boll_ub = stock.get("boll_ub").iloc[-1] if "boll_ub" in stock else None
    boll_lb = stock.get("boll_lb").iloc[-1] if "boll_lb" in stock else None
    
    return {
        "code": code, "rsi_6": rsi_6, "rsi_12": rsi_12, "rsi_24": rsi_24,
        "macd": macd, "macds": macds, "macdh": macdh,
        "boll": boll, "boll_ub": boll_ub, "boll_lb": boll_lb,
    }
```

### 完整调研流程（单票估值 + 批量对比）

```python
def full_valuation(code: str) -> dict:
    """单票完整估值分析 — 腾讯行情 + 同花顺一致预期 + PE消化/PEG"""
    # 1. 腾讯实时行情
    quote = fetch_realtime_quote(code)
    if "error" in quote:
        return {"error": quote["error"]}
    
    price = quote["price"]
    mcap = quote["mcap_yi"]
    pe_ttm = quote["pe_ttm"]
    pb = quote["pb"]
    
    # 2. 机构一致预期
    eps_data = fetch_eps_forecast(code)
    eps_cur = eps_data.get("current_year_eps")
    eps_next = eps_data.get("next_year_eps")
    analyst_count = eps_data.get("analyst_count", 0)
    
    # 3. 估值指标
    pe_fwd = price / eps_cur if eps_cur and eps_cur > 0 else float("inf")
    cagr = (eps_next / eps_cur - 1) if (eps_cur and eps_next and eps_cur > 0) else 0
    peg = pe_fwd / (cagr * 100) if cagr > 0 else float("inf")
    digest = (
        math.log(pe_fwd / 30) / math.log(1 + cagr)
        if pe_fwd > 30 and cagr > 0 else 0
    )
    
    return {
        "name": quote["name"], "price": price, "mcap_yi": mcap,
        "pe_ttm": pe_ttm, "pb": pb,
        "eps_cur": eps_cur, "eps_next": eps_next,
        "pe_fwd": round(pe_fwd, 1) if eps_cur and eps_cur > 0 else None,
        "cagr_pct": round(cagr * 100, 1) if cagr else None,
        "peg": round(peg, 2) if peg != float("inf") else None,
        "digest_years": round(digest, 1),
        "analyst_count": analyst_count,
    }

# 批量估值对比
def batch_valuation(codes: list) -> list:
    results = []
    for code in codes:
        try:
            r = full_valuation(code)
            results.append(r)
        except Exception as e:
            results.append({"code": code, "error": str(e)})
    return sorted(results, key=lambda x: x.get("pe_fwd") or 999)
```

### 信号层组合用法：题材热度 + 资金验证

```python
# 拉当日强势股 reason
df_hot = fetch_hot_stocks()

# 词频统计 reason 列里的题材关键词
from collections import Counter
all_tags = []
for r in df_hot:
    reason = r.get("reason", "")
    tags = [t.strip() for t in str(reason).split("+") if t.strip()]
    all_tags.extend(tags)

cnt = Counter(all_tags)
print("当日 TOP 10 题材热度:")
for tag, n in cnt.most_common(10):
    print(f"  {tag}: {n} 只")

# 同时拉北向当日流向，看资金流方向是否对应题材
df_north = fetch_northbound_flow()
if df_north:
    hgt_close = df_north[-1]["hgt_yi"]
    sgt_close = df_north[-1]["sgt_yi"]
    print(f"\n北向收盘累计: 沪股通 {hgt_close} 亿 / 深股通 {sgt_close} 亿")

# 叠加行业对比，看哪些行业资金在流入
comp = fetch_industry_ranking(10)
print("\n行业涨幅 TOP 5:")
for r in comp["top"][:5]:
    print(f"  {r['name']}: {r['change_pct']}% 涨{r['up_count']}跌{r['down_count']}")
```
