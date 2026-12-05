# /holdings — 持仓操作指引（含盘前消息汇总/外盘/事件/传导）+ 晚间验证复盘（单页常驻 + 每日日志）

一条命令覆盖"早间出指引（含盘前观察要点）→ 晚间验指引 → 每日记录沉淀到投资日志"的闭环。指引与复盘各只有一份常驻 HTML（原地更新），历史内容见 `投资日志.md` 与日志总览 `index.html`。

> 原 `/premarket` 盘前观察已停用并合并至此：报告「三、盘前外盘、隔夜与公司公告」含**外盘速览、开盘情景（高开/平开/低开概率+bias）、持仓隔夜影响（费半/纳指/黄金/油/中概→板块）、事件日历、隔夜与事件风险、深度传导（美债/美联储/官员/科技领袖/地缘政策/A股映射）**。
>
> **2026-12-04 新增「二、盘前消息汇总」**：盘前热点事件 / 公告精选（异常·停复牌·增减持·异动）/ 全球市场 / 连板梯队与涨停分布图 / 机构席位与游资动向 / 股价新高 / 人气热榜，数据由脚本自动抓取并写入 `pm_digest`。

## 用法

```
/holdings                 # 自动判断：开盘前→生成今日操作指引；收盘后→验证今日指引
/holdings guide [日期]     # 强制生成早间操作指引（默认：今天开盘前 / 收盘后取下一交易日）
/holdings verify [日期]    # 强制生成收盘后验证复盘（默认：今天收盘后 / 取最近交易日）
/holdings index           # 只重建索引页
```

- 早间建议运行时间：**08:30–09:15**（隔夜信息落地、A股未开盘，价格=昨收）。
- 晚间建议运行时间：**15:05 之后**（A股已收盘，验证数据完整）。
- 所有日期为交易日；周末自动跳到最近工作日，法定节假日请手动指定日期。

## 输出位置（单页常驻）

`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\持仓追踪\`

```
持仓追踪/
├── index.html                       # 📓 投资日志总览（每日指引动作/验证评分/复盘，历史都在这）
├── 投资日志.md                       # 每日记录滚动 Markdown（复盘素材）
├── holdings.json                    # 持仓清单（以文件为准，可手工增删）
├── 持仓操作指引.html                 # ★ 早间常驻页（每次原地更新）
├── 持仓验证复盘.html                 # ★ 晚间常驻页（每次原地更新）
├── journal/YYYY-MM-DD.json          # 每日日志（指引动作/重点股/盘前要点 + 验证评分/改进）
├── data/
│   ├── guide_YYYY-MM-DD.json        # 早间护栏（verify 的输入，勿删）
│   ├── overnight_YYYY-MM-DD.json    # 盘前深度数据（外盘/政策/地缘/事件/风险/deep；Claude 写入）
│   └── verify_YYYY-MM-DD.json       # 晚间验证结果与评分
└── 持仓操作指引_YYYY-MM-DD.html / 持仓验证复盘_YYYY-MM-DD.html  # 历史遗留旧版（不再新增/维护）
```

> **不再生成每日 HTML**：指引与复盘各只有一份常驻页；历史只保留 `journal/`、`投资日志.md` 和 `data/*.json`。页面右下角「🔄 刷新」→ 平台任务 API（`holdings_guide` / `holdings_verify`，带当天日期与 refresh）→ 完成后自动刷新页面。

每份常驻页右上角有**日期下拉 + ←前日/后日→ + 操作指引页↔验证复盘页 + 📚日志**（日期下拉/前后日跳到 `index.html#d-YYYY-MM-DD` 对应日志卡）；宽屏（≥1280px）左侧固定导航按日期列出每天的 📋指引 / 🔍复盘 标记，支持输入日期筛选。

## 脚本

```bash
py "C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\holdings_guide.py" guide  [YYYY-MM-DD] [--refresh]
py "C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\holdings_guide.py" verify [YYYY-MM-DD] [--refresh]
py "C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\holdings_guide.py" index
```

> ⚠️ 本机 `python` 是 WindowsApps 空壳（exit 49）。用 `py`，或全路径 `C:\software\python3.13\python.exe`。
> 数据源：腾讯行情/K线为主；腾讯K线被 WAF 限流时自动切换东财备用源（A股/港股/指数均支持）。

脚本自动完成：腾讯行情/K线 → MA/RSI/KDJ/MACD/BOLL → 支撑/压力/止损 → 规则化动作（减仓/反弹减/持有/观察）→ 常驻 HTML（含公司公告表与行业政策表）→ 日志（journal + 投资日志.md）→ 日志总览 index.html。**已存在当日 JSON 时默认只重渲染，不会覆盖人工修改；`--refresh` 才重新拉数据（会保留 ov_*/note/news/company_events/sector_events 等人工字段）。**

