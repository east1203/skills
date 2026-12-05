---
name: stock-memory-freshness-workflow
description: 股票问答固定流程：先抓最新行情/资讯/公告/政策，再结合记忆中的研究结论；记忆陈旧即更新，分析后沉淀记忆
metadata: 
  node_type: memory
  type: feedback
  originSessionId: dd25b544-81ba-4814-ac78-6f96cdb97dad
---

用户要求（2026-12-03）：buddy_stock 分析的股票信息、研究、追踪必须形成记忆；以后每次股票问题，**先抓最新及时信息（行情/资讯/公告/政策），再结合已积累的知识分析**；知识陈旧要及时更新。

**Why:** 行情和事件每天变化，只靠记忆会给出过时结论；只抓数据不积累则流失已有研究深度。两者必须「最新数据打底 + 记忆提供背景/判断/历史脉络」。

**How to apply:**
1. **位置**：全部股票记忆存放于 buddy_stock skill 目录下 `memory/`（随 skill 迁移），索引为 `memory/MEMORY.md`。
2. 每次股票/产业问答：先 `Read memory/MEMORY.md` 定位相关快照并读取，再实时取数（realtime_quote / news / announcements / WebSearch 研报与政策），最后结合两者分析。
3. **价格/估值/目标价/评级一律以最新数据为准**；记忆中的价格数字只作历史参照，禁止当作当前价。
4. 用记忆前核对快照日期 vs 最新财报/公告/重大事件：跨财报季、目标价被穿越、持仓逻辑被事件改变 → 先更新记忆文件再作答，并标注「已更新」。
5. 每次深度分析/追踪结束后：在 `memory/` 创建或更新 `{公司}-{YYYY-MM}-snapshot.md`（已有文件则原地更新，不重复建），内容含行情快照+核心判断+目标价/买卖区间+止损+跟踪点+报告路径；同步更新 `memory/MEMORY.md` 索引行。
6. 与 [[buddy-stock-unified-entry]] 一致：所有股票问答仍走 buddy_stock 入口；出报告时仍须按 [[holdings-context-for-reports]] 加载持仓。
