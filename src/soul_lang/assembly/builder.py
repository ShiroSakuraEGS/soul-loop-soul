"""Soul Loop Soul v0.2 — Phase 05 Soul Assembly（實體封裝、知識切片索引與 Entity Manifest）。

將已驗證通過的 `SoulEntity`、`DiscoveryInventory` 與 `.souls` 規格程式真正組裝為
可在本機、雲端或實體裝置部署的 Portable Soul Entity Package：
- `<pkg>/entity.json`（結構化 SoulEntity）
- `<pkg>/main.souls`（已驗證 `.souls` 程式）
- `<pkg>/user_override.json`（若有使用者修改，持久保存以免重掃覆蓋）
- `<pkg>/knowledge/chunks.json`（可檢索知識片段索引，保留原始來源路徑）
- `<pkg>/memory/memory.sqlite`（SQLite 持久化記憶初始化）
- `<pkg>/entity.manifest.json`（完整 EntityManifest，列明依賴、能力、缺件與相容環境）
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory
from soul_lang.entities.schemas import (
    DeploymentTarget,
    EntityManifest,
    SoulEntity,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.generation.validator import FourLayerValidationReport
from soul_lang.memory.manager import MemoryManager
from soul_lang.security.governance import ApprovalStatus
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.secrets import redact_secrets
from soul_lang.transform.converter import DataTransformationEngine
from soul_lang.transform.models import ConversionSummary


def _tokenize(text: str) -> set[str]:
    """萃取英文單字與中文雙字元片段供知識庫檢索評分使用。"""
    lowered = text.lower()
    tokens: set[str] = set(re.findall(r"[a-z0-9_]{2,}", lowered))
    for seq in re.findall(r"[\u4e00-\u9fff]+", lowered):
        if len(seq) == 1:
            tokens.add(seq)
        else:
            for i in range(len(seq) - 1):
                tokens.add(seq[i : i + 2])
    return tokens


class KnowledgeChunk(BaseModel):
    """單條可供執行期檢索與引用的知識片段。"""

    chunk_id: str
    source: str
    heading: str = ""
    content: str


class KnowledgeIndex:
    """輕量級、零外部向量資料庫依賴的可移植本機知識檢索引擎。"""

    def __init__(self, chunks: list[KnowledgeChunk] | None = None) -> None:
        self.chunks: list[KnowledgeChunk] = chunks or []

    @classmethod
    def from_markdown_files(
        cls,
        markdown_root: Path,
        *,
        max_chunk_chars: int = 800,
    ) -> KnowledgeIndex:
        """掃描轉換後的 Markdown 目錄並切分為具來源追蹤的知識片段。"""
        chunks: list[KnowledgeChunk] = []
        if not markdown_root.exists():
            return cls(chunks)

        idx = 1
        for md_file in sorted(markdown_root.rglob("*.md")):
            if md_file.name.lower() == "document_index.md":
                continue
            rel = md_file.relative_to(markdown_root).as_posix()
            raw, _ = redact_secrets(md_file.read_text(encoding="utf-8", errors="replace"))
            # 去除 YAML frontmatter 以免雜訊干擾檢索
            body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", raw, flags=re.DOTALL).strip()
            if not body:
                continue

            current_heading = md_file.stem
            paragraphs = [p.strip() for p in re.split(r"\n{2,}", body) if p.strip()]
            buffer = ""
            for para in paragraphs:
                heading_match = re.match(r"^#{1,6}\s+(.+)$", para)
                if heading_match:
                    if buffer:
                        chunks.append(
                            KnowledgeChunk(
                                chunk_id=f"chk_{idx:04d}",
                                source=rel,
                                heading=current_heading,
                                content=buffer.strip(),
                            )
                        )
                        idx += 1
                        buffer = ""
                    current_heading = heading_match.group(1).strip()
                    continue

                if len(buffer) + len(para) + 2 > max_chunk_chars and buffer:
                    chunks.append(
                        KnowledgeChunk(
                            chunk_id=f"chk_{idx:04d}",
                            source=rel,
                            heading=current_heading,
                            content=buffer.strip(),
                        )
                    )
                    idx += 1
                    buffer = para
                else:
                    buffer = f"{buffer}\n\n{para}".strip() if buffer else para

            if buffer:
                chunks.append(
                    KnowledgeChunk(
                        chunk_id=f"chk_{idx:04d}",
                        source=rel,
                        heading=current_heading,
                        content=buffer.strip(),
                    )
                )
                idx += 1

        return cls(chunks)

    def save(self, path: str | Path) -> Path:
        """將知識片段索引保存為 JSON 檔。"""
        out = Path(path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps([c.model_dump() for c in self.chunks], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return out

    @classmethod
    def load(cls, path: str | Path) -> KnowledgeIndex:
        """從 JSON 檔載入知識片段索引。"""
        p = Path(path).resolve()
        if not p.exists():
            return cls([])
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls([KnowledgeChunk.model_validate(item) for item in data])

    def search(self, query: str, *, top_k: int = 4, strict: bool = False) -> list[dict[str, str]]:
        """以關鍵字與 CJK 雙字元重疊度檢索最相關知識片段（`strict=True` 時無命中不回退背景）。"""
        if not self.chunks:
            return []
        q_tokens = _tokenize(query)
        scored: list[tuple[int, KnowledgeChunk]] = []
        for chunk in self.chunks:
            c_tokens = _tokenize(f"{chunk.heading} {chunk.content} {chunk.source}")
            score = len(q_tokens & c_tokens) if q_tokens else 0
            if score > 0:
                scored.append((score, chunk))

        if not scored:
            if strict:
                return []
            # 若無直接字詞重疊，回傳前兩筆核心背景片段供輔助參考
            return [
                {"source": c.source, "heading": c.heading, "content": c.content}
                for c in self.chunks[: min(2, top_k)]
            ]

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {"source": c.source, "heading": c.heading, "content": c.content}
            for _, c in scored[:top_k]
        ]


class AssemblyResult(BaseModel):
    """Soul Assembly 完整組裝結果。"""

    entity: SoulEntity
    manifest: EntityManifest
    package_dir: str
    souls_path: str
    entity_path: str
    manifest_path: str
    knowledge_chunk_count: int = 0
    memory_db_path: str
    conversion: ConversionSummary | None = None
    validation_report: FourLayerValidationReport | None = None
    logs: list[str] = Field(default_factory=list)


class SoulAssemblyEngine:
    """將已驗證的 SoulEntity 與資料夾資源組裝為可移植 Entity Package（Phase 05）。"""

    def __init__(self, *, policy: PermissionPolicy | None = None) -> None:
        self.policy = policy or PermissionPolicy()

    def assemble(
        self,
        entity: SoulEntity,
        inventory: DiscoveryInventory,
        souls_source: str,
        *,
        output_dir: str | Path,
        validation_report: FourLayerValidationReport | None = None,
        user_override: UserReviewOverride | None = None,
        approved_by_user: bool = False,
    ) -> AssemblyResult:
        """執行完整實體組裝流程並輸出 Entity Manifest。"""
        logs: list[str] = []

        # 安全把關：若四層驗證回報 BLOCKED，絕不允許組裝
        if validation_report is not None and validation_report.approval_status == ApprovalStatus.BLOCKED:
            raise SoulError(
                SoulErrorCode.S009,
                reason="四層驗證判定為 BLOCKED，禁止組裝此 Soul Entity。",
                resource=entity.entity_id,
                suggestion="請先修復語法、語義或安全政策違規項目後再行組裝。",
            )

        pkg_dir = Path(output_dir).resolve()
        pkg_dir.mkdir(parents=True, exist_ok=True)
        src_root = Path(inventory.root_path).resolve()

        # 1. Knowledge Builder：將來源資料夾支援格式安全轉為 AI-Readable Markdown 並切片索引
        knowledge_dir = pkg_dir / "knowledge"
        transformer = DataTransformationEngine(policy=self.policy)
        conversion = transformer.convert_directory(
            src_root,
            knowledge_dir,
            preserve_original=True,
            create_index=True,
        )
        chunks_index = KnowledgeIndex.from_markdown_files(knowledge_dir / "converted")
        chunks_path = chunks_index.save(knowledge_dir / "chunks.json")
        logs.append(
            f"Knowledge Builder 完成：轉換 {conversion.succeeded} 份文件，建立 {len(chunks_index.chunks)} 條可檢索片段（`{chunks_path.name}`）。"
        )

        # 2. Memory Builder：初始化本機 SQLite 持久化記憶庫
        memory_db = pkg_dir / "memory" / "memory.sqlite"
        mem = MemoryManager(
            entity.entity_id,
            db_path=memory_db,
            enable_session=entity.memory.session,
            enable_persistent=entity.memory.persistent,
        )
        mem.record(
            role="system",
            content=f"實體「{entity.name}」（{entity.entity_type.value}）完成組裝，來源資料夾：{src_root.name}。",
            source="assembly_init",
            metadata={"source_root": str(src_root)},
        )
        mem.save_runtime_state(
            {
                "lifecycle_state": "assembled",
                "entity_id": entity.entity_id,
                "name": entity.name,
                "turn_count": 0,
            }
        )
        logs.append(f"Memory Builder 完成：已初始化 SQLite 持久化記憶資料庫（`{memory_db.name}`）。")

        # 3. 若來源資料夾存在 device_manifest.json / hardware*.json，安全複製進封裝以支援 Device 部署
        device_manifest_copied = False
        for item in inventory.resources:
            low = item.relative_path.lower()
            if (
                ("device_manifest" in low or "hardware_manifest" in low or "embodied" in low)
                and low.endswith(".json")
                and not low.startswith(".soul_package")
            ):
                src_dm = Path(item.path)
                if src_dm.exists():
                    shutil.copy2(src_dm, pkg_dir / "device_manifest.json")
                    device_manifest_copied = True
                    logs.append(f"Device Manifest 已封裝：`{item.relative_path}` -> `device_manifest.json`")
                    break

        # 4. 更新 Entity 內部指向路徑並輸出 entity.json、main.souls、user_override.json
        assembled_entity = entity.model_copy(deep=True)
        assembled_entity.knowledge.index = "knowledge/chunks.json"
        assembled_entity.memory.storage_path = "memory/memory.sqlite"
        assembled_entity.runtime.state = "assembled"

        souls_path = pkg_dir / "main.souls"
        souls_path.write_text(souls_source, encoding="utf-8")

        entity_path = pkg_dir / "entity.json"
        entity_path.write_text(
            json.dumps(assembled_entity.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        if user_override is not None:
            override_path = pkg_dir / "user_override.json"
            override_path.write_text(
                json.dumps(user_override.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logs.append("已保存使用者覆寫設定檔 `user_override.json`（未來重掃不會覆蓋人工設定）。")

        # 5. 建立完整的 EntityManifest（明確列出依賴、能力、缺件與相容部署環境）
        dependencies: dict[str, list[str]] = {
            "models": [f"{assembled_entity.model.provider}:{assembled_entity.model.model_id or 'auto'}"],
            "knowledge_sources": list(assembled_entity.knowledge.sources),
            "memory": [assembled_entity.memory.storage_path],
            "tools": [t.get("name", "tool") for t in assembled_entity.tools],
            "apis": [i.relative_path for i in inventory.resources if i.category == ResourceCategory.API],
            "mcps": [i.relative_path for i in inventory.resources if i.category == ResourceCategory.MCP],
        }
        if device_manifest_copied:
            dependencies["device_manifest"] = ["device_manifest.json"]

        cap_list: list[str] = []
        if assembled_entity.capabilities.conversation:
            cap_list.append("conversation")
        if assembled_entity.capabilities.knowledge_retrieval:
            cap_list.append("knowledge_retrieval")
        if assembled_entity.capabilities.research:
            cap_list.append("research")
        if assembled_entity.capabilities.tool_execution:
            cap_list.append("tool_execution")
        if assembled_entity.capabilities.embodied_actions:
            cap_list.append("embodied_actions")

        missing_requirements: list[str] = []
        if len(chunks_index.chunks) == 0:
            missing_requirements.append("KNOWLEDGE_CHUNKS_EMPTY")
        if (
            validation_report is not None
            and validation_report.approval_status == ApprovalStatus.USER_APPROVAL_REQUIRED
            and not approved_by_user
        ):
            missing_requirements.append("USER_APPROVAL_FOR_EXTERNAL_TOOLS_OR_DEVICE")

        compatible_targets = [
            DeploymentTarget.LOCAL.value,
            DeploymentTarget.CLOUD.value,
            DeploymentTarget.DEVICE.value,
        ]

        approval_str = (
            ApprovalStatus.AUTO_APPROVED.value
            if approved_by_user
            else (
                validation_report.approval_status.value
                if validation_report is not None
                else ApprovalStatus.AUTO_APPROVED.value
            )
        )

        manifest = EntityManifest(
            entity_id=assembled_entity.entity_id,
            name=assembled_entity.name,
            entity_type=assembled_entity.entity_type,
            package_dir=str(pkg_dir),
            souls_file=str(souls_path),
            entity_file=str(entity_path),
            dependencies=dependencies,
            capabilities=cap_list,
            missing_requirements=missing_requirements,
            compatible_targets=compatible_targets,
            approval_status=approval_str,
        )

        manifest_path = pkg_dir / "entity.manifest.json"
        manifest_path.write_text(
            json.dumps(manifest.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logs.append(f"Entity Manifest 已產出：`{manifest_path.name}`（狀態：{approval_str}）。")

        return AssemblyResult(
            entity=assembled_entity,
            manifest=manifest,
            package_dir=str(pkg_dir),
            souls_path=str(souls_path),
            entity_path=str(entity_path),
            manifest_path=str(manifest_path),
            knowledge_chunk_count=len(chunks_index.chunks),
            memory_db_path=str(memory_db),
            conversion=conversion,
            validation_report=validation_report,
            logs=logs,
        )
