---
name: buddy_tool
description: |
  实用工具箱 — 集成微信文章读取及未来更多工具。
  支持统一 JSON args 调用，供其他 skill 或直接使用。
  触发词：读取微信文章、微信文章内容、公众号文章、buddy_tool、工具箱
model: deepseek-v4-flash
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

### 完整步骤（5步）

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

**核心实现要点**：
- UA 必须包含 `MicroMessenger` 关键字（绕过微信反爬的核心）
- 正文存储在 `content_noencode` JS 变量中（hex 转义），需要 Node.js 解码
- 不要频繁请求，建议间隔 2-5 秒

**一键执行**（详细代码见 `references/wechat-reader-full.md`）：
```bash
read_wechat() {
  local url="$1"
  curl -sL --max-time 15 \
    -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.34(0x16082222) NetType/WIFI Language/zh_CN" \
    "$url" -o /tmp/wechat_article.html
  grep -oP "var msg_title = '\K[^']*" /tmp/wechat_article.html
  cat /tmp/wechat_article.html | node -e "
    const fs=require('fs'); const html=fs.readFileSync('/dev/stdin','utf8');
    const m=html.match(/content_noencode:\s*'([^']*)'/);
    if(!m){console.log('未找到正文');process.exit(1);}
    console.log(m[1].replace(/\\\\x([0-9a-fA-F]{2})/g,(_,h)=>String.fromCharCode(parseInt(h,16)))
      .replace(/<[^>]+>/g,'\n').replace(/&amp;/g,'&').replace(/&lt;/g,'<')
      .replace(/&gt;/g,'>').replace(/&quot;/g,'\"').replace(/&nbsp;/g,' ')
      .split('\n').map(l=>l.trim()).filter(l=>l).join('\n'));
  "
}
```

**备选方案（按优先级）：**
1. 镜像站搜索 `site:53ai.com` 或 `site:ibos.cn`
2. wechat-download-api（GitHub 开源，需 Docker + 扫码）
3. `npx wespy-ts "<URL>"`（基于 Playwright）
4. 微信中手动复制粘贴

> 完整踩坑记录、调试方法、Node.js 备用脚本 → `references/wechat-reader-full.md`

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
| 1.0 | 2026-06-14 | 初始版本：微信文章读取 |
| 1.1 | 2026-06-14 | 新增自动进化机制：对话中蒸馏的工具自动沉淀到此 skill |
| 1.3 | 2026-06-20 | 移除 stock_data_hub 工具（数据查询统一走 buddy_stock → stock-data-hub，不再经过 buddy_tool 转发） |
