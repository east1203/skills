"""
知识库核心管理脚本
实现三层存储架构：Cache(热) / Memory(温) / Archive(冷)
"""
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any
import hashlib
import re

class KnowledgeBase:
    def __init__(self, base_path: str = None):
        if base_path is None:
            base_path = os.path.expanduser("~/.workbuddy/knowledge-base")
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # 创建三层目录
        (self.base_path / "cache").mkdir(exist_ok=True)
        (self.base_path / "memory").mkdir(exist_ok=True)
        (self.base_path / "archive").mkdir(exist_ok=True)
        (self.base_path / "sessions" / "current").mkdir(parents=True, exist_ok=True)
        (self.base_path / "sessions" / "history").mkdir(parents=True, exist_ok=True)
        (self.base_path / "tags").mkdir(exist_ok=True)
        
        # 初始化数据库
        self.db_path = self.base_path / "index.db"
        self._init_db()
        
        # 配置
        self.config_path = self.base_path / "config.yaml"
        self._init_config()
    
    def _init_db(self):
        """初始化SQLite索引数据库"""
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS knowledge (
                id TEXT PRIMARY KEY,
                title TEXT,
                content TEXT,
                summary TEXT,
                tags TEXT,
                source TEXT,
                source_path TEXT,
                tier TEXT DEFAULT 'memory',
                created_at TEXT,
                accessed_at TEXT,
                access_count INTEGER DEFAULT 0,
                file_path TEXT
            )
        ''')
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT,
                summary TEXT,
                created_at TEXT,
                file_path TEXT
            )
        ''')
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS tags (
                name TEXT PRIMARY KEY,
                count INTEGER DEFAULT 0
            )
        ''')
        
        c.execute('''
            CREATE INDEX IF NOT EXISTS idx_tags ON knowledge(tags)
        ''')
        
        c.execute('''
            CREATE INDEX IF NOT EXISTS idx_tier ON knowledge(tier)
        ''')
        
        conn.commit()
        conn.close()
    
    def _init_config(self):
        """初始化配置文件"""
        if not self.config_path.exists():
            config = {
                "tier_thresholds": {
                    "cache_max_access": 10,
                    "memory_max_access": 3
                },
                "auto_archive_days": 90,
                "default_tier": "memory",
                "max_cache_items": 100
            }
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
    
    def _generate_id(self, content: str) -> str:
        """生成唯一ID"""
        hash_val = hashlib.md5(content.encode()).hexdigest()[:12]
        return f"kb_{datetime.now().strftime('%Y%m%d')}_{hash_val}"
    
    def _extract_tags(self, content: str, manual_tags: List[str] = None) -> List[str]:
        """提取关键词作为标签"""
        words = re.findall(r'[\u4e00-\u9fa5]{2,}|[a-zA-Z]{3,}', content)
        keywords = list(set([w for w in words if len(w) >= 2]))[:5]
        tags = list(set((manual_tags or []) + keywords))
        return tags[:10]
    
    def _generate_summary(self, content: str, max_length: int = 200) -> str:
        """生成摘要"""
        if len(content) <= max_length:
            return content
        return content[:max_length] + "..."
    
    def save_knowledge(
        self,
        content: str,
        title: str = None,
        tags: List[str] = None,
        tier: str = "memory",
        source: str = "manual",
        source_path: str = None
    ) -> Dict[str, Any]:
        """保存知识到知识库"""
        kb_id = self._generate_id(content)
        
        if title is None:
            title = content[:50].split('\n')[0]
        
        summary = self._generate_summary(content)
        tags = self._extract_tags(content, tags)
        tags_str = ",".join(tags)
        
        tier_dir = self.base_path / tier
        file_path = tier_dir / f"{kb_id}.md"
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(f"---\n")
            f.write(f"id: {kb_id}\n")
            f.write(f"title: {title}\n")
            f.write(f"tags: [{tags_str}]\n")
            f.write(f"source: {source}\n")
            f.write(f"tier: {tier}\n")
            f.write(f"created: {datetime.now().isoformat()}\n")
            f.write(f"---\n\n")
            f.write(f"# {title}\n\n")
            f.write(content)
        
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        
        c.execute('''
            INSERT OR REPLACE INTO knowledge 
            (id, title, content, summary, tags, source, source_path, tier, created_at, accessed_at, access_count, file_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (kb_id, title, content, summary, tags_str, source, source_path, tier,
              datetime.now().isoformat(), datetime.now().isoformat(), 1, str(file_path)))
        
        for tag in tags:
            c.execute('INSERT OR REPLACE INTO tags (name, count) VALUES (?, COALESCE((SELECT count FROM tags WHERE name=?), 0) + 1)',
                     (tag, tag))
        
        conn.commit()
        conn.close()
        
        return {"id": kb_id, "title": title, "tags": tags, "tier": tier, "file_path": str(file_path)}
    
    def search(self, query: str, tags: List[str] = None, tier: str = None, limit: int = 10) -> List[Dict]:
        """搜索知识"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        sql = "SELECT * FROM knowledge WHERE 1=1"
        params = []
        
        if query:
            sql += " AND (title LIKE ? OR content LIKE ? OR summary LIKE ?)"
            params.extend([f"%{query}%", f"%{query}%", f"%{query}%"])
        
        if tags:
            tag_conditions = " OR ".join(["tags LIKE ?" for _ in tags])
            sql += f" AND ({tag_conditions})"
            params.extend([f"%{t}%" for t in tags])
        
        if tier:
            sql += " AND tier = ?"
            params.append(tier)
        
        sql += " ORDER BY accessed_at DESC LIMIT ?"
        params.append(limit)
        
        c.execute(sql, params)
        results = [dict(row) for row in c.fetchall()]
        
        for r in results:
            c.execute('UPDATE knowledge SET accessed_at = ?, access_count = access_count + 1 WHERE id = ?',
                      (datetime.now().isoformat(), r['id']))
        
        conn.commit()
        conn.close()
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """获取知识库统计"""
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        
        stats = {}
        
        c.execute('SELECT tier, COUNT(*) as count FROM knowledge GROUP BY tier')
        for row in c.fetchall():
            stats[f"tier_{row[0]}"] = row[1]
        
        c.execute('SELECT COUNT(*) FROM knowledge')
        stats['total'] = c.fetchone()[0]
        
        c.execute('SELECT COUNT(*) FROM tags')
        stats['tags_count'] = c.fetchone()[0]
        
        c.execute('SELECT COUNT(*) FROM sessions')
        stats['sessions_count'] = c.fetchone()[0]
        
        conn.close()
        
        return stats
    
    def save_session(self, title: str, summary: str, details: Dict = None) -> str:
        """保存会话"""
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        session_data = {
            "id": session_id,
            "title": title,
            "summary": summary,
            "details": details or {},
            "created_at": datetime.now().isoformat()
        }
        
        file_path = self.base_path / "sessions" / "history" / f"{session_id}.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)
        
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        c.execute('INSERT INTO sessions (id, title, summary, created_at, file_path) VALUES (?, ?, ?, ?, ?)',
                 (session_id, title, summary, datetime.now().isoformat(), str(file_path)))
        conn.commit()
        conn.close()
        
        return session_id
    
    def list_tags(self) -> List[Dict]:
        """列出所有标签"""
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        c.execute('SELECT name, count FROM tags ORDER BY count DESC')
        tags = [{"name": row[0], "count": row[1]} for row in c.fetchall()]
        conn.close()
        return tags
    
    def move_tier(self, kb_id: str, new_tier: str) -> bool:
        """移动知识到不同层级"""
        if new_tier not in ["cache", "memory", "archive"]:
            return False
        
        conn = sqlite3.connect(str(self.db_path))
        c = conn.cursor()
        
        c.execute('SELECT file_path, tier FROM knowledge WHERE id = ?', (kb_id,))
        row = c.fetchone()
        
        if not row:
            conn.close()
            return False
        
        old_path = Path(row[0])
        old_tier = row[1]
        
        if old_tier == new_tier:
            conn.close()
            return True
        
        new_path = self.base_path / new_tier / old_path.name
        if old_path.exists():
            old_path.rename(new_path)
        
        c.execute('UPDATE knowledge SET tier = ?, file_path = ? WHERE id = ?',
                 (new_tier, str(new_path), kb_id))
        conn.commit()
        conn.close()
        
        return True


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python kb_core.py <command> [args...]")
        print("Commands: save, search, stats, tags, session-save, move-tier")
        sys.exit(1)
    
    kb = KnowledgeBase()
    cmd = sys.argv[1]
    
    if cmd == "save":
        content = sys.argv[2] if len(sys.argv) > 2 else ""
        title = sys.argv[3] if len(sys.argv) > 3 else None
        tags = sys.argv[4].split(",") if len(sys.argv) > 4 else None
        tier = sys.argv[5] if len(sys.argv) > 5 else "memory"
        
        result = kb.save_knowledge(content, title, tags, tier)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    elif cmd == "search":
        query = sys.argv[2] if len(sys.argv) > 2 else ""
        tags = sys.argv[3].split(",") if len(sys.argv) > 3 else None
        tier = sys.argv[4] if len(sys.argv) > 4 else None
        limit = int(sys.argv[5]) if len(sys.argv) > 5 else 10
        
        results = kb.search(query, tags, tier, limit)
        print(json.dumps(results, ensure_ascii=False, indent=2, default=str))
    
    elif cmd == "stats":
        stats = kb.get_stats()
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    
    elif cmd == "tags":
        tags = kb.list_tags()
        print(json.dumps(tags, ensure_ascii=False, indent=2))
    
    elif cmd == "session-save":
        title = sys.argv[2] if len(sys.argv) > 2 else ""
        summary = sys.argv[3] if len(sys.argv) > 3 else ""
        session_id = kb.save_session(title, summary)
        print(f"Session saved: {session_id}")
    
    elif cmd == "move-tier":
        kb_id = sys.argv[2]
        new_tier = sys.argv[3]
        result = kb.move_tier(kb_id, new_tier)
        print(f"Move {'success' if result else 'failed'}")
    
    else:
        print(f"Unknown command: {cmd}")
