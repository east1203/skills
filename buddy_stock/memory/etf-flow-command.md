---
name: etf-flow-command
description: /etf 命令 — 国家队ETF每日买卖日报+逐ETF明细+日期索引，增量缓存
metadata: 
  node_type: memory
  type: project
  originSessionId: 74f9c780-b12a-40e1-9c3f-08830ff1141b
---

2026-11-13 新增 `/etf`（buddy_stock 路由）：`scripts/etf_flow_daily.py` 按上交所/深交所日度份额 × 收盘价估算宽基ETF净申购，拆分“净买入合计 / 净卖出合计 / 净额”，逐日生成日报并维护日期索引。

**用法**：`/etf [YYYY-MM-DD | index | refresh]`；默认最近完整交易日。
**输出**：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\ETF资金流\`
- `国家队ETF买入追踪_2026-10-13_2026-11-12.html`：📊 总览导航入口（区间累计/单日峰值/核心10只/指数组/逐ETF排行/Top12热力图），**每次运行更新**
- `总览.html`：总览的短链接别名（内容相同，每次运行也更新）
- `index.html`：每日状态索引（23个交易日，可点进任意一天）
- `国家队ETF日报_YYYY-MM-DD.html`：逐ETF明细（当日净额/份额变化/5日/20日）
- `data/etf_cache.json`：份额/价格缓存，**勿删**

页面导航：左侧固定「每日索引」栏顶部为 `📊 总览`（直接指向旧链接兼容文件）/ `📚 索引总览`，下方按日期列出每日净额、当前日高亮、支持筛选；移动端顶部下拉；日报页有 `←前一日 / 后一日→ / 📊总览 / 📚索引`。

**关键**：默认累计起点 `ANCHOR=2026-10-13`（脚本顶部可改）；份额T+1确认，盘前运行自动回退上一交易日；腾讯K线被WAF 501，价格用新浪K线、东财备用；约82只宽基ETF，剔除行业/主题/跨境/债券。

**Why:** 用户要求把一次性ETF资金流报告固化为每日可追踪命令，并在页面中按日期索引每天状态。

**How to apply:** 每次运行后打开 `index.html`；历史日直接点开日报；数据源细节见 [[etf-share-data-sources]]，首份快照见 [[national-team-etf-flow-2026-11]]。
