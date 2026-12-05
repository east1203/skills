---
name: buddy_tool
description: |
  实用工具箱 — 集成微信文章读取、A股数据中枢、及未来更多工具。
  支持统一 JSON args 调用，供其他 skill 或直接使用。
  触发词：读取微信文章、微信文章内容、公众号文章、查行情、搜研报、股票数据、
  资金流向、北向资金、龙虎榜、buddy_tool、工具箱
---

# Buddy Tool — 实用工具箱

## 概述

统一工具箱，整合多种实用能力。每个工具通过 `action` 参数独立调用，返回结构化数据。可被其他 skill（如 `company-analysis`、`buddy_stock`）调用，也可直接使用。

**设计原则：**
- **零外部依赖** — 优先使用 curl / Node.js / Python 标准库
- **自包含** — 所有代码内嵌在本文件中，无需外部脚本
- **可扩展** — 新增工具只需在本文末尾追加
- **自动进化** — 每次 Claude 对话中蒸馏出可复用的工具/脚本/方法时，自动追加到本 skill

---

## 🔄 自动进化机制

**规则：** Claude 在对话过程中，当发现以下模式时，应主动将工具/方法沉淀到本 skill：

| 触发场景 | 示例 |
|----------|------|
| 成功解决一个通用问题 | 微信文章读取、反爬绕过、数据格式转换 |
| 复用的代码片段 | API 调用模板、数据解析函数、批量处理脚本 |
| 踩坑后验证通过的经验 | 数据源字段差异、编码问题、平台限制 |
| 用户明确要求记住的方法 | "把这个方法记下来" → 直接更新此文件 |

**更新规范：**
1. 在"工具清单"表中新增一行
2. 在文件末尾追加完整 Tool 文档（`# Tool N: <工具名>`）
3. 更新底部"版本历史"
4. 每个 Tool 文档必须包含：概述 / 参数 / 完整可执行代码 / 踩坑记录
5. 代码片段标注语言类型（bash/python/javascript/sql 等）以便直接复制执行

**⚡ 批量更新规则（缓存友好）：**
- **不要每次对话后立即更新** → 将待沉淀的工具/方法先记录到 `~/.claude/projects/C--Users-dongyongkang/memory/` 目录下的 `pending-buddy-tool-updates.md`
- **每周集中批量更新一次** → 将本周积累的所有待沉淀工具一次性追加到本 skill
- 例外：用户明确说「立刻更新 buddy_tool」时立即更新

---

## 工具清单

| action | 工具名 | 说明 |
|--------|--------|------|
| `wechat_reader` | 微信文章读取 | 读取微信公众号文章，支持 UA 伪装绕过反爬 |
| `wechat_reader_alt` | 微信文章读取（备选） | 通过镜像站/第三方服务获取文章 |
| `stock_data_hub` | A股数据中枢 | 统一转发至 `stock-data-hub` skill（行情/财报/研报/信号/资金/基础信息） |

---

## 统一入口：args JSON 格式

```json
{
  "action": "<工具名>",
  "...工具相关参数..."
}
```

调用示例（通过 Skill tool）：
```
Skill("buddy_tool", args='{"action": "wechat_reader", "url": "https://mp.weixin.qq.com/s/xxxxx"}')
```

---

# Tool 1: wechat_reader — 微信文章读取

## 概述

读取微信公众号文章（`mp.weixin.qq.com`）内容。微信文章通过反爬机制保护，本工具提供经过实战验证的读取方案。

## 核心原理

微信公众号文章的反爬机制主要包括：
1. **User-Agent 检测** — 检查请求是否来自微信客户端
2. **JS 动态渲染** — 正文存储在 JS 变量中，需解析提取
3. **IP 频率限制** — 高频请求触发风控

### 完整步骤

```
① UA 伪装（curl + MicroMessenger UA）
    ↓
② 获取完整 HTML（3MB 左右，正文在 JS 变量中）
    ↓
③ 提取 content_noencode 变量（hex 转义字符串）
    ↓
④ Node.js 解码（\x → 字符 → 去 HTML 标签 → 纯文本）
    ↓
⑤ 输出正文内容
```

## 实战方法

### Step 1: 获取页面 HTML（curl + UA 伪装）