> 每次运行 `guide` / `verify` / `index` 都会调用 `journal_rebuild_all()`：从 `data/guide_*.json` 与 `verify_*.json` 自动回填历史日志并重写 `投资日志.md`，无需单独操作。

## 事件与短期催化（新增）

报告「二、盘前外盘、隔夜与公司公告」内新增：
- **公司公告与消息**：近 3 个交易日巨潮实质公告，自动按事件类型分类并标注 **方向/强度**。
- **🎯 个股短期催化**：每只持仓取最强事件，给出 方向·强度·时间窗口·催化逻辑。
- 重点个股卡片追加「⚡催化」标签。

事件类型与评级（脚本 `classify_event` 内置）：

| 类型 | 方向 | 强度 | 窗口 |
|---|---|---|---|
| 收购重组 | 偏利好 | 强 | 1-3日 |
| 回购增持 | 偏利好 | 中 | 1-2周 |
| 减持 | 利空 | 中 | 1-2周 |
| 融资发债 | 偏利空 | 弱-中 | 1-2周 |
| 管理层变动 | 偏利空 | 中 | 1-2周 |
| 业绩预告 | 分向（预增利好/预减利空） | 强 | 1-3日 |
| 新产品技术/中标订单 | 偏利好 | 中-强 | 1-3日 |
| 解禁 | 偏利空 | 中 | 1-2周 |
| 监管风险 | 利空 | 强 | 1-3日 |
| 分红激励 | 偏利好 | 弱-中 | 当日-1周 |

**非公告事件**（新产品发布、管理层变动、收购传闻、融资计划等）由 Claude 检索后写入 `data/guide_YYYY-MM-DD.json` 的 **`catalysts`** 字段：
`[{"name":"公司名","code":"代码","kind":"消息","text":"事件","date":"YYYY-MM-DD","source":"来源","category":"新产品技术","dir":"偏利好","strength":"中-强","window":"1-3日","logic":"..."}]`
（category/dir/strength/window/logic 可省略，脚本按标题自动分类；`company_events` 亦可带这些字段。）

## 盘前消息汇总（2026-12-04 新增）

报告「二、盘前消息汇总」由脚本自动写入 `data/guide_YYYY-MM-DD.json` 的 **`pm_digest`**，`guide --refresh` 时重建；不带 `--refresh` 重渲染时保留（可人工修订）。**盘前数据日期 = 最近已完成交易日**（优先上证日K最后日期；东财涨停池不可用时自动改走同花顺涨停池/炸板池/跌停池）。

| # | 小节 | 自动数据源 | 关键字段 |
|---|------|-----------|---------|
| 1 | 盘前热点事件 | 东财7×24 + 财联社电报（政策>宏观>海外>产业，隔夜要闻置顶，过滤个股公告） | `hot_events[{tag,text,source,url,time}]` |
| 2 | 公告精选 | 东财全市场公告（近2日，异常波动/停复牌/异动 标题筛选）+ 东财数据中心股东增减持（近3日） | `announcements{abnormal,halt,unusual,holder}` |
| 3 | 全球市场 | 新浪（美股/费半/中概金龙/日经/富时100/黄金/白银/原油/A50/美元指数）+ 腾讯恒指 | `global[{group,name,price,pct}]` |
| 4 | 连板梯队与涨停分布 | 东财涨停/炸板/跌停池（同花顺兜底），按板数梯队 + 行业/板数分布条形图 | `ladder{tiers,dist_ind,dist_lb,n_zt,n_zb,n_dt,zb_rate,max_lb}` |
| 5 | 机构席位与游资 | 东财龙虎榜买卖席位明细（`机构专用`聚合 + 营业部净买卖，知名席位标俗称） | `lhb{inst_buy,inst_sell,seat_buy,seat_sell,stock_buy}` |
| 6 | 股价新高 | 东财强势股池 `nh=1`（近60日有涨停且当日标记新高，含盘中冲高回落） | `new_highs{date,n,rows}` |
| 7 | 人气热榜 | 东财人气榜 + 同花顺热榜（补实时涨跌幅，标注持仓是否上榜） | `hot_rank{em,ths,holdings_hits}` |

Claude 复核要点（可改 JSON 后重渲染）：
- `hot_events`：补/换隔夜最重要 3–5 条（接口只回传近期快讯）；删掉与持仓无关的噪声。
- `ladder`/`lhb`：确认数据日期为最近交易日；接口限流时显示同花顺兜底标记，如仍缺可在 JSON 手写。
- `announcements`：异常/停复牌/异动如缺，可用 WebSearch 补标题与链接；增减持保留结构化数值。

