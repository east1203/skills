# /industry <产业名> — 产业全景 HTML 看板

## 参数

- `$ARGUMENTS`：产业名称（如「AI半导体」「锂电」「人形机器人」）

## 执行

1. Read `references/industry-insight.md` — 按 Workflow A 完整执行
2. Read `references/industry-list.md` — 查找预定义产业框架，若无则 WebSearch 动态生成
3. Read `references/industry-sources.md` — 数据源映射参考
4. **Step 2：5 维度采集**（每维度 ≥2 来源，WebSearch 可并行 ≤4，Bash/Python 禁止并行）：
   - 🇨🇳 政策与监管 / 📊 行业数据 / 🔬 技术变革 / 🏢 公司动态 / 🔗 产业链
5. **Step 3：6 层深度整合**（不可省略）：
   - 产业定位 / 市场体量 / 产品零件 / 技术路线 / 供需格局 / 核心公司
6. **Step 4：生成 HTML SPA 看板**
   - 面板结构：panel-home / panel-overview / panel-{sector} / panel-news24h / **panel-advice**
   - 每个公司可点击 Modal（10 项指标 + AI 建议）
   - CSS 浅色默认 + 🌙/☀️ 切换（localStorage 持久化）
   - Read `references/industry-workflow.md` 了解详细 HTML 生成规范
   - HTML 模板参考 `assets/dashboard-template.html`
6.5. **Step 5：panel-advice 投资建议（必选）**
   - 四档个股：核心/弹性/主题/回避，含具体买入/目标/止损价、仓位与批次、条件化指令
   - **≥3 只 ETF/基金**：核心行业 ETF + 弹性主题 ETF + 宽基/防御替代；给代码/规模/日均成交/费率/仓位/买入区间或定投
   - 场外基金给 A/C 类代码；折溢价 >1%、QDII 溢价、规模过小必须提示
   - 给「个股 : ETF/基金」配置比例，且与个股结论一致
7. 保存至 `C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\分析报告\产业洞察\{产业名}_深度洞察_{YYYY-MM-DD}.html`（平台自动收录）
8. 运行验证脚本（div 平衡/公司可点击性/companyData 匹配/面板覆盖/HTML 闭合）
9. 打开预览
