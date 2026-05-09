# 知识库使用指南

## 快速开始

### 首次使用

知识库会在 `~/.workbuddy/knowledge-base/` 自动创建以下结构：

```
knowledge-base/
├── cache/          # L1 热数据层 (高频访问)
├── memory/          # L2 温数据层 (中频访问)  
├── archive/         # L3 冷数据层 (低频/归档)
├── sessions/        # 会话历史
│   ├── current/
│   └── history/
├── tags/            # 标签索引
├── index.db         # SQLite索引
└── config.yaml      # 配置
```

---

## 命令参考

### 保存知识

```
/kb-save <内容> [标签] [层级]
```

**示例**:
```
/kb-save 这是一个Python异步编程的示例，展示async/await用法 Python,异步,编程 cache
/kb-save 用户偏好使用暗色主题 界面,偏好 memory
/kb-save 2023年的项目架构设计 架构,历史 archive
```

### 搜索知识

```
/kb-search <关键词> [标签] [层级]
```

**示例**:
```
/kb-search Python装饰器
/kb-search 客户沟通 标签:商务
/kb-search 缓存知识 层级:cache
```

### 会话管理

```
/kb-session-save [标题]    # 保存当前会话
/kb-session-load <日期>   # 加载历史会话
```

### 标签管理

```
/kb-tag list              # 列出所有标签
/kb-tag add <ID> <标签>   # 添加标签
/kb-tag stats             # 标签统计
```

### 层级管理

```
/kb-tier stats            # 显示各层统计
/kb-tier promote <ID>    # 提升到更热层
/kb-tier demote <ID>      # 降级到更冷层
```

### 快速命令

```
/kb           # 显示知识库概览
/kb recent    # 最近访问的知识
/kb top       # 最常用的知识
```

---

## 导入不同格式

### 网页
```
/kb-import https://example.com/article 标签:技术
```

### PDF
```
/kb-import /path/to/document.pdf 标签:文档
```

### Word
```
/kb-import /path/to/report.docx 标签:报告
```

### 图片 (OCR)
```
/kb-import /path/to/screenshot.png 标签:截图
```

### 代码仓库
```
/kb-import /path/to/repo 标签:代码
```

---

## 层级说明

| 层级 | 用途 | 访问频率 | 自动升级条件 |
|------|------|----------|--------------|
| **Cache** | 常用知识、配置、习惯 | 频繁 | 访问>10次 |
| **Memory** | 参考知识、项目信息 | 中等 | 访问3-10次 |
| **Archive** | 历史积累、长尾知识 | 偶尔 | 访问<3次 |

---

## 自动行为

### 会话结束时
1. 自动生成会话摘要
2. 保存到 `sessions/history/`
3. 提取可复用知识存入对应层级
4. 更新访问频率统计

### 知识热力追踪
系统自动跟踪访问频率：
- 高频知识 → 自动保留在Cache
- 低频知识 → 自动归档到Archive
- 用户可手动调整层级

---

## 最佳实践

1. **即时保存**: 遇到重要的信息立即用 `/kb-save` 保存
2. **标签简洁**: 每个知识3-5个相关标签
3. **层级合理**: 
   - Cache: 每天使用的配置、习惯
   - Memory: 项目架构、业务规则
   - Archive: 历史决策、归档内容
4. **定期整理**: 每月检查归档层，清理无用内容
5. **会话摘要**: 重要对话后使用 `/kb-session-save` 保存
