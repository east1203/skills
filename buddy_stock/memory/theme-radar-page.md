---
name: theme-radar-page
description: stock_platform v1.15.0 题材雷达页：6个预置题材+独立子页（背景/细分赛道/催化/风险/持仓影响/等权指数走势/个股技术面/情绪温度/规则建议）；刷新全部或单题材、扫描同花顺294概念生成候选、一键建草稿、AI深研回写；数据在 报告/题材/，脚本 theme_tracker.py
metadata:
  node_type: memory
  type: project
---

2026-12-03 完成 stock_platform v1.15.0「题材雷达」页（[[buddy-stock-trading-platform]]）。入口：左侧导航「题材」，路由 `#themes` / `#themes/<id>`；浅色/深色与移动端均已适配。截图在 `stock_platform/previews/`（theme_* / final_* / prod_*）。

## 预置题材（6 个，`报告/题材/themes/*.json`）

`sort` 控制列表顺序：10 半导体设备与材料（光刻机/光刻胶/电子特气）、20 AI算力与光通信（光模块/CPO/服务器）、30 端侧AI与智能硬件（AI手机/眼镜/SoC/持仓海康小米等）、40 人形机器人（执行器/减速器/丝杠；持仓中鼎均胜）、50 军工与船舶（珠海航展/十五五；持仓中国船舶）、60 商业航天与卫星互联网（卫星制造/运营/太空算力；无持仓）。每页含 background（summary/drivers/chain/timeline/sources）、segments、stocks（role 核心/弹性/主题/龙头；kind stock/etf/hk）、etfs、concepts（同花顺 platecode+cid）、catalysts、risks、playbook。**港股（01810）kind=hk，仅实时价，不进入等权指数**；ETF 可进技术表但也不进等权指数。2026-12-03 页面又动态新增第 7 个 **华为昇腾（t_886058）**：AI 深研后 12 只股票+3 只 ETF（588200/159819/512760）、4 条赛道；因无 `sort` 字段排在 6 个预置之后。同日新增 **特种化工（specialty_chemicals，sort=15）**：中国特种化工集团 12/2 获批组建，16 只股票+3 只 ETF（159870/516020/159133），6 赛道（含能/民爆、特种气体/电子化学品、军民两用、有机硅、氟化工、吸附分离）；关联持仓纳微科技。用户另自行加入 华为昇腾、民爆、量子科技、电子身份证草稿等，页面题材数以 API 为准。

## 数据与脚本

- `报告/题材/data/live.json`：每题材等权成分指数 120 日序列、上证基准、可选 THS 板块线；r1/5/10/20/60、rs20、MA5/10/20/60、pos20/60、vol20；个股技术面（RSI14/MACD/量比/ATR/距MA/20日高低/阶段/建议）；情绪分（广度/涨停动能/放量/动量 × 市场系数）；阶段（主升加速/主升趋势/新启动/启动后分歧/反弹后分歧/筑底反弹/高位震荡/见顶回落/弱势调整）；规则建议（stance/仓位上限/买入区/止损/目标/失效条件/watch）；持仓交集。
- `data/candidates.json`：扫描候选（同花顺概念+涨停池+市场主线），含 5/20日、广度、净流入、成分前10、龙头（涨幅/连板识别，低置信度）、why。
- `data/kline_cache.json`：按 symbol 缓存日K（stocks+boards+ths_snapshot/ths_details），140→100 根压缩；文件约 3.8MB。
- `~/.claude/skills/buddy_stock/scripts/theme_tracker.py`（仅 requests+标准库）：`--all` / `--theme <id>` / `--scan` / `--validate <path>` / `--dry-run` / `--no-cache`；`data/.lock`（msvcrt）防并发。修复过两个坑：①腾讯行情 f[6] 成交量单位是**股**（不是手），若 ×100 会让量比虚高约 100 倍；②函数内 `s=max(stops)` 曾遮蔽参数 `s` 导致 `float.get` 报错。
- 服务端：`/api/themes`、`/api/themes/detail?id=`、`POST refresh/scan/create/ai`；refresh+scan 共用 resource `theme`，AI 用 `theme_ai`；AI 前备份到 `data/backup/<id>_latest.json`，refresh 时校验失败自动恢复；无删除接口（遵守 [[feedback-no-delete-without-approval]]）。版本 `1.15.0`，start.bat/README/品牌同步。

