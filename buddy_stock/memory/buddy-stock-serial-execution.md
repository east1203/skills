---
name: buddy-stock-serial-execution
description: buddy_stock skill 精准限流策略（卡Python/放网络），含回滚指南
metadata: 
  node_type: memory
  type: project
  originSessionId: 1aa6c4b8-0371-43da-ab58-faff7762ed6d
---

# buddy_stock 精准限流策略

## 问题

执行 `/buddy_stock` 相关命令（尤其 `/analyze` 分析个股）时电脑死机。

## 根因

三重叠加导致内存耗尽：

1. **Python 子进程爆炸** — 模型同时启动 3-4 个 Python 脚本，每个 `import pandas` 吃 500MB-1GB
2. **上下文膨胀** — `Read()` 加载 4000+ 行 reference + 130KB HTML 模板到上下文
3. **OneDrive 同步** — 报告保存触发实时同步

## 策略：精准限流，不搞一刀切

**核心原则：卡 Python（内存杀手），放网络（不吃内存）。**

- Python `import pandas` = 500MB-1GB/进程 → 必须严格串行
- WebSearch/WebFetch = 纯网络 I/O → 几乎不吃本地内存，可适度并行

## 修改日期

2026-06-20

## 修改的 7 个文件

| 文件 | 改动 |
|------|------|
| `SKILL.md` | 新增「🧠 资源控制」块（Python严格串行/WebSearch≤4/WebFetch≤3/禁止加载HTML模板） |
| `commands/compare.md` | 「并行获取」→「合并为一个Python脚本串行」 |
| `commands/industry.md` | 「并行5维度」→「WebSearch可≤4并行，Python禁止并行」 |
| `commands/quick.md` | 「并行获取」→「合并到一个脚本串行」 |
| `commands/info.md` | 「并行搜索」→「可≤4并行WebSearch，Python禁止并行」 |
| `references/industry-insight.md` | 「并行多源采集」→「WebSearch可≤4并行，Python禁止并行」 |
| `references/industry-workflow.md` | 「并行搜索」→「可≤4并行，Python/Bash禁止并行」 |

## 关键限制值

| 资源 | 限制 | 原因 |
|------|:---:|------|
| **Bash/Python** | **严格 1 个** | `import pandas` = 500MB-1GB 内存，串行=保命 |
| 数据查询 | 合并到 1 个脚本 | 减少 import 次数 |
| WebSearch | ≤4 并行 | 网络 I/O，不吃内存 |
| WebFetch | ≤3 并行 | 网络 I/O，不吃内存 |
| HTML 模板 | 禁止 Read | 130KB 撑大上下文 |

## 如何回滚

搜 `Python 禁止并行` 和 `Bash/Python 严格串行` 定位所有改动点，逆向改回即可。

核心原则：如果换了 32GB+ 内存的机器，可以把 Python 并行放宽到 2-3 个，其余不用动。
