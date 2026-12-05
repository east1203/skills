# 微博配图

## 尺寸

| 类型 | 尺寸 | 用途 |
|---|---|---|
| 单图 | 1080×1440（3:4） | 观点卡/复盘卡，信息流占位大 |
| 九宫格 | 1080×1080 × 3/6/9 张 | 长观点拆页，微博九宫格友好 |

## 四套样式

1. **dark-tech**：深空黑 + 青绿光晕 + 网格，标题大、要点编号。默认。
2. **light-minimal**：米白纸感 + 红棕强调 + 大引号，适合金句/摘录。
3. **data-chart**：深蓝底 + KPI + 内联 SVG 折线/柱状图，适合带数据的观点。
4. **grid**：1080 方图，封面 + 每点一张 + 结论/风险/跟踪/来源，最多 9 张。

模板：`assets/card.html`（Jinja2，系统字体，无外链）。
截图：Playwright + 系统 Edge，`channel="msedge"`，无需下载内核。

## 内容限制（模板会自动截断）

- 标题 ≤18–28 字（单图 28、格图 16）
- 副标题 ≤40–56 字
- 要点 3–5 条：`text` ≤16 字，`sub` ≤36 字
- 图表：`labels` 与 `values` 等长，≥2 点；没有可靠数据时 LLM 必须返回 `type:"none"`

## 命令

```bash
py cli.py gen-post --topic "存储涨价" --style 犀利 --with-card
py cli.py gen-post --topic "存储涨价" --grid 6
py cli.py gen-card --draft 1 --grid 9
```

输出：`weibo_radar\out\cards\draft_<id>\`
- 单图：`card.png`
- 格图：`01.png`…`09.png`
- 预览：`preview.html`（复制文案/下载/重做）

## 注意

- 卡片页脚固定标注日期与“公开信息整理”；带数据图时加“数据以原始来源为准”。
- 不做 AI 生图；所有配图都是本地 HTML 渲染，零外部图片依赖（可选内嵌 base64）。
- 4096px 以上长图在 Chromium 截图会不稳定；本工具固定 1080×1440。