## 数据源坑（实测）

- 新浪日K：A股/ETF 可用，港股返回 null；腾讯 f[6] 股数、f[37] 成交额(万)、f[45] 总市值(亿)。
- 同花顺概念：`gn/index/.../page/1` 一次返回 294 个（page2-5 重复），频繁请求会 401；仅拉 page1、60 秒缓存、401 用缓存；概念板块日K `d.10jqka.com.cn/v6/line/bk_<platecode>/01/last.js`；成分股 `gn/detail/code/<cid>/` 仅前 10 只（cid 来自 gnSection，不是 platecode）。
- 东财 clist/push2 在本机被代理拦截；涨停池 `push2ex getTopicZTPool` 可用（字段 c/n/zdp/lbc/hybk/zttj）；东财概念无字段，题材内涨停按成分股反向归集。
- 等权指数用成分股**日收益率加权平均**（缺失记 0、停牌不计权），不是收盘价平均；港股/ETF/ST/北交所剔除。

## 规则摘要

- 阶段：见顶回落 r20>15+pos60<40+破MA20；高位震荡 r20>10+pos60≥60+r5<-3；主升加速 rs20>3+双均线上+pos60≥70+量比≥1.1；主升趋势 rs20>0+双均线上；新启动 rs20>2+(r20-r5)<3+MA20上（heat<35 改为启动后分歧）；筑底反弹 MA20上/MA60下+r20≤0；反弹后分歧 双均线上+r5>5+rs20≤0+heat<40；其余弱势调整。
- 情绪：广度25+涨停动能25+放量25+动量25，再乘全市场涨停分档系数 0.86–1.0；≥80 过热/65 高温/45 活跃/30 低温/<30 冰点。
- 建议：主升加速30%/主升趋势25%/新启动20%/筑底15%/分歧10%/弱势5%/见顶0；买入区按 MA10/MA20/突破位，止损在买区下方（MA20*0.97/lo10，过远则买区*0.95），目标按 ATR 1.5/2.5 倍；持仓股在跌破 MA60/浮亏>10% 时不建议加仓，主题弱势时优先“持有观察”而非一刀切减仓。
- 扫描：动量40（294概念分位）+广度/放量15+启动15+题材内涨停15+主线加成10；排除元概念/ST/次新/已跟踪；top12；候选龙头低置信度需 AI 深研。

## 验证与现状（2026-12-03）

- 全量刷新约 5 秒（缓存）、单题材 2 秒；扫描约 2–18 秒（缓存/冷启动）；API refresh/scan/create 校验、409 互斥、HK/ST 过滤均已测。**AI 深研已完整跑通**：commercial_space 约 140s 写回，JSON 校验通过，刷新后新增 688375 国博电子/159218 卫星ETF 正常展示；失败/超时仍可回滚备份。
- 个股/ETF 行点击弹出「90日走势 + MA20 + 关键位」modal（`themeStockModal`；`stock_metrics` 输出 `series`，live.json 约 863KB/7题材）；ETF 与港股均可用（港股无K提示）。
- 页面已动态加入第 7 个题材 **华为昇腾（t_886058）**：AI 深研后 12 只股票+3 只 ETF、4 条赛道；live 已刷新，主升加速/情绪91/5日+43.4%、20日+31.9%；该题材无 `sort`，列表排最后。
- 2026-12-03 新增 **特种化工（specialty_chemicals）**：16 股+3 ETF，live 为筑底反弹/情绪64/5日+18.1%、20日-2.3%，关联持仓纳微科技（-1.25%，持有观察）；sort=15 排在半导体设备之后。个股超买规则已加：RSI≥78 且 5日≥12% 的强势主升给出「持有/止盈（不追）」，江南化工（RSI 81.5）已按此显示。
- 6 个预置题材当前阶段：半导体设备主升趋势/热49；AI算力启动后分歧/23；端侧AI反弹后分歧/24；人形机器人反弹后分歧/25；军工船舶筑底反弹/41；商业航天筑底反弹/36；关联持仓市值约187万（占持仓80.8%，持仓文件当时27只）。
- 生产服务已从 v1.14.0 重启为 v1.15.0（8787）；旧实例 PID 已停止。相关：[[shortterm-page-memory]]、[[market-pulse-task-fallback]]、[[kline-data-sources]]。
