---
name: weibo-radar
description: 微博雷达 — 生成微博文案与配图、监控关注博主最新微博并弹窗提醒、分析指定时间段博主观点并输出 HTML 报告。触发词：写微博、微博文案、生成配图、看看博主、微博监控、博主观点、微博分析、添加博主、微博雷达、微博日报、博主最近说了什么。
model: deepseek-v4-flash
---

# 微博雷达（Weibo Radar）

本地微博内容工作台。**只做微博内容与观点归纳，不做个股基本面/估值分析**；涉及 A 股/产业深度分析请转 `buddy_stock`。

## 入口

所有操作走同一 CLI（路径含空格，必须加引号）：

```bash
py "C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\weibo_radar\cli.py" <命令>
```

数据：`weibo_radar\data\radar.db`；报告：`stock_platform\报告\微博雷达\`；日志：`weibo_radar\logs\radar.log`。

## 命令速查

| 目标 | 命令 |
|---|---|
| 采集自检 | `probe [uid]` |
| 扫码登录（历史翻页） | `login` |
| 添加博主 | `blogger add 昵称/UID/主页链接` |
| 名单 | `blogger list` |
| 抓最新 | `fetch --uid all` 或 `fetch --uid 昵称 --pages 3` |
| 检查+摘要+弹窗 | `watch --once`（加 `--force` 忽略活跃时段） |
| 日报 | `digest --open` |
| 区间分析 | `analyze --bloggers 博主A,博主B --from 2026-10-01 --to 2026-11-29 --open` |
| 写微博草稿 | `gen-post --topic "主题" --style 犀利 --with-card` |
| 九宫格 | `gen-post ... --grid 6` |
| 重做配图 | `gen-card --draft 1 --grid 6` |
| 工作台 | `web` → http://127.0.0.1:8795 |

## 工作流

### 1) 写微博（默认只出草稿）

1. 问清主题、角度、长度；不确定就按「中 / 犀利 / 结合持仓」默认。
2. 运行 `gen-post`，把正文、话题标签、配图路径给用户。
3. 打开 `out\cards\draft_<id>\preview.html`（或让用户在工作台「草稿」页查看）。
4. **明确说明：不会自动发布**；复制文案/下载配图后由用户手动发。

### 2) 监控博主

1. 先 `blogger add`；若搜到多个候选，向用户确认 UID。
2. `fetch --uid all` 建立基线；首次不提醒。
3. 日常由定时任务每 30 分钟运行 `watch --once`，有重要动态时右下角弹窗。
4. 若用户要看最新：`fetch` 后在工作台「微博流」按博主/重要度筛选。

### 3) 区间分析报告

1. 确认博主已在名单、日期区间合理；未登录时先说明“只能覆盖最近一页”，建议 `login.bat`。
2. 运行 `analyze`；报告会写入 `stock_platform\报告\微博雷达\`，并出现在交易工作台报告中心（重启平台后）。
3. 向用户汇报 3–5 条核心结论 + **📌持仓影响**（工具已强制生成 24 只持仓对照表）。
4. 提醒：观点归纳不构成投资建议；关键判断回看原微博。

### 4) 登录

- 运行 `login.bat` 或 `cli.py login`；独立 Edge 窗口扫码。
- Cookie 保存在 `%LOCALAPPDATA%\WeiboRadar\edge_profile`，**不上传、不写日志**。
- 登录后历史翻页才可用；日常监控仍可匿名。

## 重要边界

- **禁止自动发微博**、禁止模拟点赞/评论/转发；只生成草稿。
- 只采集公开微博，低频（每博主每天 ≤30 页）、不转载他人内容。
- 不要把微博观点直接当投资建议；报告必须带数据覆盖说明与风险提示。
- 运行 `analyze` / `gen-post` 时不要让子进程调用 `buddy_stock`；这些是社交内容任务。

## 详细文档

- `references/api.md` — 微博接口、432、翻页、长文、图片
- `references/cards.md` — 4 套卡片样式与尺寸
- `references/report.md` — 报告章节、持仓影响规则、ECharts
- `references/ops.md` — 安装、定时任务、排障、隐私
- `references/prompts.md` — 摘要/周度/报告/文案的 JSON 契约与版本