```bash
curl -sL --max-time 15 \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.34(0x16082222) NetType/WIFI Language/zh_CN" \
  "https://mp.weixin.qq.com/s/<文章ID>" \
  -o /tmp/wechat_article.html
```

**关键点：**
- UA 中必须包含 `MicroMessenger` 关键字 — 这是绕过微信反爬的核心
- 不要频繁请求，建议间隔 2-5 秒
- 单篇文章 HTML 约 3MB，大部分是 JS 和样式

### Step 2: 提取标题和元信息

```bash
# 提取文章标题
grep -oP "var msg_title = '[^']*'" /tmp/wechat_article.html
# 输出示例: var msg_title = '华泰 | 机械：AI服务器测试电源或迎国产替代机遇'

# 提取公众号名称
grep -oP "nickname = '[^']*'" /tmp/wechat_article.html | head -1
```

### Step 3: 解码正文内容（Node.js）

WeChat 将正文内容以 hex 转义字符串存储在 `content_noencode` JS 变量中（如 `\x3c` = `<`，`\x22` = `"`）。

```javascript
// 解码微信文章 body
const fs = require('fs');
const html = fs.readFileSync('/tmp/wechat_article.html', 'utf8');

// 1. 提取 content_noencode 变量值
const match = html.match(/content_noencode:\s*'([^']*)'/);
if (!match) { console.log('No content_noencode found'); process.exit(1); }

// 2. 解码 hex 转义 (\x3c -> <, \x22 -> ", etc.)
const decoded = match[1].replace(/\\x([0-9a-fA-F]{2})/g, (_, hex) =>
    String.fromCharCode(parseInt(hex, 16))
);

// 3. 解码 unicode 转义
const decoded2 = decoded.replace(/\\u([0-9a-fA-F]{4})/g, (_, hex) =>
    String.fromCharCode(parseInt(hex, 16))
);

// 4. 去 HTML 标签，提取纯文本
const text = decoded2
    .replace(/<[^>]+>/g, '\n')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&nbsp;/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .split('\n')
    .map(l => l.trim())
    .filter(l => l.length > 0)
    .join('\n');

console.log(text);
```

**执行：**
```bash
cat /tmp/wechat_article.html | node -e "<以上脚本>"
```

### Step 4: 完整一键脚本

```bash
# 一键读取微信文章，输出纯文本
read_wechat() {
  local url="$1"
  local tmp="/tmp/wechat_article.html"
  
  echo "[1/3] 获取页面..."
  curl -sL --max-time 15 \
    -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.34(0x16082222) NetType/WIFI Language/zh_CN" \
    "$url" -o "$tmp"
  
  if [ ! -s "$tmp" ]; then
    echo "获取失败，页面为空"
    return 1
  fi
  
  echo "[2/3] 提取标题..."
  local title=$(grep -oP "var msg_title = '\K[^']*" "$tmp" 2>/dev/null | head -1)
  local nickname=$(grep -oP "nickname = '\K[^']*" "$tmp" 2>/dev/null | head -1)
  echo "标题: $title"
  echo "来源: $nickname"
  
  echo "[3/3] 解码正文..."
  echo "=========================================="
  cat "$tmp" | node -e "
    const readline = require('readline');
    const rl = readline.createInterface({ input: process.stdin });
    let all = '';
    rl.on('line', line => { all += line + '\n'; });
    rl.on('close', () => {
      const match = all.match(/content_noencode:\s*'([^']*)'/);
      if (!match) { console.log('未找到正文'); process.exit(1); }
      const decoded = match[1].replace(/\\\\x([0-9a-fA-F]{2})/g, (_, hex) =>
        String.fromCharCode(parseInt(hex, 16))
      );
      const text = decoded
        .replace(/<[^>]+>/g, '\n')
        .replace(/&amp;/g, '&')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&quot;/g, '\"')
        .replace(/&#39;/g, \"'\")
        .replace(/&nbsp;/g, ' ')
        .replace(/\n{3,}/g, '\n\n')
        .split('\n')
        .map(l => l.trim())
        .filter(l => l.length > 0)
        .join('\n');
      console.log(text);
    });
  " 2>/dev/null
}

# 使用
read_wechat "https://mp.weixin.qq.com/s/HB5Fons4KJjPYhhQoFaS8g"
```