## 执行流程（Claude 必做）

### A. 早间指引（guide）

1. **运行脚本**：`py ... holdings_guide.py guide --refresh`（today 自动判断；用户给了日期则带上）。早间一律带 `--refresh`：重新拉取行情与隔夜外盘，同时保留已有的 `news/summary_note/risks_extra/ov_*/note` 人工字段。
2. **读取** `data/guide_YYYY-MM-DD.json`，掌握逐股动作、支撑/压力/止损、超买/弱势名单，以及 **`pm_digest`**（盘前消息汇总，含市场数据日期/涨停梯队/龙虎榜/新高/热榜）。
3. **WebSearch ≤4 并行、分 1–2 批**检索：
   - `隔夜美股 纳指 费半 美债 美元 原油 黄金 A50`（核对脚本 overnight，补费半/A50）
   - `今日 政策 会议 经济数据 事件日历 财报`
   - 关键商品：`碳酸锂期货 / 原油 / 铜价`（与持仓相关时）

   **隔夜深度数据（推荐写入）**：将检索结果写入 `data/overnight_YYYY-MM-DD.json`，供报告「盘前外盘/深度传导」渲染（无则脚本用腾讯外盘兜底）。字段：
   `global_summary`(一段话)、`global.us{dow,sp500,nasdaq,sox,china_dragon}`、`global.commodities{gold,brent}`、`global.hk{hsi}`；
   `policy[]`、`geopolitics[]`、`calendar[{date,event,importance,market_effect}]`、`risks[]`；
   `deep{summary,treasuries,a_share_map[{sector,direction,logic,key_stocks}]}`。旧路径 `报告/A股盘前观察/overnight/{date}.json` 仍兼容（新路径优先）。
4. **公司公告核对（必做）**：用一个脚本批量拉取全部持仓近 3 个交易日公告（data-implementations §announcements，东财/巨潮），只保留实质事项：减持/增持/回购、定增/可转债、中标/大单、业绩预告/快报、停牌复牌、解禁、诉讼/监管处罚、股东会决议。再对减仓/反弹减名单 WebSearch 补非公告类重要消息，并注明"未经公告"。
4b. **事件驱动检索（新增，必做）**：逐只检索 新产品/新技术/量产、融资/定增/可转债、回购/增持/减持、管理层变动、收购/重组；非公告类写入 `catalysts`，确认 `company_events` 分类正确（方向/强度/窗口/逻辑），并点出短期催化最强的 3–5 只。
5. **行业政策与消息核对（必做）**：按持仓行业分组（石化化工、高端制造、汽车零部件、智能硬件、算力服务器、工业软件、半导体、光模块/CPO、检测服务）逐个检索当日政策/行业数据/龙头动态；每行业至少 1 条，无重大事项必须写"无重大政策/消息"，不得省略。
6. **编辑 `data/guide_YYYY-MM-DD.json`**（只写以下字段，不改 `action/exec/support...` 等机器字段）：
   - `news`: `[{"tag":"政策|外盘|商品","text":"..."}]`（3–8 条，注明来源，不编造）
   - `company_events`: `[{"name":"公司名","code":"代码","kind":"公告|消息","text":"...","date":"YYYY-MM-DD","source":"巨潮/公司公告/媒体"}]`（当日有公告的公司全部覆盖；无公告的公司不写）
   - `sector_events`: `[{"sector":"行业","text":"...","date":"YYYY-MM-DD","source":"..."}]`（覆盖全部持仓行业，无重大写"无重大政策/消息"）
   - `summary_note`: 总基调定性补充（≤120 字）
   - `risks_extra`: 事件/个股风险补充（字符串数组）
   - `pm_digest`: 复核/补写盘前消息（热点事件、公告精选、梯队、龙虎榜）；结构见上一节，`--refresh` 会重建、不带刷新则保留
   - 逐股调整：`ov_action`（如把 trim 改 reduce）、`ov_exec`（自定义触发价/动作）、`note`（理由/事件）
7. **重渲染**：再次运行 `py ... guide YYYY-MM-DD`（不带 --refresh，保留修改）。「二、隔夜、公司公告与行业消息」中的公司公告表与行业政策表由脚本自动渲染。
8. **打开** `持仓追踪/持仓操作指引.html`（常驻页；日志总览为 `index.html`；Windows: `cmd //c start "" "路径"`），汇报：动作分布、重点减仓/低吸名单、当日公司公告、行业政策与当日事件；**并汇报盘前消息要点**（热点前 3 条、涨停/最高板、龙虎榜机构与游资净买前列、新高数、人气榜前排/持仓上榜）。
9. **页内刷新**：右下角「🔄 刷新」→ 本地平台 `POST /api/jobs {task:"holdings_guide", date:"", refresh:true}`（date 留空=按当前时段自动取今日/下一交易日；盘中会弹确认）→ 轮询任务 → 自动 reload（需先启动 `stock_platform\start.bat`）。

