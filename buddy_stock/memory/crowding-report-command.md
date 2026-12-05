---
name: crowding-report-command
description: /crowding A股交易拥挤度日报（可逐日更新）命令、指标口径与可用的数据端点
metadata: 
  node_type: memory
  type: project
  originSessionId: 8881602b-bdfe-40c8-9aa7-f0781a8fe93e
---

`/crowding [日期|index]` → 执行 `skills/buddy_stock/scripts/crowding_daily.py`，输出到 `ai_agent/stock_platform/报告/A股拥挤度/`（`index.html` + `拥挤度日报_YYYY-MM-DD.html` 近40日可点开 + `data/crowding_cache.json`）。首次回补 60日情绪/15日两融，之后每日增量（约20-40s）。

**指标**：核心=全A换手率/成交额相对自身近3年分位（默认窗口750交易日）；综合0-100 = 换手22%+成交额12%+量能活跃8%+小盘15%(中证1000)+成长科技14%(科创50+创业板)+板块集中11%(中证800十行业)+情绪10%(涨停/连板/炸板)+杠杆8%(两融)，缺失项自动重分配。分档≥82过热/68拥挤/55偏热/42中性/28偏冷。

**Why**：用户要一个可逐日刷新的全市场拥挤度看板，需稳定数据源+缓存增量。

**How to apply**：每日收盘后跑 `py scripts/crowding_daily.py`；两融 T+1 发布，最新日常为空属正常。

**数据端点（本机代理环境实测，2026-11）**：
- ✅ 腾讯 `web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param=sh000985,day,,,800,qfq`：日K 11字段，`row[7]`=换手率%、`row[8]`=成交额(万元，/1e4=亿元)，约800根(~3.2年)。指数符号 000xxx→sh、399xxx→sz；中证2000(932000)/H30184 腾讯无数据，改用中证1000/科创50。
- ✅ 东方财富涨停池 `push2ex.eastmoney.com/getTopicZTPool` 与炸板池 `getTopicZBPool`（可按 date=YYYYMMDD 回补）。
- ✅ 东方财富两融 `datacenter-web.eastmoney.com` 报表 `RPTA_WEB_RZRQ_GGMX`（按日过滤，pageSize 上限500，需分页聚合~4490只）。⚠️盘后/T+1 常只发布约一半（n≈2373，两融额被腰斩），必须校验 n≥3500，否则跳过该日（脚本已内置 `MARGIN_MIN_STOCKS`）。
- ⚠️ `ulist.np/get` 可拿实时市值/换手，但本机代理**间歇性 ProxyError**，仅作可选。
- ❌ 中证指数官网 CSIndex `index-perf` 已返回 403 WAF challenge（探测过多被限）；eastmoney `push2his` kline 与 `clist/get` 被代理/ WAF 拦截（ProxyError）。故一律避开，见 [[kline-data-sources]]、[[buddy-stock-unified-entry]]。
- 🆕 **TOP5%成交拥挤度**：新浪全A分页 `Market_Center.getHQNodeData(node=hs_a,sort=amount)` 取全A今日成交额（精确，约55页/5575只）；腾讯个股 `newfqkline` 第8列=成交额(万元→亿)可取逐股历史，用“当前成交额前400”样本回溯近似；东财 clist 仍被代理拦截。脚本 `scripts/top5_crowding.py`（`--days 45 --sample 400 --today-only`），缓存 `报告/A股拥挤度/data/top5_cache.json`；日报画双轴(TOP5%占比% vs 上证)。今日2026-11-24：前5%=279/5575只、占比47.6%。近2年(约500交易日,2024-11~2026-11)：区间≈19–57%、均值≈34%，7月峰值57%后回落至47.6%（仍偏高）；报告自动标注峰/谷(▲/▼)并叠加上证双轴；**图表为ECharts交互版(dataZoom可拖动平移/滚轮缩放/底部滑块，默认近约1年)，assets/echarts.min.js本地离线(1MB)，失败回退静态SVG**。历史为样本近似、绝对水平可能偏低，看趋势/拐点更可靠。
