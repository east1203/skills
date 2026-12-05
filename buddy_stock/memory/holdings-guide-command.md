---
name: holdings-guide-command
description: /holdings 命令 — 早间持仓操作指引 + 晚间行情验证复盘 + 每日索引，输出 ai_agent/stock_platform/报告/持仓追踪/
metadata: 
  node_type: memory
  type: reference
  originSessionId: c9a2bc56-d03b-4fd6-8bd8-83c49cff6ee4
---

`/holdings` 命令（buddy_stock skill）实现"早生成指引 → 晚验证 → 全量索引"闭环（2026-11-10 建）。

- 脚本：`C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\holdings_guide.py`，三模式：`guide` / `verify` / `index`。
- 输出：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\持仓追踪\`
  - `持仓操作指引_YYYY-MM-DD.html`（早间）、`持仓验证复盘_YYYY-MM-DD.html`（晚间）、`index.html`（索引）
  - 机器护栏：`data/guide_YYYY-MM-DD.json`（verify 的唯一输入，**勿删**）、`data/verify_YYYY-MM-DD.json`
  - 持仓清单：`holdings.json`（12 只）
- 关键规则：
  - 减仓触发价 = `min(压力, 现价×1.03)`，封顶 +3% 保证每天可执行（11-10 复盘教训：卖点定在前高→触发率仅 33%）
  - **公司公告/行业政策模块（2026-11-17 新增）**：早间指引必做两项核对——①批量拉持仓近3日公告（减持/增持/回购/定增/中标/业绩/停牌/解禁/诉讼），写 `company_events`；②按持仓行业分组检索当日政策/消息，写 `sector_events`（无重大也须标注）。渲染在指引页「三、盘前外盘、隔夜与公司公告」
  - **事件与短期催化（2026-11-24 新增）**：公告自动分类（收购重组/回购增持/减持/融资发债/管理层变动/业绩预告/新产品技术/解禁/监管风险/分红激励/停复牌）+ 方向·强度·窗口·逻辑（`classify_event`）；渲染「🎯个股短期催化」表 + 重点股⚡标签；非公告事件（新产品发布/管理层/收购/融资）由 Claude 检索写入 `catalysts`。同时**盘前观察已于2026-11-24并入本命令**（原 /premarket 停用），隔夜数据读 `data/overnight_{date}.json`（旧 盘前观察/overnight 兜底）
  - **盘前消息汇总（2026-12-04 新增）**：报告「二、盘前消息汇总」七小节——①盘前热点事件（东财7×24+财联社，政策>宏观>海外>产业，隔夜要闻置顶、个股公告过滤、同主题去重）②公告精选（东财全市场公告近2日：异常波动/停复牌/异动 + 东财数据中心 RPT_SHARE_HOLDER_INCREASE 近3日增减持，按公司+日聚合）③全球市场（新浪 gb/int/hf/DINIW + 腾讯恒指：美股/费半/中概金龙/日经/富时100/黄金/白银/原油/A50/美元指数）④连板梯队+涨停分布（东财 ZT/ZB/DT 池，同花顺 limit_up_pool/open_limit_pool/lower_limit_pool 兜底；行业/板数条形图）⑤机构席位与游资（RPT_BILLBOARD_DAILYDETAILSBUY/SELL；机构专用聚合+营业部净买卖+腾讯补股票名+知名席位俗称）⑥股价新高（东财强势股池 nh=1，含盘中冲高回落，非全市场）⑦人气热榜（东财 emappdata+同花顺 dq hot_list，腾讯补涨跌幅）。全部写入 guide JSON 的 `pm_digest`；**数据日期=最近完成交易日**（上证日K最后日期优先，盘前剔除当日残缺bar；东财池 qdate 若大于请求日则忽略）；`guide --refresh` 重建、不带 refresh 重渲染保留人工修订；质量门新增 pm_digest（热点≥1、涨停池非空）校验
  - 早间跑 `guide --refresh`：更新隔夜外盘/行情，保留 `news/summary_note/risks_extra/company_events/sector_events/catalysts/ov_*/note`
  - 晚间先 `verify --refresh` 再写批注，写完**不带 --refresh** 重渲染；refresh 保留 note/score_override
  - 评分 = 0.30×大盘 + 0.30×分组 + 0.25×触发率 + 0.15×风控
- Windows 下必须用 `py` 或 `C:\software\python3.13\python.exe`（`python` 是空壳，exit 49）。
- 数据源：腾讯行情/K线为主；腾讯K线被 WAF 限流（501页）时自动切东财 `push2his.eastmoney.com` 备用源（A/H/指数均支持）。
- 导航：每页顶部有 日期下拉 + ←前日/后日→ + 当日指引↔当日复盘 互跳 + 📚索引；左侧固定导航列出全部日期（📋指引/🔍复盘、当前高亮、日期筛选，≥1280px 显示）；索引页含最近8日快跳表、月份锚点与按月归档卡片。
- 2026-11-10 演示：11-11 指引（14只：0减仓/7反弹减/7持有）+ 11-10 验证复盘（7.8分，减仓触发3/9，止损0击穿）。

关联：[[postmarket-html-report-command]] [[premarket-command]] [[light-html-report-style]] [[win11-dev-environment-notes]]
