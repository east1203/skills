---
name: industry-insight
description: 通用产业洞察 — 集成腾讯财经实时行情(PE/PB/市值)+东财研报(评级+EPS预测)，从多权威信息源采集数据，按产业上下游/细分赛道分类整合，生成可交互 HTML 网页看板(SPA面板架构+公司弹窗详情+PE列)。护眼暖色深色主题。支持任意产业，预定义框架+AI动态扩展。
---

# 通用产业洞察 Skill

## 概述

对**任意产业**执行全景扫描：从权威信息源采集数据，按产业链上下游 / 细分赛道分类整合，生成交互式 HTML 网页看板。

## 触发词

| 模式 | 触发词示例 |
|------|-----------|
| 分析产业 | 「分析 AI 产业」「人工智能产业洞察」「半导体行业全景」「新能源汽车产业链分析」 |
| 生成看板 | 「生成新能源产业看板」「更新医药行业报告」「机器人产业仪表盘」 |
| 快速查询 | 「XX 行业最近有什么动态」「XX 产业政策汇总」 |
| 24h 快讯 | 「生成 AI 产业 24h 快讯看板」「XX 产业今天有什么消息」「24h 消息看板」 |

触发后自动进入下面的工作流。**如触发词匹配「24h / 快讯 / 今天 / 今日消息」**，走「工作流 B：24h 快讯看板」；否则走「工作流 A：产业全景洞察」。

---

## 工作流 A：产业全景洞察

## 工作流

### Step 0: 本地研报优先（如有）

**若用户提供了研报存放路径，必须优先阅读研报再生成看板。**

1. **检查本地研报**：如果用户在消息中指定了研报目录，或在之前对话中已下载了研报到本地目录，则**必须**先阅读这些研报
2. **阅读核心研报**：用 Glob 列出目录中的 PDF 文件，按文件大小/页数降序排列，选取最大的 3-5 份核心研报
3. **提取文本内容**：用 Python PyPDF2 提取研报前 5-8 页（执行摘要+核心观点），保存为 UTF-8 文本
4. **提炼增量洞察**：从研报中提取以下可丰富看板分析的信息：
   - 产业量化指数/评级（如 EAII 7.4/10）
   - 标志性里程碑事件（如某年Q4头部企业获20亿+订单）
   - 资本/产业逻辑转变（如"70%融资流向B轮+"）
   - 券商推荐的具体标的组合
   - 独特的数据点（如 AIDC 电力需求 415TWh）
5. **注入到对应赛道**：将提炼的洞察以「📖 研报深度洞察」标注块的形式嵌入对应赛道的分析中，注明来源报告名称和页数

**注意**：研报洞察是"增量"而非"替代"——不能因为有本地研报就跳过 Step 2 的 Web 搜索。两者的关系是：Web 搜索获取最新政策/市场数据，本地研报提供深度产业分析和前瞻判断。

### Step 1: 确认目标产业与框架

1. **查找预定义框架**：读取 `references/industries.md`，匹配目标产业
2. **若无预定义**：通过 WebSearch 搜索「{产业名} 产业链 上下游 细分赛道」，AI 动态生成框架
3. **确认关键参数**：
   - 产业名称（中英文）
   - 产业链环节划分（上游/中游/下游/支撑）
   - 细分赛道列表
   - 代表性公司（每个赛道 3-5 家，A 股 + 非上市关键公司）

### Step 2: 5 维度采集数据

根据 `references/sources.md` 的数据源映射，对以下 **5 个维度搜索**（每维度 ≥2 来源交叉验证，WebSearch 可 ≤4 并行，但 Python/Bash 禁止并行）：

#### 维度 1: 政策与监管 🇨🇳
```
搜索词: 「{产业名} 政策 2025 2026 国务院 工信部」
来源: 国务院网站(gov.cn)、工信部(miit.gov.cn)、证监会(csrc.gov.cn)、新华社
要求: 每条标注政策名称 + 发布日期 + 核心条款摘要
```

#### 维度 2: 行业数据与统计 📊
```
搜索词: 「{产业名} 市场规模 增长率 2025 2026」
来源: 国家统计局(stats.gov.cn)、Wind、同花顺(iwencai)、东方财富
要求: 关键数字用粗体标注，注明数据年份和来源
```

#### 维度 3: 技术变革与趋势 🔬
```
搜索词: 「{产业名} 技术突破 最新进展 2025 2026」
来源: 财联社(cls.cn)、路透社(reuters.com)、专业科技媒体
要求: 技术突破需标注阶段（实验室/中试/量产/商用）和影响评估
```

#### 维度 4: 公司动态与竞争 🏢
```
搜索词: 「{产业名} 上市公司 龙头企业 最新动态 2025 2026」
来源: 东方财富(eastmoney.com)、同花顺(10jqka.com)、Wind
      → 如有 A 股标的，可调用 stock-data-hub skill 获取行情/财务/研报数据
要求: 公司动态标注日期和影响评估，重点公司附行情/估值摘要
```

#### 维度 5: 产业链与生态 🔗
```
搜索词: 「{产业名} 产业链 上下游 供应链 生态 2025 2026」
来源: 财联社、东方财富、Wind 行业研报
要求: 聚焦供需变化、价格波动、产能扩张、技术路线切换
```