---

## 常见问题与备选方案

### Q1: UA 伪装被识破怎么办？

微信可能不时更新反爬策略。备选方案（按优先级）：

| 优先级 | 方案 | 难度 | 说明 |
|--------|------|------|------|
| 1 | **镜像站搜索** | 低 | 搜索 `site:53ai.com 文章标题` 或 `site:ibos.cn 文章标题`，部分文章会被镜像站收录 |
| 2 | **wechat-download-api** | 中 | GitHub 开源项目，需 Docker + 公众号扫码登录，最稳定 |
| 3 | **WeSpy-TS** | 低 | `npx wespy-ts "<URL>"` 一键提取，基于 Playwright |
| 4 | **浏览器插件** | 极低 | Chrome 商店搜"微信公众号采集助手"，手动保存 |
| 5 | **手动复制粘贴** | 零 | 在微信中打开文章 → 全选复制 → 粘贴给 AI |

### Q2: 如何找到微信文章的真实 URL？

微信文章的 URL 格式固定：`https://mp.weixin.qq.com/s/<随机字符串>`

**获取方式：**
- 微信中打开文章 → 右上角 `···` → 复制链接
- PC 微信中打开文章 → 右键 → 复制链接
- 搜一搜中找到文章 → 复制链接

### Q3: 为什么 curl 能拿到 HTML 但 Node.js 解析不到正文？

可能原因：
1. **文章格式不同** — 部分旧文章不用 `content_noencode` 变量，改用 `msg_content` 或直接在 `#js_content` div 中
2. **页面被重定向** — 检查 curl 是否返回了"请在微信客户端打开"的提示页

**调试方法：**
```bash
# 检查 HTML 大小（正常应该 2-3MB）
wc -c /tmp/wechat_article.html

# 搜索正文标识
grep -c 'content_noencode\|rich_media_content\|js_content' /tmp/wechat_article.html

# 如果文件只有几KB，说明被拦截了，返回的是提示页
head -20 /tmp/wechat_article.html
```

---

# Tool 2: stock_data_hub — A股数据中枢

## 概述

此为 `stock-data-hub` skill 的统一转发入口。所有股票数据查询通过此工具中转，方便统一管理和扩展。

## 用法

通过 `action: "stock_data_hub"` + `sub_action` 参数调用，等价于直接调用 `stock-data-hub`。

```json
{
  "action": "stock_data_hub",
  "sub_action": "<stock-data-hub 的 action 名>",
  "...其他 stock-data-hub 参数..."
}
```

**调用方式：** 直接通过 `Skill` tool 转发至 `stock-data-hub`：
```
Skill("stock-data-hub", args='<原始 args 去掉 action 字段>')
```

**完整能力清单**：所有 sub_action、参数、数据格式详见 `stock-data-hub` SKILL.md 的动作清单（28 个端点，6 大数据域）。

**调用示例：**
```
# 查实时行情
Skill("buddy_tool", args='{"action": "stock_data_hub", "sub_action": "realtime_quote", "code": "688017"}')
# 搜研报
Skill("buddy_tool", args='{"action": "stock_data_hub", "sub_action": "reports_by_topic", "keywords": ["AI服务器"]}')
# 并行：日K线 + 利润表
Skill("buddy_tool", args='{"action": "stock_data_hub", "sub_action": "daily_kline", "code": "688017", "limit": 60}')
```

**数据源可靠性排序**：stock-data-hub > 腾讯财经 > 东财数据中心 > 百度/同花顺

---

## 扩展指南

新增工具时，在本文追加以下结构：

```markdown
---

# Tool N: <工具名> — <一句话描述>

## 概述
...

## 参数
| 参数 | 必需 | 说明 |
|------|------|------|

## 实现
\`\`\`bash / python / javascript
...
\`\`\`
```

并更新顶部"工具清单"表格即可。

---

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| 1.0 | 2026-06-14 | 初始版本：微信文章读取 + A股数据中枢转发 |
| 1.1 | 2026-06-14 | 新增自动进化机制：对话中蒸馏的工具自动沉淀到此 skill |
| 1.2 | 2026-06-20 | 缓存优化：改为每周批量更新模式，待沉淀工具先写入 pending-buddy-tool-updates.md |
