# /analyze <公司名> — 个股 18 模块 + 8a 一手资料 + 16a 题材催化 + 13a 双轨买卖建议

## 参数

- `$ARGUMENTS`：公司名称或 6 位股票代码

## 执行

1. 从参数提取公司名/代码 → 确认股票代码、交易所、行业
2. **Step 0.6**：Glob 搜索 `C:\Users\dongyongkang\OneDrive\2. 学习\5. 投资\公司资料\**\*公司名*`
   - 已有研报 → 增量更新（刷新财务/估值/事件，保留行业框架和公司历史）
   - 不存在 → 完整分析
3. Read `references/company-analysis.md` — 按 18 模块必选清单完整执行（含模块17 护城河 Phase 5.5、模块18 资产盘点与稀缺性 Phase 5.6）
4. 数据获取：直接执行 `references/data-implementations.md` 中的 Python 代码（realtime_quote / kline / financial / eps_forecast / reports_by_stock）
4.5 **一手资料（必做）**：Read `references/company-primary-sources.md` → 近 3–5 年年报（财务+经营/MD&A/风险原文）、近 24 个月公告时间轴、公司官网（IR/产品/基地）；报告必须含「📚 一手资料与经营复盘」独立章节与来源表
4.6 **双轨买卖建议（必做）**：Read `references/company-trade-plan.md` → 估值/配置轨（评级/合理价/配置区间/目标/基本面止损/仓位）+ 短线/技术轨（≥3 种方法信号/触发/买入区/技术止损/目标1·2/仓位/周期/失效）+ 双轨一致性；报告设独立「🎯 买卖建议（双轨）」章节
4.7 **题材图谱与催化（必做）**：Read `references/company-theme-catalysts.md` → 主营/延伸/概念三层题材、收入/订单证据、真伪验证、历史 beta/胜率/超额、个股大波动归因、未来1–3个月催化日历；报告设独立「🎭 题材图谱与催化弹性」章节
5. 详细估值公式/图表规范 → Read `references/company-workflow.md`
6. 多模型估值公式 → Read `references/company-valuation.md`
7. 报告保存至默认路径：`C:\Users\dongyongkang\OneDrive\2. 学习\5. 投资\公司资料\{子行业}\{公司名}_深度研究报告_{模型名}.md`
   - HTML 成品保存至：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\分析报告\公司深度\{公司名}_深度研究报告_{YYYY-MM-DD}.html`（平台报告中心自动收录）

## 质量标准

- 18 模块 + 8a 一手资料 + 16a 题材催化 + 13a 双轨买卖建议全部覆盖，不可跳过（护城河含五要素；资产盘点须分五类资产并逐项给出稀缺性评级与量化证据）
- 题材催化：至少 3 个题材并区分主营/延伸/概念，有收入/订单证据或标注纯概念；最敏感题材须给 beta/胜率/超额与大波动归因；未来 1–3 个月催化日历≥3 条
- 双轨建议：估值轨（评级/合理价/配置区间/目标/基本面止损）+ 技术轨（触发/买入区/止损/目标/仓位/周期/失效）必须分开写并说明一致性；禁止只给目标价
- 一手资料：近 3–5 年年报经营信息 + 近 24 个月公告 + 公司官网，缺失须标注来源限制
- 关键数据 ≥2 个独立来源交叉验证
- 必须搜索券商研报做机构观点交叉验证
- 报告字数 ≥3000
- 禁止用「数据暂不可得」跳过模块