**搜索执行规则**：
- 对每个维度，使用 `WebSearch` 工具搜索（中文关键词为主，涉及国际信息搜索英文）
- 对重要政策/数据页面，使用 `WebFetch` 获取全文详情
- 每条信息摘要控制在 80-150 字，注明原始来源 URL
- 涉及 A 股公司时，可选调用 `stock-data-hub` skill 获取实时行情和研报数据

### Step 3: 整合与分类

**每个赛道面板必须包含以下 6 层深度分析（不可省略任何一层）：**

```
📊 赛道 N: {赛道名}

🔵 一、产业定位与重要性
  - 在整体产业中的战略地位，为什么重要
  - 产业驱动逻辑链条（如：模型突破→Token爆发→算力需求→涨价传导）
  - 【如有本地研报】附「📖 研报深度洞察」标注块，引用研报中的量化指数、标志性事件、产业逻辑转变等增量信息

🔵 二、市场体量与用量
  - 全球/中国市场规模（$或¥，增长率，CAGR）
  - 具体用量数据（如单集群模块数、单台价值量、渗透率）
  - 标注数据来源（Gartner/IDC/券商/公司公告）

🔵 三、产品零件/材料组成及价格趋势
  - 将产品拆解到核心零部件和材料层级
  - 每个零部件的单台用量、单价、成本占比
  - 关键供应商 + 国产替代状态 + 价格趋势（年降/涨价/稳定）
  - 【必须用表格呈现】| 零部件 | 单台用量 | 单价 | 成本占比 | 核心供应商 | 国产化率 | 价格趋势 |

🔵 四、技术路线与竞争格局
  - 当前主流技术路线 + 下一代方向
  - 关键技术指标及不同路线对比（优势/劣势/代表厂商）
  - 竞争格局描述（CR3/CR5市占率、国产vs外资、行业集中度趋势）

🔵 供需格局分析（⚖ 供给端 + 📈 需求端，2列卡片）
  - 供给端：产能利用率/新增产能/价格趋势/竞争格局
  - 需求端：出货量增速/下游驱动/新增长点/未来预期

🔵 核心公司分析（表格含PE/EPS/毛利率/评分）
  | 公司 | 赛道 | 核心竞争力 | PE(TTM) | 营收增速 | 评分 |
  注：PE(TTM)必须使用腾讯财经实时数据（tencent_quote 索引39）

🔵 风险与展望（3列卡片）
  - ⚠ 短期风险 / 📈 中期趋势 / 🔮 长期展望
  - 每条至少 3-4 个要点，展望需具体到年份和量化目标
```

### Step 4: 生成 HTML 看板（SPA 面板切换架构）

1. **生成完整 HTML**（不依赖外部模板文件），使用 SPA 面板切换架构
2. **保存文件**：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察\{产业名}_深度洞察_{YYYY-MM-DD}.html`
3. **打开预览**：在浏览器中打开
4. **⚠️ 必须执行自动化验证**：生成后立即运行以下 Python 验证脚本，逐项确认无缺失后，才能向用户报告完成

#### 生成后必跑的自动化验证脚本

```python
import re
content = open(r'输出文件路径.html', 'r', encoding='utf-8').read()

# 1. div 平衡
div_open = content.count('<div'); div_close = content.count('</div>')
print(f'1. Div平衡: {div_open}/{div_close} [{"OK" if div_open==div_close else "FAIL"}]')

# 2. 公司可点击性：找出所有分析表格中的公司名（td首列含代码的），逐一确认有 co-click
rows = re.findall(r'<tr><td>(.*?)</td><td>', content)
missing_click = []
for r in rows:
    if re.search(r'[\(（]\d{6}[\)）]', r):  # 含6位代码
        name = re.sub(r'<[^>]+>', '', r)
        if 'onclick=' not in r:
            missing_click.append(name.strip())
print(f'2. 缺失co-click的公司: {missing_click if missing_click else "无"}')

