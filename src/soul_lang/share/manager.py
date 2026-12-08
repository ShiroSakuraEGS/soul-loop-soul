"""Soul Loop Soul 0.3.2 — 臨時分享結界管理器（訪客模式、課堂代碼、限流與 7 天匿名對話紀錄）。"""

from __future__ import annotations

import json
import secrets
import sqlite3
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field

from soul_lang.share.qr import render_qr_svg, render_qr_terminal
from soul_lang.share.tunnel import CloudflaredTunnelManager


class ShareConfig(BaseModel):
    """臨時分享結界參數設定。"""

    enabled: bool = False
    code: str | None = None
    expire_seconds: int = 7200  # 預設 2 小時
    max_per_guest: int = 30  # 每人提問次數上限
    global_rpm: int = 30  # 全站每分鐘請求上限
    guest_log_retention_days: int = 7  # 匿名訪客紀錄保留天數（預設 7 天）


@dataclass
class GuestSession:
    """匿名訪客工作階段（不收集學生個資，僅記錄暱稱與提問計數）。"""

    guest_token: str
    nickname: str
    session_id: str
    created_at: float
    question_count: int = 0


class GuestLogStore:
    """匿名訪客對話紀錄 SQLite 存放庫（僅保留暱稱、問答與時間，到期自動清除）。"""

    def __init__(self, db_path: Path, *, retention_days: int = 7) -> None:
        self.db_path = db_path
        self.retention_days = max(1, retention_days)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS guest_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    share_id TEXT NOT NULL,
                    nickname TEXT NOT NULL,
                    question TEXT NOT NULL,
                    reply TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def purge_expired(self) -> int:
        """自動清除所有超過保留期限（預設 7 天）之匿名訪客紀錄。"""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM guest_logs WHERE expires_at <= ?", (now_iso,))
            conn.commit()
            return int(cur.rowcount or 0)

    def record(
        self,
        *,
        share_id: str,
        nickname: str,
        question: str,
        reply: str,
        citations: list[str],
    ) -> None:
        """寫入一筆匿名訪客對話（自動清理過期紀錄）。"""
        now = datetime.now(timezone.utc)
        exp = now + timedelta(days=self.retention_days)
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM guest_logs WHERE expires_at <= ?", (now.isoformat(),))
            conn.execute(
                """
                INSERT INTO guest_logs (share_id, nickname, question, reply, citations_json, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    share_id,
                    nickname[:40],
                    question,
                    reply,
                    json.dumps(citations, ensure_ascii=False),
                    now.isoformat(),
                    exp.isoformat(),
                ),
            )
            conn.commit()

    def list_recent(self, *, limit: int = 200) -> list[dict[str, Any]]:
        """供教師端檢視或匯出尚未過期之匿名訪客對話紀錄。"""
        self.purge_expired()
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, share_id, nickname, question, reply, citations_json, created_at, expires_at
                FROM guest_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (max(1, min(limit, 1000)),),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                cites = json.loads(r["citations_json"])
            except Exception:
                cites = []
            out.append(
                {
                    "id": r["id"],
                    "share_id": r["share_id"],
                    "nickname": r["nickname"],
                    "question": r["question"],
                    "reply": r["reply"],
                    "citations": cites,
                    "created_at": r["created_at"],
                    "expires_at": r["expires_at"],
                }
            )
        return out

    def export_markdown(self, entity_name: str) -> str:
        """匯出 Markdown 格式匿名訪客提問彙整，供老師課後檢閱。"""
        rows = list(reversed(self.list_recent(limit=500)))
        lines = [
            f"# {entity_name} — 課堂匿名訪客對話紀錄（自動保留 {self.retention_days} 天）",
            "",
            f"- 總紀錄筆數：{len(rows)}",
            f"- 匯出時間：{datetime.now(timezone.utc).isoformat()}",
            "",
        ]
        for idx, item in enumerate(rows, start=1):
            cites = "、".join(item["citations"]) if item["citations"] else "無"
            lines.extend(
                [
                    f"## #{idx} {item['nickname']}（{item['created_at'][:19]} UTC）",
                    f"**提問**：{item['question']}",
                    "",
                    f"**回覆**：{item['reply']}",
                    "",
                    f"- 引用來源：{cites}",
                    "",
                ]
            )
        return "\n".join(lines)


class ShareSessionManager:
    """管理單次 `soul web --share` 分享結界之時效、驗證、速率上限與關閉生命週期。"""

    def __init__(
        self,
        package_dir: Path,
        config: ShareConfig | None = None,
        *,
        tunnel: CloudflaredTunnelManager | None = None,
        on_stop_callback: Callable[[], None] | None = None,
    ) -> None:
        self.package_dir = package_dir.resolve()
        self.config = config or ShareConfig()
        self.tunnel = tunnel
        self._on_stop_callback = on_stop_callback
        self.share_id = f"share_{secrets.token_hex(4)}"
        self.host_token = secrets.token_urlsafe(24)

        self._lock = threading.Lock()
        self.active: bool = False
        self.public_url: str | None = None
        self.started_at: float | None = None
        self.expires_at: float | None = None
        self._expire_timer: threading.Timer | None = None

        self._guests: dict[str, GuestSession] = {}
        self._global_timestamps: deque[float] = deque()
        self.total_guest_questions: int = 0
        self.guest_logs = GuestLogStore(
            self.package_dir / "memory" / "guest_logs.sqlite",
            retention_days=self.config.guest_log_retention_days,
        )

    def activate(self, public_url: str) -> dict[str, Any]:
        """啟用分享結界並啟動過期自動倒數關閉計時器。"""
        with self._lock:
            now = time.time()
            self.public_url = public_url.rstrip("/")
            self.started_at = now
            self.expires_at = now + max(10, self.config.expire_seconds)
            self.active = True
            self.config.enabled = True

            if self._expire_timer is not None:
                self._expire_timer.cancel()
            self._expire_timer = threading.Timer(self.config.expire_seconds, self.stop_share)
            self._expire_timer.daemon = True
            self._expire_timer.start()

            return self.status_for_host()

    def is_share_alive(self) -> bool:
        """檢查分享結界是否仍有效（若已逾時自動關閉）。"""
        if not self.active:
            return False
        if self.expires_at is not None and time.time() >= self.expires_at:
            self.stop_share()
            return False
        return True

    def remaining_seconds(self) -> int:
        if not self.is_share_alive() or self.expires_at is None:
            return 0
        return max(0, int(self.expires_at - time.time()))

    def stop_share(self) -> None:
        """立即結束分享結界、使所有訪客連線失效並關閉 Cloudflare Tunnel。"""
        cb: Callable[[], None] | None = None
        with self._lock:
            self.active = False
            self.config.enabled = False
            self._guests.clear()
            if self._expire_timer is not None:
                self._expire_timer.cancel()
                self._expire_timer = None
            if self.tunnel is not None:
                self.tunnel.stop()
            cb = self._on_stop_callback
            self._on_stop_callback = None

        if cb is not None:
            try:
                cb()
            except Exception:
                pass

    def join_guest(self, nickname: str, code: str | None = None) -> tuple[GuestSession | None, str | None]:
        """驗證分享時效與課堂代碼，核發匿名訪客 Token（不收集個資）。"""
        if not self.is_share_alive():
            return None, "此分享連結已過期或已由老師結束分享。"

        clean_nick = (nickname or "").strip()
        if not clean_nick:
            return None, "請輸入一個課堂暱稱即可進入對話。"
        if len(clean_nick) > 32:
            clean_nick = clean_nick[:32]

        if self.config.code:
            if not code or code.strip() != self.config.code.strip():
                return None, "課堂代碼不正確，請向老師確認後再試。"

        with self._lock:
            token = secrets.token_urlsafe(20)
            sess = GuestSession(
                guest_token=token,
                nickname=clean_nick,
                session_id=f"guest_{self.share_id}_{secrets.token_hex(4)}",
                created_at=time.time(),
            )
            self._guests[token] = sess
            return sess, None

    def get_guest(self, token: str | None) -> GuestSession | None:
        if not token or not self.is_share_alive():
            return None
        with self._lock:
            return self._guests.get(token)

    def check_and_consume_quota(self, token: str) -> tuple[GuestSession | None, str | None, int]:
        """驗證訪客身分並檢查每人提問上限與全站每分鐘請求上限。"""
        if not self.is_share_alive():
            return None, "此分享結界已過期或已結束分享，無法繼續提問。", 410

        with self._lock:
            sess = self._guests.get(token)
            if sess is None:
                return None, "請先輸入暱稱（與課堂代碼）進入課堂對話。", 401

            if sess.question_count >= self.config.max_per_guest:
                return (
                    None,
                    f"你已達本次課堂個人提問上限（{self.config.max_per_guest} 題），謝謝參與！",
                    429,
                )

            now = time.time()
            # 清理超過 60 秒的全站滑動視窗時間戳
            while self._global_timestamps and now - self._global_timestamps[0] >= 60.0:
                self._global_timestamps.popleft()

            if len(self._global_timestamps) >= self.config.global_rpm:
                return (
                    None,
                    "目前課堂提問人潮較多，已觸發全站每分鐘速率保護，請稍候幾秒再試！",
                    429,
                )

            self._global_timestamps.append(now)
            sess.question_count += 1
            self.total_guest_questions += 1
            return sess, None, 200

    def record_guest_turn(
        self,
        sess: GuestSession,
        *,
        question: str,
        reply: str,
        citations: list[str],
    ) -> None:
        """記錄匿名訪客問答至 7 天自動清理 SQLite（僅存暱稱與時間）。"""
        self.guest_logs.record(
            share_id=self.share_id,
            nickname=sess.nickname,
            question=question,
            reply=reply,
            citations=citations,
        )

    def render_terminal_qr(self) -> str:
        if not self.public_url:
            return ""
        return render_qr_terminal(self.public_url)

    def render_svg_qr(self) -> str:
        if not self.public_url:
            return ""
        return render_qr_svg(self.public_url, module_px=8, border=4)

    def status_for_host(self) -> dict[str, Any]:
        """回傳給本機教師端投影面板的完整分享狀態（絕不含 API 金鑰）。"""
        alive = self.is_share_alive()
        return {
            "enabled": self.config.enabled,
            "active": alive,
            "share_id": self.share_id,
            "public_url": self.public_url if alive else None,
            "qr_svg": self.render_svg_qr() if alive else "",
            "requires_code": bool(self.config.code),
            "code_hint": self.config.code if alive else None,
            "remaining_seconds": self.remaining_seconds(),
            "expire_seconds": self.config.expire_seconds,
            "active_guests": len(self._guests) if alive else 0,
            "total_guest_questions": self.total_guest_questions,
            "max_per_guest": self.config.max_per_guest,
            "global_rpm": self.config.global_rpm,
            "guest_log_retention_days": self.config.guest_log_retention_days,
        }

    def status_for_guest(self) -> dict[str, Any]:
        """回傳給外部訪客的安全精簡狀態（隱藏代碼答案、隱藏系統細節）。"""
        alive = self.is_share_alive()
        return {
            "active": alive,
            "requires_code": bool(self.config.code),
            "remaining_seconds": self.remaining_seconds(),
            "max_per_guest": self.config.max_per_guest,
        }
