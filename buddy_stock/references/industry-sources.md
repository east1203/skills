# 数据源映射表

## 源分层架构

```
L1 政策层: 国务院 / 工信部 / 证监会 / 新华社
L2 统计层: 国家统计局 / 央行 / 行业白皮书
L3 终端层: Wind / 同花顺 / 东方财富 ← stock-data-hub skill
L4 资讯层: 财联社 / 路透社 / 东方财富新闻
L5 研报层: 东财 reportapi / 同花顺 THS / iwencai
```

## 按信息类型映射

### 政策法规

| 来源 | 类型 | 获取方式 | URL 模式 |
|------|------|---------|---------|
| 国务院 | 行政法规/规划 | WebSearch `{关键词} site:gov.cn 国务院` | www.gov.cn |
| 工信部 | 产业政策/准入 | WebSearch `{产业} site:miit.gov.cn` | www.miit.gov.cn |
| 证监会 | 上市/监管政策 | WebSearch `{产业} 上市 site:csrc.gov.cn` | www.csrc.gov.cn |
| 新华社 | 政策解读/权威发布 | WebSearch `{产业} site:xinhuanet.com` | www.xinhuanet.com |
| 科技部 | 科技政策/专项 | WebSearch `{产业} site:most.gov.cn` | www.most.gov.cn |

### 行业统计与宏观数据

| 来源 | 类型 | 获取方式 |
|------|------|---------|
| 国家统计局 | GDP/工业增加值/行业产值 | WebFetch stats.gov.cn 或 WebSearch |
| Wind 终端 | 行业数据库/产业链数据 | 无法直接访问（需用户授权终端本地数据） |
| 同花顺 iwencai | 行业财务指标聚合 | stock-data-hub skill → iwencai NL 搜索 |
| 东方财富 | 行业涨跌/资金流向 | stock-data-hub skill → 东财板块排行 |

### 公司财务与估值

| 来源 | 覆盖范围 | 获取方式 |
|------|---------|---------|
| 同花顺 THS | 一致预期 EPS/营收 | stock-data-hub skill → THS API |
| 东方财富 push2 | 总股本/流通股/市值/PE/PB | stock-data-hub skill → push2 |
| mootdx finance | 季报快照（37 字段：EPS/ROE/净利…） | stock-data-hub skill → mootdx |
| 腾讯财经 | PE/PB/市值/换手率 | stock-data-hub skill → 腾讯 API |
| 百度股市通 | K 线 + 概念板块 | stock-data-hub skill → 百度 API |

### ETF / 基金（产业报告投资建议必用）

| 来源 | 覆盖范围 | 获取方式 |
|------|---------|---------|
| 腾讯行情 / 东财 push2 | ETF 代码、现价、成交额、规模（流通/总市值） | stock-data-hub → realtime_quote；过滤 ETF/LOF |
| 东财基金 / 天天基金 | ETF 跟踪指数、管理费+托管费、场外 A/C 类代码、净值 | WebFetch `fund.eastmoney.com` / 天天基金搜索；代码与费率必须核对 |
| 上交所 / 深交所 ETF 份额 | ETF 规模与份额（估算） | 上交 SQL / 深交 fund_jjgm；或东财份额页 |
| 基金公司公告 | 清盘/迷你基金/限购风险 | WebSearch `{基金代码} 清盘/限购/规模` |

**核对纪律：** 代码、名称、规模、日均成交额、折溢价、费率至少两项来源交叉验证；ETF 规模 <2 亿或日均成交 <1000 万不推荐；场外基金必须给 A/C 类代码，禁止编造。

### 实时新闻与动态

| 来源 | 特点 | 获取方式 |
|------|------|---------|
| 财联社 (cls.cn) | 实时快讯/电报 | WebSearch `{产业} site:cls.cn` 或 stock-data-hub → 财联社快讯 |
| 东方财富新闻 | 个股新闻 + 全球资讯 | stock-data-hub skill → 东财个股新闻 / 东财全球资讯 |
| 路透社 (Reuters) | 国际市场/技术 | WebSearch `{industry} Reuters 2025`（英文搜索） |
| 新华社 | 权威政策/重大事件 | WebSearch `{产业} site:xinhuanet.com 2025` |

