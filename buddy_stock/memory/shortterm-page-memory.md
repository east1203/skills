---
name: shortterm-page-memory
description: 短线捕捉页：盘后+午间全市场短线选股、情绪闸门、建议股数/买卖点；2026-11-30 新增多次买卖交易账本（成本/浮盈/已实现/T+1）与持仓再建议；脚本 shortterm_pick.py，数据在 报告/短线捕捉/
metadata: 
  node_type: memory
  type: project
  originSessionId: 4048d7e0-8778-40f0-a530-0d2addf848d3
---

2026-11-24 在 [[buddy-stock-trading-platform]]（stock_platform）新增「短线捕捉」页与规则引擎，用户每天盘后输入可用资金点按钮，得到下一个交易日的短线标的与买卖建议；没有合格标的时明确不给建议。所有建议按日存档，用户可回填是否买入/股数/成本/卖出价，系统统计建议表现与实盘盈亏。

**文件与数据**
- 引擎：`C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\shortterm_pick.py`（纯 stdlib+requests，无 pandas）
  - `py shortterm_pick.py --capital 100000 --max-pos 3 --per-max 0.35 [--date YYYY-MM-DD] [--no-gem] [--no-star] [--allow-bse] [--dry-run]`
- 存档：`stock_platform/报告/短线捕捉/data/runs/YYYY-MM-DD.json`（YYYY-MM-DD=筛选所用交易日）、`data/state.json`（runs 索引 + fills + settings；引擎写 runs，服务端合并写 fills/settings，原子写）
- 服务端：`GET /api/shortterm?date=&refresh=1`、`POST /api/shortterm/run`、`POST /api/shortterm/fill`
- 页面：`#tab-shortterm`（导航/手机导航、KPI、筛选卡+控制台、建议卡、执行记录表、建议表现/我的执行、历史回看；60 秒刷新）

**筛选规则（当前版本）**
- 数据源：新浪全市场快照 `Market_Center.getHQNodeData`（node=hs_a，每页 100，约 56 页，6 线程，`r.encoding='gbk'`）、东财 `push2ex` 涨停/炸板/跌停池、新浪 120 日K、腾讯实时标记。东财 `push2 clist` 已被拦截。
- 硬过滤：ST/退市、N/C 新股、停牌、成交额<2亿、换手<2%或>30%、流通市值<30亿或>800亿；北交所默认排除，创业/科创可勾选。
- 情绪闸门 0-100：涨停/跌停/炸板、封板率、昨日涨停晋级率、昨日涨停今日均涨、涨跌家数比、上证/创业板相对 MA20、量能。`<30` 或涨停<15 或双指数破 MA20 → 0 只；30-45 最多 1 只×0.3；45-65 最多 2 只×0.6；≥65 按用户上限×1.0；普跌（涨跌比<0.7）-8 分、炸板>涨停 -5 分。
- 四维打分各 25：趋势（均线多头/MA20 斜率/20日新高/偏离）、量价（量比 1.3-3.5/放量突破/缩量回踩 MA10/收盘位置）、龙头情绪（连板 2-4、板块涨停家数、封单占比、首板时间）、结构（60/20日新高、上方空间、止损可行性、ATR）。≥70 入选（caution 时 75）。
- 组合：最多 3 只、同行业最多 1 只、最多 1 只≥4板；止损=max(买入下沿×0.93, 近5日低点×0.98) 且不低于下沿×0.90；目标 1.5R/2.5R；持有 1-2 日（龙头/情绪）或 3-5 日（趋势/量价）；建议股数=floor(预算/买入中值/100)*100，总成本≤资金。
- 绩效：建议表现=建议日收盘→最新价（未扣费用，只统计 trade_date≤今天）；实盘盈亏=(卖出价或最新价−成本)×股数，胜率按已卖出笔数。

**实测**：2026-11-24 涨停 55/炸板 68/跌停 0、涨跌比 0.56、双指数破 MA20 → 情绪 37.8 偏弱，仅 1 只 301413 安培龙（2 连板、通用设备涨停 5 家、78 分），100 股/9,016 元/9%；资金 1000 元时正确 no_pick。页面/API/job/回填/已实现与浮动盈亏均已验证。

