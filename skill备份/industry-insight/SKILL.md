---
name: industry-insight
description: 通用产业洞察 — 集成腾讯财经实时行情(PE/PB/市值)+东财研报(评级+EPS预测)，从多权威信息源采集数据，按产业上下游/细分赛道分类整合，生成可交互 HTML 网页看板(SPA面板架构+公司弹窗详情+PE列)。护眼暖色深色主题。支持任意产业，预定义框架+AI动态扩展。
---

# 通用产业洞察 Skill

## 触发词

| 模式 | 触发词示例 |
|------|-----------|
| 分析产业 | 「分析 AI 产业」「半导体行业全景」「新能源汽车产业链分析」 |
| 生成看板 | 「生成新能源产业看板」「更新医药行业报告」 |
| 快速查询 | 「XX 行业最近有什么动态」「XX 产业政策汇总」 |
| 24h 快讯 | 「生成 AI 产业 24h 快讯看板」「XX 产业今天有什么消息」 |

**如触发词匹配「24h / 快讯 / 今天」**，走「工作流 B：24h 快讯看板」；否则走「工作流 A：产业全景洞察」。

---

## 工作流 A：产业全景洞察

### Step 0: 本地研报优先（如有）

若用户提供了研报目录→先用 Python PyPDF2 提取 3-5 份核心研报的前 5-8 页，提炼量化指数、里程碑事件、逻辑转变等增量洞察，以「📖 研报深度洞察」标注块嵌入对应赛道。研报是增量而非替代——不能跳过 Web 搜索。

### Step 1: 确认产业框架

1. 查找预定义框架 → `references/industries.md`
2. 若无预定义 → WebSearch「{产业名} 产业链 上下游 细分赛道」动态生成
3. 确认：产业名称/产业链环节/细分赛道/代表公司（每个赛道 3-5 家）

### Step 2: 并行多源采集（5 维度）

每个维度 ≥2 个来源交叉验证，每条信息 80-150 字，注明来源 URL。

| 维度 | 搜索词模板 | 来源 |
|------|----------|------|
| 🇨🇳 政策与监管 | `{产业名} 政策 2025 2026 国务院 工信部` | gov.cn, miit.gov.cn, 新华社 |
| 📊 行业数据与统计 | `{产业名} 市场规模 增长率 2025 2026` | stats.gov.cn, Wind, 东财 |
| 🔬 技术变革与趋势 | `{产业名} 技术突破 最新进展 2025 2026` | 财联社, 路透社, 科技媒体 |
| 🏢 公司动态与竞争 | `{产业名} 上市公司 龙头 最新动态 2025 2026` | 东财, 同花顺, Wind |
| 🔗 产业链与生态 | `{产业名} 产业链 上下游 供应链 2025 2026` | 财联社, 东财, Wind |

涉及 A 股公司时可选调用 `stock-data-hub` skill 获取行情和研报数据。

### Step 3: 整合与分类（6 层深度，不可省略）

```
📊 赛道 N: {赛道名}

🔵 一、产业定位与重要性 — 战略地位 + 驱动逻辑链条
  【如有本地研报】附「📖 研报深度洞察」标注块

🔵 二、市场体量与用量 — 全球/中国规模($/¥, CAGR) + 具体用量 + 来源标注

🔵 三、产品零件/材料组成及价格趋势
  | 零部件 | 单台用量 | 单价 | 成本占比 | 核心供应商 | 国产化率 | 价格趋势 |

🔵 四、技术路线与竞争格局 — 主流路线+下一代方向+CR3/CR5市占率+国产vs外资

🔵 供需格局分析（⚖ 供给端 + 📈 需求端，2列卡片）
  - 供给端：产能利用率/新增产能/价格趋势/竞争格局
  - 需求端：出货量增速/下游驱动/新增长点/未来预期

🔵 核心公司分析（表格含PE/EPS/毛利率/评分）
  | 公司 | 赛道 | 核心竞争力 | PE(TTM) | 营收增速 | 评分 |
  PE(TTM) 必须使用腾讯财经实时数据

🔵 风险与展望（3列卡片）
  - ⚠ 短期风险 / 📈 中期趋势 / 🔮 长期展望（各≥3-4个要点）
```

### Step 4: 生成 HTML 看板（SPA 面板切换架构）

1. **生成完整 HTML**（不依赖外部模板）
2. **保存**：`C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\产业洞察\{产业名}_深度洞察_{YYYY-MM-DD}.html`
3. **打开预览**
4. **必须运行自动化验证脚本**（见下方），逐项确认无缺失后才能报告完成

