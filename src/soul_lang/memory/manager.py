"""Soul Loop Soul v0.2 — 分層記憶管理引擎（Session + SQLite Persistent Memory）。

落實 AC10（Persistent Memory）與安全規格：
- 清楚區分短暫工作階段記憶（SessionMemory）與本機 SQLite 持久化記憶（PersistentMemory）。
- 每筆記憶保留來源（source）、時間戳記與所屬會話（session_id）。
- 支援關聯檢索（中英文關鍵字與 CJK 雙字元比對）、顯式刪除與重啟狀態回復。
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


def _tokenize_for_search(text: str) -> set[str]:
    """萃取英文單字與中文雙字元片段，以支援無外部依賴的中英文混合檢索。"""
    lowered = text.lower()
    tokens: set[str] = set()
    # 英文與數字詞彙
    for m in re.findall(r"[a-z0-9_]{2,}", lowered):
        tokens.add(m)
    # 連續中文片段切分為雙字元（bigrams）與單字
    for seq in re.findall(r"[\u4e00-\u9fff]+", lowered):
        if len(seq) == 1:
            tokens.add(seq)
        else:
            for i in range(len(seq) - 1):
                tokens.add(seq[i : i + 2])
    return tokens


class MemoryEntry(BaseModel):
    """單筆結構化記憶紀錄。"""

    entry_id: str = Field(default_factory=lambda: f"mem_{uuid.uuid4().hex[:12]}")
    entity_id: str
    session_id: str = "default"
    role: str = "user"  # user / assistant / system / event
    content: str
    source: str = "conversation"
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SessionMemory:
    """記憶體內的當前工作階段對話緩衝區。"""

    def __init__(self, max_turns: int = 50) -> None:
        self.max_turns = max_turns
        self._entries: list[MemoryEntry] = []

    def append(self, entry: MemoryEntry) -> None:
        """新增單筆記憶至工作階段緩衝區。"""
        self._entries.append(entry)
        if len(self._entries) > self.max_turns:
            self._entries = self._entries[-self.max_turns :]

    def recent(self, limit: int = 10) -> list[MemoryEntry]:
        """取得最近的記憶清單。"""
        return list(self._entries[-limit:])

    def clear(self) -> None:
        """清空工作階段暫存記憶。"""
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


class PersistentMemory:
    """基於本機 SQLite 的持久化記憶與執行期狀態保存層。"""

    def __init__(self, db_path: str | Path, entity_id: str) -> None:
        self.db_path = Path(db_path).resolve()
        self.entity_id = entity_id
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        """初始化 SQLite 資料表結構。"""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    entry_id TEXT PRIMARY KEY,
                    entity_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_memories_entity_time
                ON memories (entity_id, created_at)
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runtime_state (
                    entity_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def add_entry(self, entry: MemoryEntry) -> MemoryEntry:
        """寫入單筆持久化記憶。"""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO memories
                (entry_id, entity_id, session_id, role, content, source, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.entry_id,
                    entry.entity_id,
                    entry.session_id,
                    entry.role,
                    entry.content,
                    entry.source,
                    json.dumps(entry.metadata, ensure_ascii=False),
                    entry.created_at,
                ),
            )
            conn.commit()
        return entry

    def list_entries(
        self,
        *,
        limit: int = 50,
        session_id: str | None = None,
    ) -> list[MemoryEntry]:
        """依時間正序讀取最近的持久化記憶。"""
        with self._connect() as conn:
            if session_id:
                rows = conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE entity_id = ? AND session_id = ?
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (self.entity_id, session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM memories
                    WHERE entity_id = ?
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (self.entity_id, limit),
                ).fetchall()

        entries = [
            MemoryEntry(
                entry_id=row["entry_id"],
                entity_id=row["entity_id"],
                session_id=row["session_id"],
                role=row["role"],
                content=row["content"],
                source=row["source"],
                metadata=json.loads(row["metadata_json"] or "{}"),
                created_at=row["created_at"],
            )
            for row in reversed(rows)
        ]
        return entries

    def search(self, query: str, *, limit: int = 5) -> list[MemoryEntry]:
        """依據關鍵字與中文雙字元重疊度檢索最相關的歷史記憶。"""
        query_tokens = _tokenize_for_search(query)
        all_entries = self.list_entries(limit=500)
        if not query_tokens:
            return all_entries[-limit:]

        scored: list[tuple[int, MemoryEntry]] = []
        for entry in all_entries:
            entry_tokens = _tokenize_for_search(entry.content)
            overlap = len(query_tokens & entry_tokens)
            if overlap > 0:
                scored.append((overlap, entry))

        scored.sort(key=lambda pair: (pair[0], pair[1].created_at), reverse=True)
        return [entry for _, entry in scored[:limit]]

    def delete_entry(self, entry_id: str) -> bool:
        """顯式刪除單筆記憶紀錄。"""
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM memories WHERE entity_id = ? AND entry_id = ?",
                (self.entity_id, entry_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def clear_all(self) -> int:
        """清空此實體的所有持久化記憶。"""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE entity_id = ?", (self.entity_id,))
            conn.commit()
            return cur.rowcount

    def count(self) -> int:
        """計算目前儲存的持久化記憶總數。"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM memories WHERE entity_id = ?",
                (self.entity_id,),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def save_state(self, state: dict[str, Any]) -> None:
        """保存執行期狀態快照至 SQLite，支援重啟後精確回復。"""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO runtime_state (entity_id, state_json, updated_at)
                VALUES (?, ?, ?)
                """,
                (self.entity_id, json.dumps(state, ensure_ascii=False), now),
            )
            conn.commit()

    def load_state(self) -> dict[str, Any] | None:
        """讀取上次保存的執行期狀態快照。"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json FROM runtime_state WHERE entity_id = ?",
                (self.entity_id,),
            ).fetchone()
            if not row:
                return None
            return json.loads(row["state_json"])