### B. 晚间验证（verify）

1. **运行脚本**：`py ... holdings_guide.py verify --refresh`（默认今天；须存在同日 `data/guide_YYYY-MM-DD.json`，否则先补跑早间）。先刷数据、后写批注；写完批注再跑一次（不带 --refresh）只重渲染。
2. **读取** `data/verify_YYYY-MM-DD.json`：触发情况、逐股结论、分组均值、评分卡。
3. 若有个股异常波动（|涨跌|>3%）或触发关键位，**WebSearch 查原因**（≤3 个），写入对应个股 `note`。
4. **编辑 JSON**（可选）：
   - `summary_note`：复盘定性结论
   - `improvements_extra`：改进建议补充
   - 逐股 `note`
   - `score_override`：人工修正总分（仅在评分卡明显失真时）
5. **重渲染**：再次运行 `py ... verify YYYY-MM-DD`。
6. **汇报**：评分、减仓触发率、止损击穿、最大偏差与改进项；打开常驻复盘页（`持仓验证复盘.html`）与日志总览。

## 判定口径（脚本内置，供解释）

| 维度 | 规则 |
|---|---|
| 动作 | 空头排列+20日≤-12%→减仓；超买(RSI≥70或J≥90)/MA60下方且20日≤-8%→反弹减；MA20±1%震荡或站上MA20且20日>0→持有；其余观察 |
| 支撑 | 现价下方最近的 MA20/MA60/20日低点/BOLL下轨 |
| 压力 | 现价上方最近的 MA20/MA60/20日高点/BOLL上轨 |
| 止损 | 支撑 × 0.985 |
| 减仓触发价 | `min(压力, 现价×1.03)`——封顶 +3%，保证每日可执行（避免卖点定在前高） |
| 验证结论 | 减仓：最高价是否触及触发价、且触发价是否高于收盘；持有：收盘是否跌破支撑 |
| 评分 | 0.30×大盘 + 0.30×分组方向 + 0.25×触发率 + 0.15×风控，满分 10 |

## 纪律

1. **不编造新闻/公告**；检索不到就留空，宁缺毋滥。
2. 脚本的 `action` 是技术面基线，人工调整必须给出理由（写 `note`）。
3. 未提供持仓成本，报告不计算浮盈与仓位；不构成投资建议。
4. **不要删除 `data/guide_*.json`**：它是晚间验证的唯一依据。
5. 历史日期补验：先补 `guide_YYYY-MM-DD.json`（可从当日盘前 HTML 导入护栏），再 `verify 该日期`。

## 质量检查

- [ ] 指引：holdings.json 内全部持仓齐全、动作分布与支撑/压力/止损均非空
- [ ] 指引：`news` ≥3 条且注明来源；超买/弱势名单与表格一致
- [ ] 指引：`company_events` 覆盖当日有公告的公司；`sector_events` 覆盖全部持仓行业（无重大须标注）
- [ ] 指引：`pm_digest` 七小节齐全——热点事件≥5条、公告精选4类、全球市场分组、连板梯队+涨停分布、机构/游资龙虎榜、股价新高、人气热榜；数据日期=最近交易日
- [ ] 指引：盘前板块齐全——外盘速览/开盘情景/持仓隔夜影响/事件日历/深度传导（有 overnight 时）；无 overnight 须显示补数提示
- [ ] 事件催化：`company_events` 自动分类覆盖近3日公告；重要新产品/管理层/收购/融资事件已写入 `catalysts` 且给出方向/强度/窗口；个股催化表与重点股⚡标签一致
- [ ] 验证：减仓触发数/止损击穿数与逐股表一致；评分四维齐全
- [ ] 日志：`journal/YYYY-MM-DD.json` 与 `投资日志.md` 已更新；当日指引动作/重点股/盘前要点齐全，昨日验证评分与改进已回填
- [ ] 索引页为「投资日志总览」：每日动作与评分卡可锚点跳转；最新指引/复盘按钮指向常驻页
- [ ] 常驻页：`持仓操作指引.html` / `持仓验证复盘.html` 已被原地更新，未新增 `*_YYYY-MM-DD.html`
- [ ] 页内「🔄 刷新」形态正确（meta task=holdings_guide / holdings_verify，日期=当日）
- [ ] 所有页面右上角日期下拉/日志导航可用，夜间模式可切换
