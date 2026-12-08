"""Soul Loop Soul v0.2 — 可移植 AI 個體互動執行期（SoulEntityRuntime）。

落實 AC09（Character Runtime）、AC10（Persistent Memory）與 AC14（Runtime Control & Recovery）：
- 載入 Assembly 產出的 Portable Entity Package（`entity.json` + `entity.manifest.json` + `knowledge/chunks.json` + `memory/memory.sqlite`）。
- 支援多輪對話、來源引用知識檢索、跨模型結構化人格系統提示詞渲染。
- 離線環境下誠實回報無外部模型連線，並提供透明的離線知識檢索回應（Offline Grounded Mode），絕不偽造雲端連線。
- 自動保存並於重啟時恢復 SQLite 記憶與執行期狀態，支援安全 `stop()` 與 `status()`。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.assembly.builder import KnowledgeIndex
from soul_lang.entities.prompt_renderer import render_system_prompt
from soul_lang.entities.schemas import EntityManifest, HarnessSpec, SoulEntity
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.harness.manager import SoulHarnessManager
from soul_lang.language.elvish import is_sealed_elvish
from soul_lang.language.ir import HarnessConfigOp
from soul_lang.language.parser import compile_file
from soul_lang.memory.manager import MemoryManager
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.security.secrets import SecretManager


class ChatTurnResult(BaseModel):
    """單輪對話執行結果（含回應、行為模式、Harness 產物、引用來源、記憶與模型狀態）。"""

    entity_id: str
    entity_name: str
    session_id: str
    user_message: str
    reply: str
    mode: str  # "llm" / "offline_grounded"
    action_mode: str = "chat"  # "chat"（對話） / "vibe_html"（Vibe Coding） / "image_gen"（生圖）
    behavior_mode: str = "character"  # "character"（有個性） / "agent"（嚴格依資料）
    provider: str | None = None
    model: str | None = None
    citations: list[str] = Field(default_factory=list)
    recalled_memories: list[str] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    turn_number: int = 1
    system_prompt_preview: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SoulEntityRuntime:
    """管理單一 SoulEntity 生命週期、對話、知識檢索與持久化記憶的互動執行期。"""

    def __init__(
        self,
        entity: SoulEntity,
        manifest: EntityManifest,
        package_dir: Path,
        *,
        knowledge_index: KnowledgeIndex,
        memory_manager: MemoryManager,
        model_registry: ModelRegistry | None = None,
        probe_local_models: bool = False,
        souls_sealed: bool = False,
    ) -> None:
        self.entity = entity
        self.manifest = manifest
        self.package_dir = package_dir
        self.knowledge = knowledge_index
        self.memory = memory_manager
        self.model_registry = model_registry or ModelRegistry(secret_manager=SecretManager())
        self.probe_local_models = probe_local_models
        self.souls_sealed = souls_sealed
        self.harness = SoulHarnessManager(
            self.package_dir,
            secret_manager=self.model_registry.secret_manager,
        )

        # 從 SQLite 還原既有執行期狀態（落實重啟回復）
        restored = self.memory.restore_runtime_state() or {}
        self.turn_count: int = int(restored.get("turn_count", 0))
        self.lifecycle_state: str = "running"
        self.last_session_id: str = str(restored.get("last_session_id", "default"))
        self.active_provider: str | None = None
        self.active_model: str | None = None
        self._persist_state()

    @classmethod
    def from_package(
        cls,
        package_dir: str | Path,
        *,
        model_registry: ModelRegistry | None = None,
        probe_local_models: bool = False,
    ) -> SoulEntityRuntime:
        """從已組裝的 Entity Package 目錄載入並回復執行期。"""
        pkg = Path(package_dir).resolve()
        entity_file = pkg / "entity.json"
        manifest_file = pkg / "entity.manifest.json"

        if not entity_file.exists() or not manifest_file.exists():
            raise SoulError(
                SoulErrorCode.S001,
                reason=f"找不到完整的 Soul Entity Package（缺少 entity.json 或 entity.manifest.json）：{pkg}",
                resource=str(pkg),
                suggestion="請先透過 SoulAssemblyEngine 或 `soul create` 完成組裝。",
            )

        entity = SoulEntity.model_validate(json.loads(entity_file.read_text(encoding="utf-8")))
        manifest = EntityManifest.model_validate(json.loads(manifest_file.read_text(encoding="utf-8")))

        # 若 `.souls` 為明文且有明確宣告 HARNESS / 能力擴展，以 `.souls` 為準即時同步；
        # 若 `.souls` 已加密封印（Elvish Rune Seal），直接無縫沿用 entity.json 內已同步的設定，絕不影響執行與 Web 啟動。
        souls_sealed = False
        for candidate_souls in (pkg.parent / "main.souls", pkg / "main.souls"):
            if candidate_souls.is_file():
                try:
                    raw_souls = candidate_souls.read_text(encoding="utf-8")
                    if is_sealed_elvish(raw_souls):
                        souls_sealed = True
                    else:
                        from soul_lang.design.edu_designer import load_locked_persona

                        locked_edu = load_locked_persona(pkg.parent, pkg)
                        ir = compile_file(candidate_souls)
                        for op in ir.operations:
                            if isinstance(op, HarnessConfigOp):
                                eff_mode = (
                                    "character"
                                    if (locked_edu and locked_edu.get("locked") is True)
                                    else op.behavior_mode.lower()
                                )
                                entity.harness = HarnessSpec(
                                    vibe_html=op.vibe_html,
                                    html_preview=op.html_preview,
                                    image_gen=op.image_gen,
                                    image_provider=op.image_provider.lower(),
                                    behavior_mode=eff_mode,
                                )
                except Exception:
                    pass
                break

        chunks_path = pkg / entity.knowledge.index
        knowledge_index = KnowledgeIndex.load(chunks_path)
        # 自癒機制：若 chunks.json 為空但 knowledge/converted 已有轉檔後的 Markdown，自動重建索引
        converted_dir = pkg / "knowledge" / "converted"
        if not knowledge_index.chunks and converted_dir.is_dir():
            rebuilt = KnowledgeIndex.from_markdown_files(converted_dir)
            if rebuilt.chunks:
                rebuilt.save(chunks_path)
                knowledge_index = rebuilt

        memory_db = pkg / entity.memory.storage_path
        memory_manager = MemoryManager(
            entity.entity_id,
            db_path=memory_db,
            enable_session=entity.memory.session,
            enable_persistent=entity.memory.persistent,
        )

        return cls(
            entity,
            manifest,
            pkg,
            knowledge_index=knowledge_index,
            memory_manager=memory_manager,
            model_registry=model_registry,
            probe_local_models=probe_local_models,
            souls_sealed=souls_sealed,
        )

    def _persist_state(self) -> None:
        """將目前執行期生命週期與對話計數寫入 SQLite 狀態表。"""
        self.memory.save_runtime_state(
            {
                "lifecycle_state": self.lifecycle_state,
                "entity_id": self.entity.entity_id,
                "name": self.entity.name,
                "turn_count": self.turn_count,
                "last_session_id": self.last_session_id,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    def chat(
        self,
        user_message: str,
        *,
        session_id: str = "default",
        use_model: bool = True,
        use_vibe_html: bool = False,
        use_image_gen: bool = False,
        action_mode: str | None = None,
        behavior_mode: str | None = None,
    ) -> ChatTurnResult:
        """執行單輪互動對話，結合知識檢索、記憶回想、行為模式（角色型/代理型）與三選一動作模式（對話/Vibe Coding/生圖）。"""
        if self.lifecycle_state == "stopped":
            # 自動從停止狀態重新喚醒，記錄回復
            self.lifecycle_state = "running"

        self.last_session_id = session_id
        effective_behavior = SoulHarnessManager.resolve_behavior_mode(self.entity, behavior_mode)

        # 解析三選一動作模式（對話 / Vibe Coding / 生圖）
        dedicated_harness = False
        if action_mode is not None:
            raw_act = action_mode.strip().lower()
            if raw_act in ("vibe", "vibe_html", "vibecoding", "html"):
                resolved_action = "vibe_html"
                use_vibe_html, use_image_gen = True, False
                dedicated_harness = True
            elif raw_act in ("image", "image_gen", "flux", "draw", "生圖"):
                resolved_action = "image_gen"
                use_vibe_html, use_image_gen = False, True
                dedicated_harness = True
            else:
                resolved_action = "chat"
                use_vibe_html, use_image_gen = False, False
        else:
            if use_vibe_html and not use_image_gen:
                resolved_action = "vibe_html"
            elif use_image_gen and not use_vibe_html:
                resolved_action = "image_gen"
            else:
                resolved_action = "chat"

        # 1. 檢索相關知識片段與歷史記憶（代理型採嚴格檢索，查無命中不回退無關背景）
        knowledge_hits = self.knowledge.search(
            user_message,
            top_k=4,
            strict=(effective_behavior == "agent"),
        )
        recalled = [
            e for e in self.memory.recall(user_message, limit=4) if e.role in ("user", "assistant")
        ]
        recent_turns = [
            e for e in self.memory.get_recent_context(limit=6, session_id=session_id)
            if e.role in ("user", "assistant")
        ]

        # 2. 動態編譯跨模型系統提示詞（依角色型或代理型嚴格資料模式）
        system_prompt = render_system_prompt(
            self.entity,
            retrieved_knowledge=knowledge_hits,
            behavior_mode=effective_behavior,
        )

        # 組裝對話上下文給模型
        context_lines: list[str] = []
        if recalled:
            context_lines.append("【相關歷史記憶】")
            for mem in recalled:
                context_lines.append(f"- ({mem.role}) {mem.content[:200]}")
        if recent_turns:
            context_lines.append("【近期對話】")
            for turn in recent_turns[-4:]:
                context_lines.append(f"- {turn.role}: {turn.content[:200]}")
        context_lines.append(f"【使用者目前提問】\n{user_message}")
        full_prompt = "\n".join(context_lines)

        # 3. 嘗試呼叫已連接的語言模型；離線時切換為誠實標註的離線知識檢索模式
        reply_text: str
        mode = "offline_grounded"
        provider_name: str | None = None
        model_name: str | None = None

        adapter = (
            self.model_registry.select_adapter(
                preferred_provider=self.entity.model.provider or "AUTO",
                probe_local=self.probe_local_models,
            )
            if use_model
            else None
        )

        if dedicated_harness:
            # 專屬 Vibe Coding / 生圖單選模式：專注執行所選 Harness，不重複浪費一次長文對話模型呼叫
            mode = "llm" if adapter is not None else "offline_grounded"
            if adapter is not None:
                provider_name = adapter.provider_name
                self.active_provider = provider_name
            harness_artifacts = self.harness.run_for_turn(
                self.entity,
                user_message,
                knowledge_hits,
                use_vibe_html=use_vibe_html,
                use_image_gen=use_image_gen,
                behavior_mode=effective_behavior,
                adapter=adapter,
            )
            artifacts_payload = [a.model_dump(mode="json") for a in harness_artifacts]
            if harness_artifacts and harness_artifacts[0].status == "ready":
                if resolved_action == "vibe_html":
                    reply_text = "◇ 已完成 Vibe Coding 互動網頁生成，請直接於下方預覽或切換檢視原始碼。"
                else:
                    reply_text = f"◈ 已完成圖像生成（引擎：{harness_artifacts[0].provider or 'flux'}）。"
            elif harness_artifacts:
                reply_text = harness_artifacts[0].detail or "已執行所選能力，請檢視下方狀態卡。"
            else:
                reply_text = "未產生任何輸出產物。"
        else:
            if adapter is not None:
                try:
                    resp = adapter.generate_text(full_prompt, system_prompt=system_prompt)
                    reply_text = resp.text.strip()
                    mode = "llm"
                    provider_name = resp.provider
                    model_name = resp.model
                    self.active_provider = provider_name
                    self.active_model = model_name
                except Exception as exc:
                    reply_text = self._build_offline_reply(
                        user_message,
                        knowledge_hits,
                        recalled,
                        fallback_reason=f"模型呼叫異常（{exc}），已降級為本機知識檢索模式",
                        behavior_mode=effective_behavior,
                    )
            else:
                reply_text = self._build_offline_reply(
                    user_message,
                    knowledge_hits,
                    recalled,
                    fallback_reason="目前為離線模式（未偵測到外部模型 API Key 或本地 Ollama），以下依本機知識庫與記憶生成回應",
                    behavior_mode=effective_behavior,
                )

            # 3.5 依本輪使用者選擇與 `.souls` 政策執行 Harness 能力（Vibe Coding HTML / Flux 生圖）
            harness_artifacts = self.harness.run_for_turn(
                self.entity,
                user_message,
                knowledge_hits,
                use_vibe_html=use_vibe_html,
                use_image_gen=use_image_gen,
                behavior_mode=effective_behavior,
                adapter=adapter if mode == "llm" else None,
            )
            artifacts_payload = [a.model_dump(mode="json") for a in harness_artifacts]

        citations = [h["source"] for h in knowledge_hits]
        recalled_texts = [m.content for m in recalled]

        # 4. 持久化本輪對話（使用者提問 + 實體回覆）與執行期狀態
        self.memory.record(
            role="user",
            content=user_message,
            session_id=session_id,
            source="user_chat",
        )
        self.memory.record(
            role="assistant",
            content=reply_text,
            session_id=session_id,
            source=f"entity_reply:{mode}",
            metadata={
                "citations": citations,
                "provider": provider_name,
                "model": model_name,
                "behavior_mode": effective_behavior,
                "artifacts": [a["artifact_id"] for a in artifacts_payload],
            },
        )
        self.turn_count += 1
        self._persist_state()

        return ChatTurnResult(
            entity_id=self.entity.entity_id,
            entity_name=self.entity.name,
            session_id=session_id,
            user_message=user_message,
            reply=reply_text,
            mode=mode,
            action_mode=resolved_action,
            behavior_mode=effective_behavior,
            provider=provider_name,
            model=model_name,
            citations=citations,
            recalled_memories=recalled_texts,
            artifacts=artifacts_payload,
            turn_number=self.turn_count,
            system_prompt_preview=system_prompt[:400],
        )

    def _build_offline_reply(
        self,
        user_message: str,
        knowledge_hits: list[dict[str, str]],
        recalled: list[Any],
        *,
        fallback_reason: str,
        behavior_mode: str = "character",
    ) -> str:
        """離線環境下區分「角色型（帶個性風格）」與「代理型（嚴格依據資料）」產生誠實回應。"""
        if behavior_mode == "agent":
            parts = [
                f"【{self.entity.name}｜AI 代理 · 嚴格資料模式】",
                f"查詢問題：「{user_message}」",
            ]
            if knowledge_hits:
                parts.append("■ 檢索到的工作區原始依據（嚴格忠於資料，不加入未經證實之推論）：")
                for idx, hit in enumerate(knowledge_hits[:4], start=1):
                    excerpt = hit["content"].replace("\n", " ")[:200].strip()
                    parts.append(f"  {idx}. 來源 `{hit['source']}`（{hit.get('heading', '')}）：{excerpt}")
            else:
                parts.append("■ 目前工作區資料中未提及此資訊。")
            parts.append(f"（註：{fallback_reason}）")
            return "\n".join(parts)

        p = self.entity.identity.personality
        traits = "、".join(p.traits[:4]) if p.traits else "理性、清晰"
        style = "、".join(p.speaking_style[:3]) if p.speaking_style else "結構化說明"

        parts = [
            f"【{self.entity.name}｜{self.entity.identity.role}】（特質：{traits}；風格：{style}）",
            f"針對你的問題「{user_message}」，我從工作區知識與過往記憶整理出以下依據：",
        ]

        if knowledge_hits:
            parts.append("■ 檢索到的工作區資料依據：")
            for idx, hit in enumerate(knowledge_hits[:3], start=1):
                excerpt = hit["content"].replace("\n", " ")[:180].strip()
                parts.append(f"  {idx}. 來源 `{hit['source']}`（{hit.get('heading', '')}）：{excerpt}")
        else:
            parts.append("■ 目前知識庫中尚未找到直接相符的段落。")

        if recalled:
            parts.append("■ 過往互動記憶回想：")
            for mem in recalled[:2]:
                parts.append(f"  - 曾記錄（{mem.role}）：{mem.content[:140]}")

        parts.append(f"（註：{fallback_reason}）")
        return "\n".join(parts)

    def status(self) -> dict[str, Any]:
        """回傳實體執行期即時狀態摘要。"""
        mem_stats = self.memory.stats()
        return {
            "entity_id": self.entity.entity_id,
            "name": self.entity.name,
            "entity_type": self.entity.entity_type.value,
            "lifecycle_state": self.lifecycle_state,
            "turn_count": self.turn_count,
            "last_session_id": self.last_session_id,
            "knowledge_chunks": len(self.knowledge.chunks),
            "memory": mem_stats,
            "active_provider": self.active_provider,
            "active_model": self.active_model,
            "compatible_targets": self.manifest.compatible_targets,
            "approval_status": self.manifest.approval_status,
            "package_dir": str(self.package_dir),
        }

    def stop(self) -> dict[str, Any]:
        """安全停止執行期並保存最終狀態快照。"""
        self.lifecycle_state = "stopped"
        self.memory.record(
            role="system",
            content=f"實體「{self.entity.name}」已安全停止，累計完成 {self.turn_count} 輪對話。",
            source="lifecycle_stop",
        )
        self._persist_state()
        return self.status()
