# LLM 契约与版本

## 后端

- 优先直连 Anthropic 兼容端点（读取 `~/.claude/settings.json` 的 `ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN`，不打印密钥）。
- 失败回退 `claude -p --output-format json --tools "" --max-turns 2`。
- 固定 system 前缀 + 变量放 user JSON，利用 DeepSeek 前缀缓存。
- 预算：`llm.daily_budget`（默认 150 次/天）；每轮 `max_summaries_per_run`（默认 40）。

## 摘要（PROMPT_VER=2026-11-29.2）

输入：
```json
{"holdings":[{"code":"","name":"","sector":""}],
 "posts":[{"mid":"","blogger":"","time":"","text":"≤1200字","reposts":0,"comments":0,"likes":0,"is_retweet":false}]}
```
输出：
```json
{"items":[{"mid":"","importance":"high|medium|low","score":0,
 "headline":"≤30字","summary":"≤80字","tags":[""],
 "entities":{"stocks":[],"industries":[]},"holdings_hit":[],"stance":"看多|看空|中性|不确定"}]}
```
- 模型偶尔给 0–100 分：自动 /10 压到 0–10。
- 最终分 = importance 基准分 + 0.3×模型分（防止低优先级被模型打高分）。
- 缺失条目降级为规则摘要（`PROMPT_VER:rule`），下一轮自动重试。

## 周度（WEEK_SYSTEM）

```json
{"weeks":[{"week":"2026-W48","bullets":["≤40字"],
 "stance_changes":["由多转空…"],"focus":["板块/标的"]}]}
```

## 整体（FINAL_SYSTEM，FINAL_VER=2）

```json
{"conclusions":["3–5条"],"consensus":[""],"divergence":[""],
 "holdings_view":[{"name":"","view":"利好|利空|中性|信息不足","reason":"≤40字"}],
 "risks":[""]}
```

## 文案（DRAFT_SYSTEM）

```json
{"title":"","body":"","hashtags":[""],
 "alt_starts":["",""],
 "card_plan":{"title":"≤18字","subtitle":"≤40字",
   "points":[{"text":"≤16字","sub":"≤36字"}],
   "chart":{"type":"none|line|bar","labels":[],"values":[],"unit":""}},
 "publish_tips":"≤60字"}
```

## 规则

- 所有 prompt 都要求：只输出 JSON、不调用工具、不编造数据、不荐股。
- 改动 prompt 必须 bump `PROMPT_VER`/`FINAL_VER`，否则旧缓存不会失效。
- 输出过长会截断：摘要 max_tokens ≈ 520×batch+1400；整体 6000；文案 2600。
- `extract_json` 容错 Markdown 围栏；整体归纳若缺 `conclusions/holdings_view` 字段会判失败并走兜底。
