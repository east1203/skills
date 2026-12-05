---
name: market-pulse-task-fallback
description: 工作台「市场主线复盘」：东财断流兜底 + 主线/ETF/妖股建议与往期建议自动校验（advice_history.json）
metadata: 
  node_type: memory
  type: project
  originSessionId: 0527dff8-3652-4985-8cad-3b28125b8d42
---

2026-11-30 工作台「市场主线复盘」(market_pulse) 点击执行失败。根因两层：
1. `market_pulse.py` 的 `log(m)` 只接受 1 个参数，而多处写 `log("[amt]", e)`；东财 push2his 在本机被 WAF 断流时触发 `TypeError: log() takes 1 positional argument`，任务直接崩溃。
2. 即使修掉，`market_pulse_report.py` 的 `d["amount"]["avg5"]` 为空时也会 TypeError；且东财 `clist`（板块/个股列表）当前从本机直连/系统代理均被断流，报告会缺板块。

**Why:** 东财 push2/push2his/clist 在本机长期有 WAF 断流（见 [[win11-dev-environment-notes]]），不能把这几个接口当作唯一数据源；任务脚本任何兜底日志都不能再抛异常。

**How to apply:**
- `log(*args)` 可变参数；`jget` 使用 `trust_env=False` 的 requests.Session（Windows 系统代理常开，`proxies={http:None}` 未必真正直连）。
- 成交额：东财 push2his 失败 → 读上一份 `latest.json` 的 `amount.series`，用腾讯 `qt.gtimg.cn/q=sh000001,sz399001` 的 f[37]（万元）补当日；再不行保留缓存。
- 行业板块：clist 失败 → 同花顺 `q.10jqka.com.cn/thshy/...` 90 个行业 + `d.10jqka.com.cn/v6/line/bk_{code}/01/last.js` 板块日线；最后一日用当日板块涨幅补齐后算 5/20 日涨幅；板块无总市值 → mcap=None，报告显示“—”，`prep` 不能按 mcap>=200 过滤。
- 概念/个股（2026-12-01 升级，不再沿用旧报告）：clist 失败 → 概念用同花顺 `q.10jqka.com.cn/gn/index/...` 页面内嵌 `gnSection`（约294个，platecode 885xxx）+ `d.10jqka.com.cn/v6/line/bk_{code}` 板块日线算 5/20日涨幅；个股用近15日涨停池候选（按涨停次数/最高板排序，≤60只）+ 新浪/腾讯日K 重建 20日/5日涨幅（≥60个交易日过滤次新），腾讯批量快照补市值；`latest.json` 新增 `data_dates`，报告顶部/口径自动标注各源实际日期。仅当替代源也失败才回落上一份报告。
- 报告 KPI 的成交额/宽度改为动态；`market_pulse_report.py` 与 `market_pulse.py` 已同步到 `stock_platform/` 和 skill scripts 两处。

**2026-12-01 新增建议与跟踪**：`market_pulse.py` 增加 `advice_history.json` 与 `build_advice()`；每次运行：
- 先校验历史 active 建议（按区间中值假设成交，计算最新收益/最大浮盈/最大回撤/相对上证超额；目标1/2、止损触发记录状态；20 个交易日未触发标记超期）。
- 再生成当日建议：主线领涨股（无 lead_code 时用 hot_stocks 按行业关键词补）、对应行业 ETF（半导体512480/传媒512980/通信515880/机器人159530/AI159819/有色512400/军工512660/券商512000/创新药159992/煤炭515220/宽基510300）、妖股（r20≥50 且涨停≥3次、最高≥2板，≤2%仓位）。最多 3 主线 + 2 ETF + 2 妖股；已在当日台账中的同类不再追加。
- 报告新增「操作建议」「往期建议跟踪」两章，KPI 含目标命中率/止损率/平均收益/平均超额；`advice_history.json` 保留最近 500 条。
- ETF K线：新浪并发对 ETF 偶发空数据 → 腾讯 `web.ifzq.gtimg.cn/appstock/app/kline/kline` 兜底（东财 push2his 本机断流），建议 K 线并发降至 3。

**2026-12-01 22:10 再修（本次）：**
- 腾讯批量快照 `f[45]`=总市值（亿元），原代码再 `/1e8` 导致妖股市值显示 0；改为 `f45 || f44`（f44=流通市值，同为亿元）。
- 同日重跑：盘中生成的当日建议若尚无后续交易日验证，按最新收盘刷新 entry/stop/target/thesis/updated_at；已移出候选的建议标记「仅跟踪（不新开仓）」，不再保留盘中旧数值。
- 生成 HTML 前自动校准持仓快照：缺失、当日 15:05 前盘中快照、日期≠trade_date、holdings.json 更新或 quote_ok=false 时，自动执行 `holdings_context.py`。
- 报告新增「数据自检」：latest.json 生成时间、trade_date、各表 data_dates、本期建议最新生成时间、持仓快照时间；建议行逐条显示生成/更新时间。
- 成交额 sources 按实际来源写（东财 push2his / 东财快照+缓存 / 腾讯指数快照+缓存 / 缓存）。
- 散点图板块市值为空（同花顺）时悬浮不再报错，显示「—」。
- 实测 2026-12-01 22:14：7 条建议全部 updated_at=22:14，妖股市值正常（华胜天成 261 亿），持仓快照 22:11，三项数据源均为替代源且已标注。

**2026-12-01 报告全动态化（用户要求“每个信息都要按最新数据生成”）：** `market_pulse_report.py` 已彻底重写动态段落，模板中不再含任何写死日期/点位/板块名/涨跌幅：
- Hero、结论四卡、一句话、指数/轮动副标题、主线拆解、弱势、妖股结构解读、情绪阶段（按涨停家数自动分组：亢奋≥150/活跃≥80/分歧≥40/退潮<40）、转折点（`turns` 动态）、右侧确认清单（上证MA20/成交≥1.8万亿/涨停≥100且炸板<30%/科创50/国证2000，自动计分）、三情景（按确认项与关键位计算概率/区间/操作）、每日情绪阈值、主线/关键位跟踪、持仓影响（主题权重/当日/浮盈/涨跌贡献/主线缺口）、数据来源（`sources`+`data_dates`）全部由 latest.json 生成。
- `market_pulse.py` 的 `detect_turns` 将“炸板率单日跳升≥20且涨停下降”纳入情绪转弱（12-01 已能识别）；`hot_stocks` 过滤上市不足60个交易日。
- 新增 `/marketline` 命令文档 `commands/marketline.md`，SKILL.md 路由/快速参考/Commands 表已登记。平台 server.py 的 market_pulse 描述同步更新。
- 实测 2026-12-01：行业90/概念294/个股29（替代源均为最新），报告 87KB，4张ECharts正常，无JS报错；旧文案（11-27连板/3520/半导体自主可控等）计数为0。

相关：[[buddy-stock-trading-platform]]、[[win11-dev-environment-notes]]、[[trading-ledger-reconcile-rules]]
