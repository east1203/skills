---
name: buddy-stock-unified-entry
description: buddy_stock 统一入口策略 — 所有 A 股/产业分析必须通过 buddy_stock 路由，禁止直接调用子 skill，保证系统提示前缀一致以最大化缓存命中
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6540c409-a453-41ef-809e-0e9db268d782
---

# buddy_stock 统一入口

## 规则

**所有 A 股/产业分析请求必须通过 `buddy_stock` skill 作为唯一入口。禁止直接调用 `company-analysis`、`stock-data-hub`、`industry-insight`、`a-stock-data` 等子 skill。**

## 原因

- `buddy_stock` SKILL.md 仅 2.5KB（vs 之前直接调用子 skill 时可能加载多份大型 SKILL.md）
- 所有分析 session 加载相同的前缀 → DeepSeek 自动缓存可跨 session 命中
- 缓存命中价格 $0.0036/1M vs 未命中 $0.435/1M（120 倍价差）

## 路由规则

详见 `buddy_stock` SKILL.md 的决策树：
- 个股深度 → `Skill("company-analysis")`
- 行情查询 → `Skill("stock-data-hub")`
- 产业洞察 → `Skill("industry-insight")`
- 多公司对比 → `Skill("company-analysis", 对比模式)`
- 赛道跟踪 → `/buddy info/add/info_list`

## 关联

- [[prompt-caching-optimization]]
- [[buddy-tool-auto-update]]
