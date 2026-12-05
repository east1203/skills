---
name: holdings-context-for-reports
description: 用户要求用 buddy_stock 出任何报告都先加载并引用其持仓（强制「📌持仓影响」小节）
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 8881602b-bdfe-40c8-9aa7-f0781a8fe93e
---

用 buddy_stock 出**任何报告**时，必须先加载用户持仓，并在报告中加入「📌 持仓影响 / 持仓视角」小节，把结论落到其持仓上。

**Why:** 用户希望报告不是市场空谈，而是能直接指导自己的组合（持仓高度集中于科技/AI 硬件链）。

**How to apply:**
- 权威清单：`ai_agent/stock_platform/报告/持仓追踪/holdings.json`（12只，字段 code/name/sector/cost/shares）。
- 刷新快照：`py skills/buddy_stock/scripts/holdings_context.py` → 写 `持仓快照_latest.json/.md`（腾讯行情，含今涨跌/浮盈/市值/权重/主题聚合；1次请求）。
- 主题→中证800行业映射：半导体、算力/服务器、智能硬件、工业软件 → 信息技术；光模块/CPO → 通信；汽车零部件 → 可选消费。
- 组合画像（2026-11-24 快照）：半导体≈30%、智能硬件≈25%、工业软件≈14%、算力≈12%、光模块≈6%、汽车零部件≈13%；合计市值≈92.7万。
- 历史报告只写静态持仓结构并标注快照日期，不写“今日”（快照为当前时点）。
- 已落地：`/crowding` 最新交易日渲染「📌持仓视角」（约81%集中在信息技术），历史页不含。
- 规则见 `skills/buddy_stock/references/holdings-context.md` 与 SKILL.md 内容纪律第13条。

关联：[[portfolio-2026-11-20-statement-sync]]、[[holdings-guide-command]]、[[buddy-stock-unified-entry]]。
