# API 参考

## KnowledgeBase 类

```python
from kb_core import KnowledgeBase

kb = KnowledgeBase(base_path=None)
# base_path: 知识库根目录，默认 ~/.workbuddy/knowledge-base
```

### 方法

#### save_knowledge()

保存知识到知识库。

```python
result = kb.save_knowledge(
    content: str,           # 知识内容
    title: str = None,      # 标题，默认取内容前50字符
    tags: List[str] = None, # 标签列表
    tier: str = "memory",   # 层级: cache/memory/archive
    source: str = "manual", # 来源
    source_path: str = None # 来源路径
) -> Dict
```

**返回值**:
```json
{
    "id": "kb_20240115_abc123",
    "title": "标题",
    "tags": ["标签1", "标签2"],
    "tier": "memory",
    "file_path": "/path/to/file.md"
}
```

#### search()

搜索知识。

```python
results = kb.search(
    query: str,             # 搜索关键词
    tags: List[str] = None, # 标签过滤
    tier: str = None,       # 层级过滤
    limit: int = 10         # 返回数量
) -> List[Dict]
```

**返回值**:
```json
[
    {
        "id": "kb_20240115_abc123",
        "title": "标题",
        "content": "完整内容",
        "summary": "摘要",
        "tags": "标签1,标签2",
        "tier": "memory",
        "access_count": 5,
        ...
    }
]
```

#### get_stats()

获取知识库统计。

```python
stats = kb.get_stats() -> Dict
```

**返回值**:
```json
{
    "tier_cache": 15,
    "tier_memory": 42,
    "tier_archive": 28,
    "total": 85,
    "tags_count": 23,
    "sessions_count": 12
}
```

#### save_session()

保存会话。

```python
session_id = kb.save_session(
    title: str,             # 会话标题
    summary: str,           # 会话摘要
    details: Dict = None    # 额外详情
) -> str
```

#### list_tags()

列出所有标签。

```python
tags = kb.list_tags() -> List[Dict]
```

**返回值**:
```json
[
    {"name": "Python", "count": 15},
    {"name": "编程", "count": 12},
    ...
]
```

#### move_tier()

移动知识到不同层级。

```python
success = kb.move_tier(
    kb_id: str,             # 知识ID
    new_tier: str           # 目标层级: cache/memory/archive
) -> bool
```

---

## SessionManager 类

```python
from kb_session import SessionManager

sm = SessionManager(base_path=None)
```

### 方法

#### start_session()

开始新会话。

```python
session_id = sm.start_session(user_id: str = "default") -> str
```

#### add_message()

添加消息。

```python
sm.add_message(
    role: str,              # "user" 或 "assistant"
    content: str,           # 消息内容
    metadata: Dict = None   # 额外元数据
)
```

#### add_file_created()

记录创建的文件。

```python
sm.add_file_created(
    file_path: str,         # 文件路径
    description: str = ""   # 描述
)
```

#### add_knowledge_saved()

记录保存的知识。

```python
sm.add_knowledge_saved(
    kb_id: str,             # 知识ID
    title: str,             # 标题
    tags: List[str]         # 标签
)
```

#### generate_summary()

生成会话摘要。

```python
summary = sm.generate_summary() -> str
```

#### end_session()

结束会话。

```python
result = sm.end_session(auto_archive: bool = True) -> Dict
```

#### load_recent_context()

加载最近的会话上下文。

```python
contexts = sm.load_recent_context(count: int = 3) -> List[Dict]
```

---

## 命令行接口

### kb_core.py

```bash
# 保存知识
python kb_core.py save "<content>" [title] [tags] [tier]

# 搜索
python kb_core.py search "<query>" [tags] [tier] [limit]

# 统计
python kb_core.py stats

# 标签
python kb_core.py tags

# 会话保存
python kb_core.py session-save "<title>" "<summary>"

# 层级移动
python kb_core.py move-tier <id> <new_tier>
```

### kb_importer.py

```bash
# 导入PDF
python kb_importer.py pdf /path/to/file.pdf

# 导入Word
python kb_importer.py docx /path/to/file.docx

# 导入图片 (OCR)
python kb_importer.py image /path/to/image.png

# 分析代码仓库
python kb_importer.py repo /path/to/repo

# 抓取网页
python kb_importer.py url https://example.com
```

### kb_session.py

```bash
# 开始会话
python kb_session.py start [user_id]

# 添加消息
python kb_session.py add-message <role> <content>

# 记录文件
python kb_session.py add-file <path> [description]

# 记录知识
python kb_session.py add-knowledge <kb_id> <title> [tags]

# 结束会话
python kb_session.py end

# 最近上下文
python kb_session.py recent [count]

# 当前会话
python kb_session.py current
```
