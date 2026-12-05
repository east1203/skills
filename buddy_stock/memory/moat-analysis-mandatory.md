---
name: moat-analysis-mandatory
description: 公司分析必须包含独立的护城河章节（五类判定+量化锚+宽窄评级+趋势+估值含义）
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 65ae4139-1926-4c08-b654-dd00b8486426
---

用户要求：分析任何公司时，一定要分析公司的护城河。已落地为 buddy_stock 模块17（`references/company-analysis.md` §Phase 5.5）。

**Why:** 护城河决定盈利可持续性和估值溢价/折价，是"能不能长期赚钱"的核心判断；只看财务和成长性容易把周期红利误判为长期竞争力。

**How to apply:**
1. 每份个股研报必须设独立护城河章节，五要素缺一不可：①五类护城河判定（无形资产/成本优势/转换成本/网络效应/有效规模，每类附≥2项量化证据）②量化锚（ROIC−WACC利差、毛利率溢价、市占率趋势、客户留存、研发强度）③宽/窄/无评级 ④加固/稳定/侵蚀趋势+侵蚀因素 ⑤估值含义（溢价/中性/折价）
2. 必须主动排除伪护城河（无专利的"技术领先"、靠低价的"高市占"、大客户可自研的"客户关系"、产能过剩下的"规模大"）
3. 护城河趋势须与风险矩阵互相印证，结论须与估值章节的溢价/折价假设一致（参见 [[report-cross-validation-rule]]）

技能侧缓存注意：改动集中在 references/company-analysis.md，SKILL.md 仅加一行索引，符合 [[prompt-caching-optimization]] 的更新规则。
