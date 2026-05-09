"""
会话上下文管理脚本
自动保存和加载会话历史，保持AI对用户上下文的理解
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import hashlib

class SessionManager:
    def __init__(self, base_path: str = None):
        if base_path is None:
            base_path = os.path.expanduser("~/.workbuddy/knowledge-base/sessions")
        self.base_path = Path(base_path)
        self.current_session_file = self.base_path / "current" / "current_session.json"
        self.base_path.mkdir(parents=True, exist_ok=True)
        (self.base_path / "history").mkdir(exist_ok=True)
    
    def start_session(self, user_id: str = "default") -> str:
        """开始新会话"""
        session_id = f"s_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.current_session = {
            "session_id": session_id,
            "user_id": user_id,
            "started_at": datetime.now().isoformat(),
            "messages": [],
            "files_created": [],
            "knowledge_saved": [],
            "summary": "",
            "context": {}  # 存储关键上下文信息
        }
        self._save_current()
        return session_id
    
    def add_message(self, role: str, content: str, metadata: Dict = None):
        """添加消息到当前会话"""
        if not hasattr(self, 'current_session'):
            self.start_session()
        
        message = {
            "role": role,
            "content": content[:500] if len(content) > 500 else content,  # 截断太长内容
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        self.current_session["messages"].append(message)
        self._save_current()
    
    def add_file_created(self, file_path: str, description: str = ""):
        """记录创建的文件"""
        if not hasattr(self, 'current_session'):
            self.start_session()
        
        self.current_session["files_created"].append({
            "path": file_path,
            "description": description,
            "timestamp": datetime.now().isoformat()
        })
        self._save_current()
    
    def add_knowledge_saved(self, kb_id: str, title: str, tags: List[str]):
        """记录保存的知识"""
        if not hasattr(self, 'current_session'):
            self.start_session()
        
        self.current_session["knowledge_saved"].append({
            "kb_id": kb_id,
            "title": title,
            "tags": tags,
            "timestamp": datetime.now().isoformat()
        })
        self._save_current()
    
    def update_context(self, key: str, value: any):
        """更新上下文信息"""
        if not hasattr(self, 'current_session'):
            self.start_session()
        
        self.current_session["context"][key] = value
        self._save_current()
    
    def generate_summary(self) -> str:
        """生成会话摘要"""
        if not hasattr(self, 'current_session'):
            return ""
        
        session = self.current_session
        summary_parts = []
        
        # 消息统计
        user_msgs = [m for m in session["messages"] if m["role"] == "user"]
        ai_msgs = [m for m in session["messages"] if m["role"] == "assistant"]
        
        summary_parts.append(f"本次会话包含 {len(user_msgs)} 条用户消息，{len(ai_msgs)} 条AI回复")
        
        # 文件创建
        if session["files_created"]:
            files = [f["path"].split("/")[-1].split("\\")[-1] for f in session["files_created"]]
            summary_parts.append(f"创建了 {len(files)} 个文件: {', '.join(files)}")
        
        # 知识保存
        if session["knowledge_saved"]:
            tags = set()
            for k in session["knowledge_saved"]:
                tags.update(k.get("tags", []))
            summary_parts.append(f"保存了 {len(session['knowledge_saved'])} 条知识，标签: {', '.join(list(tags)[:5])}")
        
        # 上下文
        if session["context"]:
            ctx_keys = list(session["context"].keys())[:3]
            summary_parts.append(f"涉及上下文: {', '.join(ctx_keys)}")
        
        return "; ".join(summary_parts)
    
    def end_session(self, auto_archive: bool = True) -> Dict:
        """结束当前会话"""
        if not hasattr(self, 'current_session'):
            return {"status": "no_active_session"}
        
        session = self.current_session
        
        # 生成摘要
        session["summary"] = self.generate_summary()
        session["ended_at"] = datetime.now().isoformat()
        
        # 保存到历史
        history_file = self.base_path / "history" / f"{session['session_id']}.json"
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(session, f, ensure_ascii=False, indent=2)
        
        # 更新索引
        self._update_history_index(session)
        
        # 清理当前会话
        if self.current_session_file.exists():
            self.current_session_file.unlink()
        
        result = {
            "status": "success",
            "session_id": session["session_id"],
            "summary": session["summary"],
            "history_file": str(history_file)
        }
        
        delattr(self, 'current_session')
        return result
    
    def _save_current(self):
        """保存当前会话"""
        if hasattr(self, 'current_session'):
            with open(self.current_session_file, 'w', encoding='utf-8') as f:
                json.dump(self.current_session, f, ensure_ascii=False, indent=2)
    
    def _update_history_index(self, session: Dict):
        """更新历史索引"""
        index_file = self.base_path / "history" / "index.json"
        
        if index_file.exists():
            with open(index_file, 'r', encoding='utf-8') as f:
                index = json.load(f)
        else:
            index = {"sessions": []}
        
        index["sessions"].insert(0, {
            "session_id": session["session_id"],
            "summary": session["summary"],
            "started_at": session["started_at"],
            "ended_at": session.get("ended_at", ""),
            "message_count": len(session["messages"]),
            "tags": list(set(sum([k.get("tags", []) for k in session["knowledge_saved"]], [])))[:5]
        })
        
        # 只保留最近100条
        index["sessions"] = index["sessions"][:100]
        
        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump(index, f, ensure_ascii=False, indent=2)
    
    def load_recent_context(self, count: int = 3) -> List[Dict]:
        """加载最近的会话上下文"""
        index_file = self.base_path / "history" / "index.json"
        
        if not index_file.exists():
            return []
        
        with open(index_file, 'r', encoding='utf-8') as f:
            index = json.load(f)
        
        recent = index.get("sessions", [])[:count]
        contexts = []
        
        for item in recent:
            history_file = self.base_path / "history" / f"{item['session_id']}.json"
            if history_file.exists():
                with open(history_file, 'r', encoding='utf-8') as f:
                    contexts.append(json.load(f))
        
        return contexts
    
    def get_current_session(self) -> Optional[Dict]:
        """获取当前会话"""
        if self.current_session_file.exists():
            with open(self.current_session_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None


def main():
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python kb_session.py <command> [args...]")
        print("Commands: start, add-message, add-file, add-knowledge, end, recent, current")
        sys.exit(1)
    
    sm = SessionManager()
    cmd = sys.argv[1]
    
    if cmd == "start":
        user_id = sys.argv[2] if len(sys.argv) > 2 else "default"
        session_id = sm.start_session(user_id)
        print(f"Session started: {session_id}")
    
    elif cmd == "add-message":
        role = sys.argv[2] if len(sys.argv) > 2 else "user"
        content = sys.argv[3] if len(sys.argv) > 3 else ""
        sm.add_message(role, content)
        print("Message added")
    
    elif cmd == "add-file":
        file_path = sys.argv[2] if len(sys.argv) > 2 else ""
        desc = sys.argv[3] if len(sys.argv) > 3 else ""
        sm.add_file_created(file_path, desc)
        print("File recorded")
    
    elif cmd == "add-knowledge":
        kb_id = sys.argv[2] if len(sys.argv) > 2 else ""
        title = sys.argv[3] if len(sys.argv) > 3 else ""
        tags = sys.argv[4].split(",") if len(sys.argv) > 4 else []
        sm.add_knowledge_saved(kb_id, title, tags)
        print("Knowledge recorded")
    
    elif cmd == "end":
        result = sm.end_session()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    elif cmd == "recent":
        contexts = sm.load_recent_context(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
        print(json.dumps(contexts, ensure_ascii=False, indent=2, default=str))
    
    elif cmd == "current":
        session = sm.get_current_session()
        if session:
            print(json.dumps(session, ensure_ascii=False, indent=2, default=str))
        else:
            print("No active session")
    
    else:
        print(f"Unknown command: {cmd}")


if __name__ == "__main__":
    main()
