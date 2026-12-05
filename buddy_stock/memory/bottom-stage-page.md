---
name: bottom-stage-page
description: 交易平台「底部推演」页 — 当日数据刷新 + 动态阶段/情景/仓位判断 + 报告 HTML 同步（bottom_stage.py）
metadata:
  node_type: memory
  type: project
  originSessionId: 591ae2e7-b995-4511-a437-169671ce6ad1
---

2026-11-28 在 stock_platform 新增「底部推演」页（v1.13.0），2026-11-30 升级为**当日数据 + 动态判断 + 报告同步刷新**：

- 报告：`stock_platform/报告/底部推演/A股底部路径推演.html`（单一文件；内嵌 seed 每次刷新同步替换，同时浏览器端仍 fetch data.json 二次覆盖）
- 数据：同目录 `data.json`（含 indices/etfs/series/crowd/market/margin/holdings/signals/stage/**narrative**）
- 生成器：`.claude/skills/buddy_stock/scripts/bottom_stage.py`（约 35 秒；新浪日K + 东财当日成交额/涨停 + 腾讯成交额兜底 + 拥挤度 + 东财两融 + 腾讯持仓）
- 平台：nav「底部」→ `#tab-bottom`（iframe + 🔄 刷新数据 → `POST /api/jobs {task:'bottom'}`）；API `GET /api/bottom`（summary 含 stage/stance/headline）；报告类型 `bottom`

**刷新链路（2026-11-30 改造）：**
1. `trade_date` 取上证最后一根 K 线（不再硬编码年份）。
2. 拥挤度 latest.json 日期落后于 trade_date 时，自动跑 `crowding_daily.py --fast`（`--no-crowd-refresh` 可跳过）。
3. 当日快照：全A成交额 + 涨停家数（东财 push2his/push2ex；东财失败用腾讯指数 f37 成交额兜底）；b3/b4 用当日值，b5 若拥挤度滞后则标 stale 且**不计入 auto_total**。
4. `narrative` 动态生成：headline、stance、summary（技术/情绪/杠杆/持仓）、changes（较上次刷新）、levels（MA20/政策底收盘/11-25低点/20日高/MA60）、scenarios（基准/悲观/强势，概率随行情调整）、watch、position、freshness。
5. 报告 HTML 的 `<script id="seed">` 同步写回，报告文件本身也刷新；报告顶部「今日判断」、07 仓位纪律、08 情景路径随 data.json 动态渲染。

**设计要点：** 18 项信号分五类（估值/情绪/资金/技术/外部），7 项自动打分（担保比例<240%、融资占比<2.5%、成交额<1.2万亿、涨停<30、换手分位<20%、未创新低、站上MA60），其余人工维护在 `MANUAL`。阶段：auto_ok≥总数-1 且 d1+d2 → ③；auto_ok≥max(3,55%×总数) → ②；`POLICY_BOTTOM=True` → ①；跌破政策底低点（11/25 3476）→ 报告立场切防御。政策底日期 `POLICY_DATE=2026-11-27`。

⚠️ `报告/分析报告/专题研究/A股底部路径推演_2026-11-28.html` 是初版日期快照，按用户「不删文件」规则保留，**是否删除待用户确认**。

参见 [[buddy-stock-trading-platform]]、[[crowding-report-command]]、[[postmarket-html-report-command]]。
