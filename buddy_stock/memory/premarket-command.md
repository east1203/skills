---
name: premarket-command
description: （已停用2026-11-24）盘前观察并入 /holdings；overnight JSON 结构仍被持仓指引消费
metadata: 
  node_type: memory
  type: project
  originSessionId: 8881602b-bdfe-40c8-9aa7-f0781a8fe93e
---

# A股盘前观察命令（已停用，2026-11-24 并入 /holdings）

**状态：** `/premarket` 功能已停用，有效信息合并进 `/holdings`（`holdings_guide.py`）报告的「二、盘前外盘、隔夜与公司公告」：外盘速览、开盘情景（高/平/低+缺口+bias）、持仓隔夜影响（费半/纳指/黄金/油/中概→板块）、事件日历、隔夜与事件风险、深度传导（折叠：政策/地缘/美债/美联储/官员/科技领袖/A股映射）。

**文件处置（2026-11-24，用户授权）：** 已删除 `scripts/premarket_report.py` 与 `commands/premarket.md`；保留 `报告/A股盘前观察/`（历史 HTML 归档 + overnight 数据兜底）。平台已停用：server.py 的 TASKS/REPORT_CATEGORIES 去 premarket、index.html 去任务/按钮/一键全套/统计、README 同步；「早间三件套」变「早间两件套」（持仓指引→ETF）。

**隔夜数据仍复用：** `holdings_guide.attach_premarket()` 读取
- 新：`报告/持仓追踪/data/overnight_{date}.json`（优先）
- 旧：`报告/A股盘前观察/overnight/{date}.json`（兜底）
结构：`global_summary`、`global.us/commodities/hk`、`policy[]`、`geopolitics[]`、`calendar[]`、`risks[]`、`deep{summary,treasuries,fed,officials,tech_ceos,asset_impact,a_share_map}`。无 overnight 时脚本用腾讯外盘兜底并提示补数。

关联：[[holdings-guide-command]]、[[postmarket-html-report-command]]、[[buddy-stock-trading-platform]]。
