---
name: holdings-liquidation-2026-11-19
description: 2026-11-19清仓桐昆/荣盛/恒逸/新强联，持仓19→15只，holdings.json与portfolio.md已同步
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e35bc25-a14d-48f2-83a4-76b556869567
---

2026-11-19 用户确认清仓桐昆股份(601233)、荣盛石化(002493)、恒逸石化(000703)、新强联(300850)，持仓由19只降至15只。剩余持仓：恒力石化、卫星化学、利安隆、中国船舶、中鼎股份、均胜电子、小米集团-W、海康威视、紫光股份、浪潮信息、鼎捷数智、君正股份、星宸科技、华测检测、新易盛。

同日记录：恒力石化按16.08卖出10,600股（原17,400股，占60.9%），剩余6,800股，成本18.9不变；本次实现亏损约2.99万元（未计费用）。

调仓已同步至：`ai_agent/stock_platform/报告/持仓追踪/holdings.json`（备份 holdings_backup_2026-11-19.json）、`references/portfolio.md`、`holdings_guide.py` 的 DEFAULT_HOLDINGS；当日指引已按15只重新生成。

**Why:** 持仓指引/盘前盘后报告均以 holdings.json 为准，已清仓个股若仍被当持仓分析会误导决策（化工仅剩恒力/卫星/利安隆，高端制造仅剩中国船舶）。与 [[three-sector-portfolio-2026-11-12]] 的18只组合口径相比已过时。

**How to apply:** 任何持仓相关任务先读 holdings.json；桐昆/荣盛/恒逸/新强联仅作行业参考或研究跟踪，不再计入持仓与浮亏计算。金诚信不在 holdings.json，已转为非持仓研究跟踪。