class MemoryManager:
    """整合 SessionMemory 與 SQLite PersistentMemory 的統一記憶管理入口。"""

    def __init__(
        self,
        entity_id: str,
        *,
        db_path: str | Path | None = None,
        enable_session: bool = True,
        enable_persistent: bool = True,
    ) -> None:
        self.entity_id = entity_id
        self.enable_session = enable_session
        self.enable_persistent = enable_persistent
        self.session = SessionMemory()
        self.persistent: PersistentMemory | None = (
            PersistentMemory(db_path, entity_id)
            if (enable_persistent and db_path is not None)
            else None
        )
        # 若啟用持久化記憶，啟動時自動載入最近紀錄至工作階段緩衝，支援重啟回復
        if self.persistent is not None and self.enable_session:
            for item in self.persistent.list_entries(limit=20):
                self.session.append(item)

    def record(
        self,
        role: str,
        content: str,
        *,
        session_id: str = "default",
        source: str = "conversation",
        metadata: dict[str, Any] | None = None,
    ) -> MemoryEntry:
        """記錄一筆對話或系統事件，依政策同步寫入 Session 與 SQLite。"""
        entry = MemoryEntry(
            entity_id=self.entity_id,
            session_id=session_id,
            role=role,
            content=content,
            source=source,
            metadata=metadata or {},
        )
        if self.enable_session:
            self.session.append(entry)
        if self.persistent is not None:
            self.persistent.add_entry(entry)
        return entry

    def get_recent_context(self, limit: int = 10, *, session_id: str | None = None) -> list[MemoryEntry]:
        """取得最近對話上下文。"""
        if self.persistent is not None:
            return self.persistent.list_entries(limit=limit, session_id=session_id)
        return self.session.recent(limit=limit)

    def recall(self, query: str, *, limit: int = 5) -> list[MemoryEntry]:
        """檢索與提問最相關的歷史記憶。"""
        if self.persistent is not None:
            return self.persistent.search(query, limit=limit)
        # 純工作階段模式亦提供相同分詞比對
        q_tokens = _tokenize_for_search(query)
        scored = [
            (len(q_tokens & _tokenize_for_search(e.content)), e)
            for e in self.session.recent(limit=50)
        ]
        scored = [p for p in scored if p[0] > 0]
        scored.sort(key=lambda p: p[0], reverse=True)
        return [e for _, e in scored[:limit]]

    def delete(self, entry_id: str) -> bool:
        """依 ID 顯式刪除單筆記憶。"""
        if self.persistent is not None:
            return self.persistent.delete_entry(entry_id)
        return False

    def save_runtime_state(self, state: dict[str, Any]) -> None:
        """儲存執行期狀態快照。"""
        if self.persistent is not None:
            self.persistent.save_state(state)

    def restore_runtime_state(self) -> dict[str, Any] | None:
        """還原執行期狀態快照。"""
        if self.persistent is not None:
            return self.persistent.load_state()
        return None

    def stats(self) -> dict[str, Any]:
        """回傳記憶系統統計資訊。"""
        return {
            "entity_id": self.entity_id,
            "session_count": len(self.session),
            "persistent_enabled": self.persistent is not None,
            "persistent_count": self.persistent.count() if self.persistent else 0,
            "db_path": str(self.persistent.db_path) if self.persistent else None,
        }