# 3. companyData vs onclick 精确匹配
cd = re.findall(r'companyData\[\"([^\"]+)\"\]', content)
oc = re.findall(r\"openModal\\('([^']+)'\\)\", content)
oc_unique = list(set(oc))
missing_data = [o for o in oc_unique if o not in cd]
extra_data = [c for c in cd if c not in oc]
print(f'3. 缺失companyData: {missing_data if missing_data else "无"}')
print(f'   有data无onclick(可接受): {extra_data if extra_data else "无"}')

# 4. 面板覆盖
panels = re.findall(r'id=\"panel-(\w+)\"', content)
print(f'4. 面板: {len(panels)}个 {panels}')
print(f'   panel-advice(必选): {"OK" if "advice" in panels else "MISSING"}')

# 5. HTML闭合
print(f'5. </html>闭合: {"OK" if "</html>" in content else "FAIL"}')

# 综合判定
all_ok = div_open==div_close and not missing_click and not missing_data and ("advice" in panels)
print(f'\n=== {"ALL CHECKS PASSED" if all_ok else "FIX REQUIRED"} ===')
```

**如果验证发现缺失**，必须立即修复后再重新验证，直到全部通过。

**面板结构（导航栏 + 内容面板）**：

| 面板 ID | 导航标签 | 内容 |
|---------|---------|------|
| `panel-home` | 品牌Logo | Hero 首页（报告日期 + 标题 + 摘要 + 入口按钮） |
| `panel-overview` | 📋 总览 | 产业全景：关键数字卡片 + 各赛道概览卡片 |
| `panel-{sector1}` | 赛道图标+名 | 深度的 5 层赛道分析（见 Step 3） |
| ... | ... | 每个细分赛道一个独立面板 |
| `panel-news24h` | 📡 快讯(红点) | 24h 消息看板（筛选按钮 + 时间分组 + 点击跳转源） |
| `panel-advice` | 💰 投资建议 | **必选**：四档个股 + ≥3 只 ETF/基金（代码/规模/成交/费率/仓位/买入区间或定投）+ 条件化指令 + 持仓动作 + 事件日历 |

**必须覆盖的核心赛道（根据产业自动适配）**：
AI产业必须包含：算力基建/AI芯片/光模块/大模型/具身智能/AI+存储/AI+PCB/算电协同

## HTML 模板规范（SPA 面板切换架构）

**重要：所有看板必须使用面板切换架构。** 实现要点见下方，完整参考实现见 `assets/dashboard-template.html`。

### 页面结构
```
顶部固定导航栏（topnav .topnav-tabs）
  ├── Brand Logo → panel-home (Hero首页)
  ├── 📋 总览 | 赛道1 | 赛道2 | ... | 📡 快讯(红点) | 💰 投资建议
  
主视图区（main-view）
  ├── panel-home：Hero首页 + 入口按钮
  ├── panel-overview：产业全景总览 + 各赛道卡片
  ├── panel-{sector}：每个赛道独立面板（6层深度分析）
  ├── panel-news24h：24h快讯 + 筛选系统
  └── panel-advice：四档个股 + ETF/基金配置（必选，缺此面板视为不合格）
```

### 关键技术要点

1. **面板切换**：JavaScript `showPanel(id)` → 隐藏 `.panel` → 显示目标面板，250ms fade-in动画
2. **URL 同步**：`history.replaceState` 更新 hash（`#news24h`），支持直达特定面板
3. **导航高亮**：`.tab.on` + `box-shadow: inset 0 -2px 0 var(--cyan)`
4. **24h快讯**：金色字体 + 红色脉冲圆点（`.dot`，`animation: pulse 1.5s`）
5. **新闻筛选**：`.filter-row` + `.fc` 按钮，data-nf 属性匹配 data-nt
6. **新闻点击**：`.ni` 卡片 `data-url` → `window.open(url, '_blank')`
7. **粒子背景**：Canvas 粒子系统（60-100个粒子，60fps）

### 公司分析增强要求（必须）

**1. 弹窗详情系统（Modal）**：
- 每个核心公司名必须可点击 → 弹出 `.modal-overlay`
- 弹窗含：**10项核心指标**(股价/PE(TTM)/PB/总市值/EPS/PEG/毛利率/目标价/上涨空间) + **AI综合建议**(买入/持有/观望/卖出+理由) + ✅优势 + ⚠️劣势 + ⚡催化剂
- 指标网格固定4列(`repeat(4,1fr)`)，AI建议独占通栏高亮行(`grid-column:1/-1`)
- 按 Esc / 点击X / 点击蒙层 → 关闭弹窗
- 公司数据存储在 JS `companyData` 对象中
- **AI建议必须通过 `stock-data-hub` skill 获取实时估值后多因子计算，不可硬编码固定值**

**2. 公司表格必须包含估值列**：
```html
<th>PE(TTM)</th><th>EPS(TTM)</th><th>毛利率</th>
```
- PE(TTM)用红色字体(`color:#f87171`)，EPS用绿色(`color:#4ade80`)
- 数据需通过 WebSearch 实时获取最新值

**3. 核心公司名样式**：
```html
<span class="hl-w co-click" onclick="openModal('公司名')">公司名</span>
```
- `.hl-w`：金色高亮背景
- `.co-click`：下划线 + 鼠标指针 + hover变色
- `onclick`：调用 `openModal()` 弹出详情

### 样式变量（CSS :root）— 浅色默认 + 深色可切换（必选）

**默认浅色；导航栏右侧必须有「🌙 夜间 / ☀️ 白天」按钮，`localStorage` 持久化，禁止只交付单一深色主题。**

```css
:root{--bg:#f5f2ea;--bg2:#efece2;--card:#fffdf8;--card-h:#faf7ee;--bd:#e6dfd1;--bd-g:#cfc7b6;--t:#26241e;--t2:#5c574c;--tm:#8b8476;--cyan:#2b786e;--purple:#6255a5;--green:#2f7a3a;--red:#b23f32;--gold:#9a6d12;--navbg:rgba(250,248,242,.94);--overlay:rgba(40,35,25,.45);--h1a:#2c2a24;--shadow:0 1px 3px rgba(60,50,30,.06)}
body.dark{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card-h:#22221d;--bd:#2a2a25;--bd-g:#3d3d35;--t:#d4cfc4;--t2:#9e9e90;--tm:#737368;--cyan:#5eaaa0;--purple:#9b8ec4;--green:#6b9e6b;--red:#d4756b;--gold:#d4a853;--navbg:rgba(15,15,13,.94);--overlay:rgba(0,0,0,.72);--h1a:#e8e1d2;--shadow:none}
```
- 浅色：暖白纸感背景（非纯白非冷灰），深色文字对比度适中
- 深色：暖黑背景（非纯黑非冷蓝），文字柔和米白
- 粒子颜色随主题：浅色 `rgba(154,109,18,α)` / 深色 `rgba(212,168,83,α)`
- 导航栏背景：`var(--navbg)`；弹窗蒙层：`var(--overlay)`
- 切换按钮：`body.classList.toggle('dark')` + `localStorage.setItem('theme',t)`，首屏内联脚本读取避免闪烁

## 数据源快速参考

详见 `references/sources.md`，核心映射：

| 信息类型 | 首选来源 | 备选来源 |
|---------|---------|---------|
| 政策法规 | 国务院(m.gov.cn) / 工信部 | 新华社 / 证监会 |
| 行业统计 | 国家统计局 / Wind | 同花顺 iwencai |
| 公司财务 | Wind / 同花顺 | 东方财富 |
| 实时新闻 | 财联社 / 路透社 | 东方财富全球资讯 |
| 行业研报 | 东财 reportapi / 同花顺 THS | iwencai |
| 公司行情 | mootdx / 腾讯财经 | 百度股市通 |
| 技术动态 | 财联社 / 路透社 | 专业科技媒体 |

## AI 操作建议生成规范（必须）

### 建议模型（4档）

每个公司的 `companyData` 中必须包含 `rec`（建议）和 `reason`（理由）字段，通过以下多因子模型动态生成：

| 建议 | 触发条件 | 标签样式 |
|------|---------|---------|
| **买入 ✅** | 基本面分≥8.0 + 目标空间>15% + PE<行业中枢 | `color:var(--green)` |
| **持有 📊** | 基本面分≥7.0 + 目标空间>10% + 估值合理 | `color:var(--gold)` |
| **观望 ⚠️** | PE极端(>100或亏损) / 近期跌停 / 基本面不明朗 | `color:var(--red)` |
| **卖出 ❌** | 接近目标价(空间<5%) / 估值泡沫 / 基本面恶化 | `color:var(--red)` |

### 多因子计算流程

```
腾讯API实时数据(Field[39]=PE, Field[45]=总市值, Field[32]=涨跌幅)
  + 券商一致预期目标价
  + 9维基本面评分(已在companyData中)
  → 综合判断 → rec + reason
```

**使用步骤：**
1. 对每个公司调用腾讯API `qt.gtimg.cn` 获取实时 PE/PB/市值/涨跌幅
2. 结合 `companyData` 中的目标价(`target`)计算上涨空间(`upside`)
3. 按上述多因子模型生成 `rec` 和 `reason`
4. 将结果注入 JS `companyData` 对象

### AI建议在弹窗中的HTML结构

```html
<div class="metric-item" style="grid-column:1/-1;background:rgba(212,168,83,0.08);border:1px solid rgba(212,168,83,0.25)">
  <div class="mv" style="font-size:18px">买入 ✅</div>
  <div class="ml">AI综合建议 | 高分(9.2)+低估值(PE13)+高弹性,目标价上涨空间+25%</div>
</div>
```

## 腾讯API市值字段规范（必须）

### Field[44] vs Field[45]

> ⚠️ **禁止使用 Field[44] 作为总市值！** A+H双重上市公司 Field[44] 仅返回A股部分市值，严重低估。

| 字段 | 含义 | 适用 |
|------|------|------|
| `vals[44]` | A股总市值(亿元) | ❌ 仅纯A股可用，A+H公司不完整 |
| **`vals[45]`** | **总市值含H股(亿元)** | ✅ **始终使用此字段** |

**验证案例（2026-05-30）：**
```
纯A股：盐湖股份 Field[44]=1628亿 = Field[45]=1628亿  → 一致
A+H股：赣锋锂业 Field[44]=866亿 ≠ Field[45]=1499亿 → 差73%!
A+H股：紫金矿业 Field[44]=6271亿 ≠ Field[45]=8094亿 → 差29%!
```

### JS companyData 必须包含的字段

```javascript
{
  code: "601899",       // 股票代码
  price: 30.44,         // 最新价
  pe: 13.12,            // PE(TTM) → vals[39]
  pb: 4.10,             // PB → vals[46]
  mcap: 8094,           // 总市值(亿) → vals[45] (含H股!)
  gm: 18.5,             // 毛利率%
  eps: 2.32,            // EPS(TTM)
  peg: 0.72,            // PEG
  target: 38,           // 券商目标价
  upside: 25,           // 上涨空间%
  rec: "买入 ✅",       // AI操作建议
  reason: "...",        // 建议理由
  strengths: "...",     // 竞争优势
  weaknesses: "...",    // 风险劣势
  catalysts: "..."      // 核心催化剂
}
```

## skill联动规范

### industry-insight 与其他 skill 的协作

| 场景 | 使用skill | 说明 |
|------|----------|------|
| 获取实时PE/PB/市值 | `stock-data-hub` → 腾讯API | `qt.gtimg.cn` 批量拉取，Field[39]=PE, Field[45]=总市值 |
| 获取K线/技术分析 | `stock-data-hub` → mootdx | TCP 7709端口，日线/周线/月线K线数据 |
| 获取研报/评级 | `stock-data-hub` → 东财reportapi | 含评级+三年EPS预测+PDF下载 |
| 个股深度技术分析 | `daily_stock_analysis` | 趋势状态/量能/筹码/操作计划，输出 `AnalysisResult` |
| 大盘复盘 | `daily_stock_analysis` | `perform_market_review()` 全市场复盘 |
| 公司财务深度分析 | `company-analysis` | 近5年财务指标/现金流/ROE/毛利率折线图 |
| 新闻快讯 | `stock-data-hub` → 财联社/东财 | 实时快讯+个股新闻+全球资讯 |

### 典型工作流

```
产业洞察看板生成
  ├── Step 1: WebSearch 5维度数据采集
  ├── Step 2: stock-data-hub 腾讯API → 29家公司实时PE/PB/市值
  ├── Step 3: AI多因子模型 → 买入/持有/观望/卖出建议
  ├── Step 4: 生成HTML看板（含弹窗+建议+库存面板）
  └── Step 5: 验证（div平衡/JS深度/公司匹配）
```

## 输出路径

```
C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察\{产业名}_{YYYY-MM-DD}.html
```

首次运行时如 `产业洞察` 目录不存在则自动创建。

### 总览页面设计规范

**1. 产业景气度·供需·估值总结（4张横向卡片，2x2网格）**：
在 stat 卡片之后、赛道卡片之前插入。4张卡片覆盖：
- 🔥 景气度历史位置（对比SOX/互联网泡沫，驱动来自真实付费or炒作）
- ⚖️ 供需格局（极度紧缺/持续偏紧/趋于平衡/供过于求四层分类）
- 💰 估值水位（PE分位/PEG/与2000年对比/DCF判断）
- 🔄 周期位置（长/中/短三周期嵌套判断）

**2. 赛道概览卡片（横向信息条 .ov-card）**：每条含 `<strong>产业重要性</strong> · 体量数据 · 催化信号`，2列网格布局，左侧图标+中间文字+右侧核心数字。Hover右滑效果。

## 注意事项

1. **信息溯源**：每条信息必须标注原始来源和发布日期，不可匿源
2. **交叉验证**：重要数据至少 2 个来源交叉确认，如结果矛盾则如实标注
3. **时效性**：优先采集过去 3 个月的信息，重大政策/事件可放宽至 1 年
4. **分类准确**：产业链环节归属要合理，上下游关系要清晰
5. **可读性**：HTML 看板面向非专业人士，避免过度使用行话
6. **免责声明**：页面底部必须标注「信息仅供参考，不构成投资建议」
7. **增量更新**：如已有同产业 HTML 文件，可增量更新而非完全重写
8. **错误处理**：某个数据源不可用时跳过并记录，不影响整体流程
9. **⚠️ 生成后必须运行自动校验**：生成完HTML后，必须立即运行 `validate_report.py`（位于skill目录下），确保以下所有检查项全部通过后才能交付用户：

```bash
py "C:\Users\dongyongkang\.claude\skills\industry-insight\validate_report.py" "<报告路径>"
```

校验覆盖 10 大类 50+ 检查项：
- HTML结构：div平衡、面板ID、闭合标签
- CSS：:root变量、响应式@media、backdrop-filter
- JavaScript：括号深度、关键函数(openModal/showPanel/filterNews)、变量定义(var strengths)
- companyData：字段完整性(14个必填)、无重复字段、mcap使用Field[45]
- 公司匹配：onclick与companyData的key完全一致
- 弹窗系统：modal-overlay、总市值行、AI建议行
- 快讯系统：data-url+点击事件、筛选按钮、≥8条消息
- 赛道面板：每个面板含5层分析(产业定位/市场体量/技术路线/核心公司/供需风险)
- 库存面板：LME/SHFE/社会库存数据
- 数据源：至少3个来源引用

**校验不通过的报告不得交付用户，必须修复后重新校验通过。**

## HTML 生成常见问题检查清单（生成后必须逐项验证）

> 以下问题在实际生成中反复出现，生成完 HTML 后**必须**逐项检查。

### 1. HTML 结构完整性
```
□ <div> 标签开闭数量匹配（div_open == div_close）
□ 所有面板 ID 唯一且正确（panel-home / panel-overview / panel-{sector} / panel-news24h）
□ 只有一个 panel 带 class="panel on" 的初始显示状态
□ </html> 正确闭合
```

### 2. JavaScript 语法检查
```
□ companyData 对象花括号深度为 0
□ 全文 JS <script> 内花括号深度为 0（不嵌套在 HTML 字符串中算）
□ 所有中文引号「『』」不得出现在 JavaScript 中，必须用英文 '' 或 ""
□ 字符串数组元素中不得使用中日韩全角符号替代标点（如 「固态电池2027小批量』 是错误写法）
□ 每个公司 catalog 字符串不得有奇数个单引号
□ companyData 中的公司名与 HTML 中 onclick="openModal('公司名')" 完全一致
□ ⚠️ showPanel() 中 tab 索引必须为 tabs[idx] 而非 tabs[idx+1]（+1会导致高亮偏移到右侧tab）
□ ⚠️ 用 html.find('}}', idx) 定位 companyData 中某公司的结束位置是错的——}}只会匹配到整个companyData末尾。必须用正则 '\}[^}]*\"[^\"]+\":\{code:' 或逐个解析JSON来定位每家公司边界
```

### 3. 公司可点击性检查（⚠️ 高频出错项，必须用 Step 4 中的自动化脚本验证）
```
□ 运行自动化验证脚本逐项确认（div平衡 + co-click缺失 + companyData匹配 + 面板覆盖 + HTML闭合）
□ 分析表格中每个 <td> 首列含6位代码的公司名必须包含 class="hl-w co-click" onclick="openModal('公司名')"
□ 不在 analysis 表格中的公司名（如市占率表/数据表）如需要也可点击
□ companyData 中有对应 entry（price/pe/pb/eps/peg/gm/target/upside/rating/strengths/weaknesses/catalysts）
□ onclick 中的公司名和 companyData 的 key 精确匹配（无多余空格、全角/半角一致）
```

### 4. 24h 快讯面板检查（⚠️ 高频出错项，CSS/JS易全面遗漏）
```
□ 导航栏有 📡 快讯 tab（class="tab news"）
□ panel-news24h 面板存在且包含筛选按钮（.filter-row > .fc）
□ ⚠️ 快讯相关CSS必须全部齐备（.filter-row / .fc / .ni / .ni.w / .ni.b / .ni .nt / .ni .ns），缺一类快讯面板即不可用
□ ⚠️ 每条新闻卡片必须有 data-url 属性 + onclick="openNews(this)"，否则点击无反应
□ ⚠️ openNews(el) 函数必须存在：读取 el.getAttribute('data-url') → window.open(url, '_blank')
□ 快讯数据来源至少覆盖：财联社/东方财富/公司公告/政策文件
□ 涉及关注标的的消息带 .w 类（金色左边框）
□ 重大突发消息带 .b 类（红色左边框）
□ 新闻筛选 JS（data-nt / filterNews()）正常工作
```

### 5. 赛道面板内容完整性检查（每个赛道面板必须包含以下全部 6 层，缺一不可）
```
□ 🔵 一、产业定位与重要性（该环节在产业链中的战略地位 + 核心逻辑链）
    - 【如有本地研报】必须包含「📖 研报深度洞察」标注块（来源报告+页数+增量洞察）
□ 🔵 二、市场体量与用量（关键数据表格，标注来源券商和日期，含CAGR/渗透率等）
□ 🔵 三、产品零件/材料组成及价格趋势（零部件拆解表格：用量+单价+成本占比+供应商+国产替代率+价格趋势）
    - 此项为最容易被省略的层级，必须逐项填写，至少覆盖 5 个以上核心零部件
□ 🔵 四、技术路线与竞争格局（当前主流 vs 下一代方向的技术对比表 + CR3/CR5竞争格局描述）
□ 🔵 供需格局分析（⚖ 供给端 + 📈 需求端，2列卡片，各有 4 条以上要点）
    - 供给端：产能利用率/新增产能/价格趋势/竞争格局
    - 需求端：出货量增速/下游驱动/新增长点/未来预期
□ 🔵 核心公司分析（可点击公司名 + PE/EPS/毛利率/评分表格，至少 4-5 家）
□ 🔵 风险与展望（⚠ 短期风险 + 📈 中期趋势 + 🔮 长期展望，3列卡片）
    - 短期风险：价格波动/竞争恶化/政策变化等 3-4 条
    - 中期趋势：技术升级/全球化/行业整合等 3-4 条
    - 长期展望：2030年远景/技术终局/市场空间等 3-4 条（需具体到年份和量化目标）
□ 所有数据引用必须标注来源券商和报告日期（如 东吴证券 2025.09.17）
□ 不得有任何赛道面板缺少以上任何一层分析
```

### 6. Python 生成脚本注意事项
```
□ 不要用 Bash heredoc 编写 Python 多行字符串（转义问题多），用 .py 文件
□ Python 中的 HTML 字符串：使用原始字符串 r'''...''' 或普通 '''...'''
□ ⚠️ r'''...''' 原始字符串内不能使用 f-string 插值（如 {qpe('600938')} 会报 NameError），必须用普通字符串 '''...''' 并转义内部反斜杠
□ ⚠️ companyData 直接用 Python json.dumps() 构建完整 JS 对象行，不要用字符串replace()逐公司替换（极易因 html.find('}}') 匹配到错误位置导致所有公司复制了第一家的SWOT数据）
□ Windows 终端 GBK 编码：文件写入用 encoding='utf-8'，打印用 PYTHONIOENCODING=utf-8
□ 路径使用正斜杠：C:/Users/... 而非 C:\Users\...
□ 中文在 Python 字符串中无需转义，但要确保 .py 文件本身是 UTF-8 编码
□ ⚠️ 禁止压缩数据到报告：搜索获取的产能数据、项目列表、机构观点等信息必须完整逐条写入看板，每个矿山/项目/机构须有独立数据行，禁止用模糊概述替代具体数字
```

## A股行情数据获取（集成 stock-data-hub API）

### 前置依赖
```bash
pip install requests
```
以下所有 API 免费、无需 key、直连 HTTP。

### 常见问题与修复清单（生成后必查）

1. **双 ¥**：`companyData.price` 不带 `¥` 前缀，弹窗代码 `'¥'+d.price` 统一添加
2. **重复条目**：JS 同名 key 后者覆盖前者，更新用**替换旧条目**，不追加
3. **缺 co-click**：表格中所有 A 股上市公司必须 `class="co-click" onclick="openModal('公司名')"`
4. **缺弹窗数据**：有 co-click 的公司必须在 `companyData` 中有对应条目
5. **PE/PB/市值**：API 返回后必须回填 price/pe_ttm/pb/mcap 到 companyData
6. **研报数量**：统计全部目录，不可硬编码
7. **未上市公司**：标注"未上市"或"—"，不添加 co-click
8. **⚠️ 缺失公司检查**（历史最高频错误）：生成后必须运行 Step 4 中的自动化验证脚本，用正则扫描所有含6位代码的分析表格行，逐一确认是否包含 `onclick` 和 `companyData` 条目。此项不可跳过，出现多次问题。
9. **⚠️ Modal CSS 完整性**（历史出错）：以下 6 组 CSS 全部不可缺失，否则弹窗无样式或无法交互：`.modal-overlay` + `.modal-overlay.show`（显示/隐藏）、`.modal-box`（容器）、`.modal-box .metrics` + `.m` + `.v` + `.l`（10指标网格）、`.metric-item` + `.mv` + `.ml`（AI建议行）、`.modal-box .section` + `.section h4` + `.section ul li`（SWOT区域）、`.modal-box .close`（关闭按钮）
10. **⚠️ 24h快讯CSS完整性**（历史出错）：以下 5 组 CSS 不可缺失：`.filter-row`（筛选按钮排）、`.fc` + `.fc.on`（筛选按钮）、`.ni` + `.ni:hover`（新闻卡片）、`.ni.w` / `.ni.b`（高亮边框）、`.ni .nt` / `.ni .ns`（标题/来源文字）
11. **⚠️ Tab高亮偏移**（历史出错）：`showPanel()` 中定位tab索引用 `tabs[names.indexOf(id)]` 而非 `tabs[names.indexOf(id)+1]`，+1会导致点击"石油石化"高亮"氟化工"
12. **⚠️ companyData重建**（历史出错）：不要用 `html.find('}}')` 定位某家公司JSON的结束位置——`}}`只会匹配到整个companyData末尾。正确做法是用 Python 构建完整的 companyData JS 字符串一次性写入，不要逐公司replace

### 1. 腾讯财经 — 实时 PE/PB/市值/换手率（核心方法）

用于获取公司 PE(TTM)、PB、总市值、涨跌幅等实时估值数据。

```python
import urllib.request

def tencent_quote(codes: list[str]) -> dict[str, dict]:
    """批量拉取腾讯财经实时行情。codes=["688256","688041","300308"]"""
    prefixed = []
    for c in codes:
        if c.startswith(("6","9")): prefixed.append(f"sh{c}")
        elif c.startswith("8"): prefixed.append(f"bj{c}")
        else: prefixed.append(f"sz{c}")
    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent","Mozilla/5.0")
    resp = urllib.request.urlopen(req, timeout=10)
    data = resp.read().decode("gbk")
    result = {}
    for line in data.strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line: continue
        key = line.split("=")[0].split("_")[-1]
        vals = line.split('"')[1].split("~")
        if len(vals) < 53: continue
        code = key[2:]
        result[code] = {
            "name":vals[1], "price":float(vals[3]) if vals[3] else 0,
            "change_pct":float(vals[32]) if vals[32] else 0,
            "pe_ttm":float(vals[39]) if vals[39] else 0,  # ⚠️ 39=PE(TTM)
            "pe_static":float(vals[52]) if vals[52] else 0, # 52=PE(静)
            "pb":float(vals[46]) if vals[46] else 0,        # ⚠️ 46=PB(不是43)
            "mcap_yi":float(vals[44]) if vals[44] else 0,   # 总市值(亿)
            "turnover_pct":float(vals[38]) if vals[38] else 0,
        }
    return result

# 用法示例
q = tencent_quote(["688256","688041","300308"])
# → {"688256":{"name":"寒武纪","price":1310,"pe_ttm":303,...},...}
```

### 2. 东财研报 — 评级+三年EPS预测

```python
import requests

def eastmoney_reports(code: str, max_pages: int = 3) -> list[dict]:
    """拉取指定股票的研报列表（含评级和预测EPS）"""
    url = "https://reportapi.eastmoney.com/report/list"
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://data.eastmoney.com/"
    })
    all_records = []
    for page in range(1, max_pages+1):
        params = {
            "pageNo": str(page), "pageSize": "10",
            "stockCode": code, "type": "1",
        }
        r = session.get(url, params=params, timeout=15)
        d = r.json()
        records = d.get("data",[])
        if not records: break
        for rec in records:
            all_records.append({
                "title": rec.get("reportTitle",""),
                "org": rec.get("orgName",""),
                "rating": rec.get("rate",""),
                "date": rec.get("publishDate",""),
                "eps_2026e": rec.get("predictProfit2026",""),
                "eps_2027e": rec.get("predictProfit2027",""),
                "eps_2028e": rec.get("predictProfit2028",""),
            })
    return all_records
```

### 3. 同花顺一致预期 EPS

```python
def tonghuashun_consensus(code: str) -> dict:
    """获取同花顺一致预期EPS数据"""
    prefix = "sh" if code.startswith(("6","9")) else "sz"
    url = f"https://basic.10jqka.com.cn/{prefix}{code}/worth.html"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers, timeout=10)
    r.encoding = "gbk"
    # 解析HTML提取一致预期数据
    import re
    data = {"code": code}
    # 提取PE
    pe_match = re.search(r'市盈率.*?([\d.]+)', r.text)
    if pe_match: data["pe"] = float(pe_match.group(1))
    return data
```

### 使用时机

生成公司弹窗前，**必须**对以下 A 股代码调用 `tencent_quote` 获取实时 PE/PB/市值：

| 赛道 | 代码 |
|------|------|
| AI芯片 | 688256(寒武纪) 688041(海光信息) |
| 光模块 | 300308(中际旭创) 300502(新易盛) 300394(天孚通信) 002281(光迅科技) |
| 算力 | 000977(浪潮信息) 300442(润泽科技) 603019(中科曙光) |
| PCB | 002463(沪电股份) 002916(深南电路) 300476(胜宏科技) |
| 存储 | 688008(澜起科技) |

**字段对应**：PE(TTM)使用索引39，PB使用索引46，总市值(亿)使用索引44，涨跌幅使用索引32。

## 关联技能

- `stock-data-hub`：A 股行情/研报/新闻 API，用于获取上市公司数据（本 skill 的数据获取方法基于 stock-data-hub 简化而来）
- `daily-news`：每日新闻采集，可作为增量数据来源
- `宏观数据监控`：宏观经济数据采集，为产业分析提供宏观背景

---

## 工作流 B：24h 快讯看板

生成一个**独立的消息快讯看板**，专注于过去 24-72 小时的即时消息，每条消息精确到日期和时间，可点击跳转原始来源。

### B1. 加载关注标的

读取 `references/watchlist.md` 获取用户关注的公司名、股票代码和赛道关键词。

### B2. 搜索最新快讯

对以下来源搜索（可 ≤4 并行，WebSearch/WebFetch 不吃内存）：

| 来源 | 搜索方向 | 关键词示例 |
|------|---------|-----------|
| 财联社 | 实时快讯/电报 | `{产业} 财联社 快讯 今天` + 逐个关注标的搜索 |
| 东方财富 | 公告/新闻/行情 | `{关注标的} 最新公告 新闻 2026年5月` |
| 新浪财经/证券时报 | 公司动态 | `{产业} 上市公司 最新消息 {日期}` |
| 路透社/Investing | 国际动态 | `{industry} AI chip semiconductor latest` |
| 券商研报 | 行业点评 | `{产业} 周报 行业点评 2026年5月` |
| 新华网/政府网站 | 政策快讯 | `{产业} 政策 国务院 工信部 {日期}` |

### B3. 整理新闻条目

每条新闻整理为以下结构：

```
- 日期: YYYY-MM-DD
- 时间: HH:MM CST（如有）
- 标题: [原始标题或精炼摘要]
- 来源: [来源名称] + [原始URL]
- 标签: watched(涉及关注标的) / breaking(重大消息) / policy(政策) / market(市场) / tech(技术) / company(公司公告)
- 涉及标的: [匹配到的关注公司名/代码]
```

### B4. 高亮规则

| 规则 | 视觉效果 |
|------|---------|
| 涉及关注标的（公司名/代码匹配） | 卡片左侧金色边框 + 右上角「★ 关注标的」标签 + 标题中标的文字金色高亮 |
| 重大消息（政策/并购/业绩暴增） | 卡片左侧红色边框 + 「🔴 重大消息」标签 |
| 两者同时命中 | 金色边框 + 红色边框叠加 + 双标签 |
| 关键数字/百分比 | 红色加粗（`hl-important`） |

### B5. 生成 HTML 快讯看板

**模板**：`assets/news-dashboard-template.html`

**时间分组**：
- 🕐 最近 6 小时
- 📅 昨日（按日期分组）
- 📅 两天前（如有）

**模板占位符**：

| 占位符 | 内容 |
|--------|------|
| `{{TITLE}}` | 浏览器标签标题 |
| `{{HEADER_TITLE}}` | 顶部标题（如「AI 产业 24h 快讯看板」） |
| `{{REPORT_DATE}}` | 报告日期 |
| `{{UPDATE_TIME}}` | 更新时间 |
| `{{TOTAL_NEWS}}` | 总消息数 |
| `{{WATCH_COUNT}}` | 关注标的相关消息数 |
| `{{BREAKING_COUNT}}` | 重大消息数 |
| `{{POLICY_COUNT}}` | 政策动态数 |
| `{{TECH_COUNT}}` | 技术/市场消息数 |
| `{{NEWS_FEED}}` | 所有新闻条目 HTML（按时间分组） |

**输出路径**：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察\{产业名}_24h快讯看板_{YYYY-MM-DD}.html`

### B6. 交互功能

1. **筛选按钮**：全部消息 / ⭐关注标的 / 🔴重大消息 / 📋政策 / 📊市场公司 / 🔬技术
2. **点击跳转**：点击任意新闻卡片 → 新标签页打开原始来源链接
3. **底角浮动指示器**：实时显示关注标的消息统计
4. **粒子背景**：与产业全景看板一致的 dark-tech 主题