#### 验证脚本（Python，生成后必跑）

```python
import re
content = open(r'输出文件路径.html', 'r', encoding='utf-8').read()

# 1. div 平衡
div_open = content.count('<div'); div_close = content.count('</div>')
print(f'1. Div平衡: {div_open}/{div_close} [{"OK" if div_open==div_close else "FAIL"}]')

# 2. 公司可点击性
rows = re.findall(r'<tr><td>(.*?)</td><td>', content)
missing_click = []
for r in rows:
    if re.search(r'[\(（]\d{6}[\)）]', r):
        name = re.sub(r'<[^>]+>', '', r)
        if 'onclick=' not in r:
            missing_click.append(name.strip())
print(f'2. 缺失co-click的公司: {missing_click if missing_click else "无"}')

# 3. companyData vs onclick 匹配
cd = re.findall(r'companyData\[\"([^\"]+)\"\]', content)
oc = re.findall(r\"openModal\\('([^']+)'\\)\", content)
oc_unique = list(set(oc))
missing_data = [o for o in oc_unique if o not in cd]
print(f'3. 缺失companyData: {missing_data if missing_data else "无"}')

# 4-5. 面板覆盖 + HTML闭合
panels = re.findall(r'id=\"panel-(\w+)\"', content)
print(f'4. 面板: {len(panels)}个 {panels}')
print(f'5. </html>闭合: {"OK" if "</html>" in content else "FAIL"}')

all_ok = div_open==div_close and not missing_click and not missing_data
print(f'\n=== {"ALL CHECKS PASSED" if all_ok else "FIX REQUIRED"} ===')
```

#### 面板结构

| 面板 ID | 导航标签 | 内容 |
|---------|---------|------|
| `panel-home` | Brand Logo | Hero 首页 |
| `panel-overview` | 📋 总览 | 产业全景：关键数字卡片 + 各赛道概览 |
| `panel-{sector}` | 赛道图标+名 | 6 层深度分析 |
| `panel-news24h` | 📡 快讯(红点) | 24h 消息看板 |

#### 公司弹窗（Modal）要求

每个核心公司可点击→弹出 Modal，含：
- 10 项核心指标：股价/PE(TTM)/PB/总市值/EPS/PEG/毛利率/目标价/上涨空间
- AI 综合建议（买入/持有/观望/卖出+理由）：**必须通过 stock-data-hub 获取实时估值后多因子计算**
- ✅优势 + ⚠️劣势 + ⚡催化剂
- 指标网格 4 列布局，AI 建议独占通栏高亮行
- Esc/点击X/点击蒙层关闭

#### 样式主题（护眼暖色深色）

```css
:root {
  --bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card-h:#22221d;
  --bd:#2a2a25;--bd-g:#3d3d35;
  --t:#d4cfc4;--t2:#9e9e90;--tm:#737368;
  --cyan:#5eaaa0;--purple:#9b8ec4;--green:#6b9e6b;--red:#d4756b;--gold:#d4a853;
}
```

粒子背景（Canvas, 60-100 粒子, 60fps, 暖琥珀色）、SPA 面板切换（250ms fade-in）、URL hash 同步。

> 完整 HTML 参考实现 → `assets/dashboard-template.html`
> 详细技术规范 → `references/detailed-workflow.md`

---

## AI 操作建议生成规范

通过多因子模型动态生成（不得硬编码）：

| 建议 | 触发条件 |
|------|---------|
| **买入 ✅** | 基本面≥8.0 + 目标空间>15% + PE<行业中枢 |
| **持有 📊** | 基本面≥7.0 + 目标空间>10% + 估值合理 |
| **观望 ⚠️** | PE极端(>100/亏损) / 近期跌停 / 基本面不明朗 |
| **卖出 ❌** | 接近目标价(空间<5%) / 估值泡沫 / 基本面恶化 |

---

## 数据源快速参考

详见 `references/sources.md`，核心映射：

| 信息类型 | 首选来源 | 备选 |
|---------|---------|------|
| 政策法规 | 国务院/工信部 | 新华社/证监会 |
| 行业统计 | 国家统计局/Wind | 同花顺 iwencai |
| 公司财务 | Wind/同花顺 | 东方财富 |
| 实时新闻 | 财联社/路透社 | 东财全球资讯 |
| 行业研报 | 东财 reportapi | iwencai |
| 公司行情 | mootdx/腾讯财经 | 百度股市通 |
