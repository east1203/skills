---
name: company-analysis-file-path-convention
description: "Company analysis outputs: MD/charts/xlsx stay in 公司资料; all analysis HTML reports go to stock_platform/报告/分析报告"
metadata: 
  node_type: memory
  type: project
  originSessionId: 25f303a3-44c0-4358-8e2a-db61c86e7484
---

Company analysis **source files** MUST be saved to:
`C:\Users\dongyongkang\OneDrive\2. 学习\5. 投资\公司资料\`

Directory structure:
- `{行业子目录}\{公司名}\` — e.g. `2. 化工\华峰化学\`, `1. 电池\宁德时代\`
- Subdirectories follow the existing convention: `1. 电池\`, `2. 化工\`, `3. 有色\`, etc.

File types saved here:
- 深度研究报告 `.md`
- 价格走势图 `.png`
- 财务数据 `.xlsx`

**HTML 成品（2026-11-20 起）统一保存到平台报告仓库**（平台报告中心与 `/catalog` 自动收录）：
- 公司深度 → `...\ai_agent\stock_platform\报告\分析报告\公司深度\`
- 产业洞察 → `...\报告\分析报告\产业洞察\`
- 专题研究（宏观/资金面/方法论等）→ `...\报告\分析报告\专题研究\`
- 历史 HTML 已用 `stock_platform/report_catalog.py` 复制归档（原件仍保留）

**Why:** 交易平台报告中心统一浏览全部报告，避免 HTML 分散在各资料目录；MD 作为编辑源保留原位。
**How to apply:** 生成个股深度/产业洞察/专题分析的 HTML 时，直接写入 `stock_platform/报告/分析报告/<类型>/`；MD 仍然写入公司资料对应子目录。
