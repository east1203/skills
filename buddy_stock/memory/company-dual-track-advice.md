---
name: company-dual-track-advice
description: 公司分析必须给双轨买卖建议——估值/配置轨 + 短线/技术轨（触发/买入区/技术止损/目标仓位/周期/失效），并说明一致性
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 48b87f9f-398f-4d5c-8818-942dcba89ea3
---

用户 2026-12-01 要求：分析公司时除了从估值角度给出买卖建议，也要从短线操作、技术面给出买卖建议。已写入 buddy_stock skill：`references/company-trade-plan.md`、`company-analysis.md` 模块 13a / Phase 8.5 / 禁止行为、`commands/analyze.md`、`company-workflow.md`、`technical-analysis/README.md`、SKILL.md 纪律 #16。

**Why:** 只有合理价/目标价无法回答“现在能不能买、在哪买、哪里错”；短线与配置的时间尺度、止损依据和仓位纪律完全不同，必须分开写并处理冲突。

**How to apply:**
- **估值/配置轨（3–12个月）**：评级、合理价值三档情景、配置买入区间、12个月目标、基本面止损（逻辑破坏条件）、仓位/批次/周期。
- **短线/技术轨（1–20交易日）**：方向；≥3种方法信号（量价/均线/MACD/BOLL-RSI-KDJ/威科夫/买点）；触发条件；买入区间；技术止损（MA20/前低/ATR 1.5–2倍）；目标1/2；短线仓位（单票≤5%，妖股≤2%）；持有周期；失效/不交易条件（涨停/RSI>80/偏离MA20>15%等）。
- **一致性矩阵**：估值多+技术多→共振可执行；估值多+技术空/超买→配置可等回踩；估值空+技术多→只做小仓短线；双空→回避/减仓。
- 报告独立章节「🎯 买卖建议（双轨）」，估值止损与技术止损分开写；禁止只给目标价、禁止用「逢低关注」。
- 技术位用 120 日 K + MA/前高前低/ATR 计算；与公告/财报事件时间线交叉；数据不足标注“技术面不可用”。
- 短线建议声明为概率交易，不构成投资建议。

关联：[[company-primary-source-analysis]]、[[tech-theme-company-analysis]]、[[moat-analysis-mandatory]]、[[report-cross-validation-rule]]