**2026-11-30 交易记账 + 持仓再建议（schema 3）**：
- 新增 `state.trades[]`：多次买入/加仓/卖出流水（code/name/side/date/price/shares/fee/note/origin/fill_key）；`_st_positions_raw` 用移动加权成本还原持仓、可卖股数与已实现盈亏。
- 旧 `fills` 自动迁移为 trades（`migrated_fills` 标记，fill_key 去重）；旧「执行记录」保存时同步重建该 fill 的买卖流水，手工加仓不受影响。
- 新 API：`POST /api/shortterm/trade`（买/卖，卖出校验持仓与 T+1：当日买入不可卖）、`POST /api/shortterm/trade/delete`。
- `build_shortterm` 新增 `positions/position_summary/trades`；每次刷新对每只持仓按最新价 + 最近一次建议的 stop/target + 均线（无建议时取60日K MA5/10/20）输出 `advice`：止损/清仓、达目标1减半/目标2清仓、跌破MA20减仓、回踩MA5或建议区间可加仓、超持有周期逢高减、T+1 可卖日。
- 页面新增「短线持仓 · 交易记账」卡（记一笔/加仓/卖出预填/交易明细删除）+ 顶部「持仓建议」卡；刷新按钮同时重算持仓建议。无 run 时也返回持仓与建议。
- 关键文件：`server.py`（state schema 3 / st_positions_payload / add_shortterm_trade）、`index.html`（stTradeCard / renderStPositions / renderStSell）。

**2026-11-25 v1.11 午间模式 + 卖出提醒**：
- 页面两个按钮：`盘后筛选`（15:05 后，给下一交易日）与 `午间筛选`（交易日 11:30–14:30，给当日下午开盘买入）。引擎 `--session midday`：半日成交额/换手/量能 ×2 折算；排除已封死涨停（午后买不到）；买入区间参考上午均价线（amount/volume）与收盘价，13:00–14:30 分批买、开盘涨超 +3% 放弃；持有 1 日，T+1 次日冲高卖出；情绪闸门阈值按半日下调（block<22 或涨停<10；caution<36；normal<55）。时间窗口外引擎直接拒绝并写 data_error。
- 数据模型升级：run_id=`YYYY-MM-DD`（盘后）或 `YYYY-MM-DD-midday`（午间）；run 文件同名；state.runs/fills 增加 `run_id/session`，旧数据自动按 close 归一；回填按 `run_id+code` 唯一。同日可同时存在盘后与午间两套建议。
- 卖出提醒：服务端按实时价对照止损/目标，输出 `sell_action/urgency/sellable_date`（T+1 = 买入日下一交易日），页面「卖出提醒」卡按危险程度排序；危险=跌破止损，warn=大跌/无行情，good=达目标1/2，ok=持有或未到可卖日。
- 默认页面选最新建议；若最新一条是 data_error，会自动回退展示上一份有效建议（失败记录仍在历史里）。
- 坑：`POST /api/shortterm/run` 的子进程会写真实数据目录（测试服务即使 patch 了内存路径，job 子进程仍写默认路径）——测试引擎务必用 `--dry-run` 或 temp 内进程 patch；午间默认选股偏趋势/量价，封死连板被排除是刻意设计。

**坑**：服务端 `/api/shortterm` 有 15 秒缓存，回填或重跑后需失效（服务端已做）；历史回填必须按 `run_id+code` 配对（旧记录按 run_date）；curl 传中文 JSON 在 Windows Git Bash 会因编码解析失败，浏览器正常；规则引擎不预测消息面，突发利空需人工复核；T+1/节假日以交易所为准（当前只跳过周末）。

**2026-11-25 30 日回测**：新增 `shortterm_backtest.py`（同目录），复用 shortterm_pick 的 base_filter/cheap_score/score_stock/compute_sentiment/build_plan。因东财涨停池仅保留约 15 个交易日、历史全市场快照不可回溯，改为**用 4,095 只 A 股日K重建**每日涨停/炸板/跌停、连板数、成交额/换手/流通市值与涨跌家数（封单强度用“收盘接近最高价”代理；**板块强度未纳入**，龙头战法的板块加分缺失、方法归因偏向趋势）。交易：盘后信号→次日开盘在买入区间成交（高开破上沿/低开破下沿放弃）、T+1、止损/目标按高低点判定（同日按止损优先）、到期收盘卖、佣金万2.5+印花万5。结果（2026-10-14~11-24，10 万起始）：**期末 86,259（-13.74%）**，上证 -5.81%，超额 -7.93%，最大回撤 15.1%，11 笔（趋势 9/情绪 2），胜率 27.3%，盈亏比 0.28（均盈 +10.1%/均亏 -8.5%），止损 5 次、到期 5、目标 1；情绪冰点/退潮 11 天、无信号 12 天。日K缓存 `data/backtest_bars_full.json`，结果 `data/backtest_30d.json`，报告 `报告/分析报告/专题研究/短线捕捉策略30日回测_2026-11-24.html`。结论：该窗口为持续下跌+情绪冰点，闸门虽避免多数交易日出手，但趋势类信号在下跌中反复止损，跑输指数；样本短、板块缺失，仅作研究参考。

**How to apply:** 用户要求调整短线选股方法/阈值/仓位时，优先改 `shortterm_pick.py` 的 gate/score 规则与页面说明；不要改 `buddy_stock/SKILL.md` 前缀（缓存原因）；保留 `报告/短线捕捉/` 历史数据，除非用户明确同意删除。相关：[[buddy-stock-trading-platform]]、[[prompt-caching-optimization]]。