### 行业研报

| 来源 | 类型 | 获取方式 |
|------|------|---------|
| 东财 reportapi | 研报列表 + 评级 + EPS | stock-data-hub skill → reportapi |
| 同花顺 THS | 一致预期 | stock-data-hub skill → THS API |
| iwencai | NL 语义搜索行业研报 | stock-data-hub skill → iwencai |
| 公开研报 | 券商年度/深度策略 | WebSearch `{产业} 2025 深度研报 PDF` |

### 产业链 / 供应链

| 来源 | 类型 | 获取方式 |
|------|------|---------|
| 财联社 | 产业链动态/价格 | WebSearch `{产业} 产业链 价格 2025` |
| 东方财富 | 行业资金/板块热度 | WebSearch `{产业} 概念股 东方财富` |
| Wind 行业链 | 产业链全景图 | WebSearch `{产业} 产业链全景图` |
| 公司公告 | 扩产/收并购 | 巨潮公告或 WebSearch `{公司} 公告 扩产` |

### 国际市场

| 来源 | 类型 | 获取方式 |
|------|------|---------|
| 路透社 | 国际产业新闻 | WebSearch `{industry} Reuters 2025` (英文) |
| Bloomberg | 全球市场数据 | WebSearch（免费摘要可用） |
| 外企官网 | 产品发布/财报 | WebFetch 公司官网 investor relations |
| 专业媒体 | TechCrunch/ verge/Wired | WebSearch `{industry} technology news 2025` |

## 搜索建议

### 搜索时效性控制
- **政策**：优先 6 个月内，重大政策放宽至 1 年
- **技术动态**：优先 3 个月内
- **公司动态**：优先 1 个月内
- **行业数据**：优先最新发布的数据报告
- **研报**：优先 3 个月内的深度研报

### 搜索关键词模式
```
中文: 「{产业名} {关键词} 2025」或「{产业名} {关键词} 2026」
英文: 「{industry} {keyword} 2025 2026」
新闻: 「{产业名} 最新消息」「{产业名} 突发」
数据: 「{产业名} 增速 规模 占比 同比增长」
```

### 质量评估标准
1. ✅ 发布日期清晰，来源可查
2. ✅ 数据有具体数字，非模糊描述
3. ✅ 来源为权威机构/知名媒体
4. ⚠️ 来源单一或为自媒体 → 需交叉验证
5. ❌ 无法确认来源、纯推测 → 放弃收录

## stock-data-hub Skill 调用参考

当分析涉及 A 股公司时，可调用 stock-data-hub skill 的以下端点（详见该 skill 的 SKILL.md）：

```
行情:     mootdx (K线) / 腾讯财经 (PE/PB) / 百度股市通 (K线+MA)
研报:     东财 reportapi (研报+评级+EPS) / 同花顺 THS (一致预期) / iwencai
新闻:     东财个股新闻 / 财联社快讯 / 东财全球资讯
资金:     东财push2 (分钟资金流) / 融资融券 / 大宗交易
基础:     mootdx finance (季报快照) / 东财个股信息 (行业/市值)
```

注意：stock-data-hub skill 主要覆盖 A 股，海外公司需通过 WebSearch 获取。

### 质量评估标准
1. ✅ 发布日期清晰，来源可查
2. ✅ 数据有具体数字，非模糊描述
3. ✅ 来源为权威机构/知名媒体
4. ⚠️ 来源单一或为自媒体 → 需交叉验证
5. ❌ 无法确认来源、纯推测 → 放弃收录

## 搜索关键词模式

对每个搜索维度，使用以下关键词组合：

| 维度 | 中文关键词 | 英文关键词（国际信息） |
|------|-----------|---------------------|
| 政策 | `{产业名} 政策 2025 site:gov.cn` | `{industry} regulation policy 2025` |
| 数据 | `{产业名} 市场规模 增长率` | `{industry} market size growth 2025` |
| 技术 | `{产业名} 技术突破 最新` | `{industry} technology breakthrough 2025` |
| 公司 | `{产业名} 上市公司 龙头 动态` | `{industry} leading companies earnings 2025` |
| 产业链 | `{产业名} 产业链 上下游 供应链` | `{industry} supply chain upstream downstream` |
