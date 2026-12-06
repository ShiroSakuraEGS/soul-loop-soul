"""Safe-by-Default 資源分類與整理引擎（規格書第 8 節）。

嚴格執行：`READ → ANALYZE → COPY → ORGANIZE → VERIFY`
絕不在未經明確授權的情況下移動或刪除原始檔案；
並針對含明文憑證的檔案進行自動遮蔽隔離，防止金鑰外洩。
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from soul_lang.discovery.models import ConfidenceLevel, DiscoveryInventory, ResourceCategory, ResourceItem
from soul_lang.organize.models import ClassificationEntry, OrganizationResult
from soul_lang.organize.reporter import generate_resource_report, generate_soul_manifest
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.secrets import redact_secrets
from soul_lang.transform.models import ConversionSummary

# 規格書第 8.1 節標準分類資料夾對照表
CATEGORY_DEST_DIRS: dict[ResourceCategory, str] = {
    ResourceCategory.SYSTEM_PROMPT: "system/system_prompt",
    ResourceCategory.MODEL: "models",
    ResourceCategory.API: "apis",
    ResourceCategory.MCP: "mcp",
    ResourceCategory.CHARACTER: "characters/profiles",
    ResourceCategory.AGENT: "agents",
    ResourceCategory.KNOWLEDGE: "knowledge/original",
    ResourceCategory.MEMORY: "memory/conversation",
    ResourceCategory.WORKFLOW: "workflows",
    ResourceCategory.CODE: "tools",
    ResourceCategory.UNKNOWN: "unclassified",
}


def _sha256_of(path: Path) -> str:
    """計算目標檔案的 SHA-256 供 VERIFY 階段驗證完整性。"""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _match_topic(item: ResourceItem, topics: list[str]) -> tuple[str | None, float | None]:
    """依使用者指定主題清單對知識文件進行規則式主題匹配（規格書第 7.5 節）。"""
    if not topics:
        return None, None
    src_path = Path(item.path)
    haystack = item.relative_path.lower()
    if src_path.exists() and item.size_bytes < 512_000:
        try:
            haystack += " " + src_path.read_text(encoding="utf-8", errors="ignore")[:8000].lower()
        except OSError:
            pass

    best_topic: str | None = None
    best_hits = 0
    for topic in topics:
        tokens = [t.strip().lower() for t in topic.split() if len(t.strip()) >= 2]
        hits = sum(haystack.count(tok) for tok in tokens)
        if topic.lower() in haystack:
            hits += 3
        if hits > best_hits:
            best_hits = hits
            best_topic = topic

    if best_topic is None or best_hits == 0:
        return None, None
    conf = min(0.84, round(0.55 + best_hits * 0.05, 3))
    return best_topic, conf


class ResourceOrganizer:
    """安全資源分類與整理引擎（預設只執行 COPY + VERIFY）。"""

    def __init__(self, *, policy: PermissionPolicy | None = None) -> None:
        self.policy = policy or PermissionPolicy()

    def organize(
        self,
        inventory: DiscoveryInventory,
        output_dir: str | Path,
        *,
        unknown_subdir: str = "unclassified",
        topics: list[str] | None = None,
        project_name: str | None = None,
        conversion_summary: ConversionSummary | None = None,
    ) -> OrganizationResult:
        """依據探索清單安全建立標準專案目錄、複製資源、驗證雜湊並產出 Manifest 與報告。"""
        self.policy.require_operation("copy", resource=str(output_dir))
        out_root = Path(output_dir).resolve()

        # 建立標準專案資料夾骨架（規格書第 8.1 節）
        for sub in (
            "system/system_prompt",
            "models",
            "apis",
            "mcp",
            "characters/profiles",
            "agents",
            "knowledge/original",
            "knowledge/converted",
            "knowledge/index",
            "memory/conversation",
            "workflows",
            "tools",
            unknown_subdir.lstrip("./"),
            "reports",
        ):
            (out_root / sub).mkdir(parents=True, exist_ok=True)

        clean_unknown = unknown_subdir.lstrip("./") or "unclassified"
        entries: list[ClassificationEntry] = []
        verified_count = 0
        unclassified_count = 0
        secret_protected_count = 0

        for item in inventory.resources:
            src_path = Path(item.path)
            is_low_conf = (
                item.category == ResourceCategory.UNKNOWN
                or item.confidence_level == ConfidenceLevel.LOW_CONFIDENCE
            )

            # 主題分類（適用時）
            assigned_topic, topic_conf = _match_topic(item, topics or [])

            # 1. 敏感資料保護：偵測到明文憑證時，絕不直接原封不動複製到一般分類資料夾
            if item.has_secrets:
                secret_protected_count += 1
                sub_dir = clean_unknown if is_low_conf else CATEGORY_DEST_DIRS[item.category]
                dest_path = out_root / sub_dir / f"{src_path.stem}.redacted{src_path.suffix}"
                dest_path.parent.mkdir(parents=True, exist_ok=True)

                try:
                    raw_text = src_path.read_text(encoding="utf-8", errors="replace")
                    safe_text, _ = redact_secrets(raw_text)
                    dest_path.write_text(safe_text, encoding="utf-8")
                    verified = dest_path.exists()
                except OSError:
                    verified = False

                if verified:
                    verified_count += 1
                entries.append(
                    ClassificationEntry(
                        resource_id=item.resource_id,
                        source_path=item.path,
                        relative_path=item.relative_path,
                        assigned_category=item.category.value,
                        destination_path=str(dest_path),
                        action="REDACTED_COPY",
                        confidence=item.confidence,
                        confidence_level=item.confidence_level.value,
                        classification_basis=list(item.evidence),
                        assigned_topic=assigned_topic,
                        topic_confidence=topic_conf,
                        human_confirmed=item.human_confirmed,
                        verified_integrity=verified,
                        notes="偵測到疑似明文憑證，已自動遮蔽後另存，請改用 Secret Manager 管理金鑰。",
                    )
                )
                continue

            # 2. 低可信度資源歸入 unclassified/（規格書第 8.2 節）
            if is_low_conf:
                unclassified_count += 1
                dest_path = out_root / clean_unknown / item.relative_path
                action = "UNCLASSIFIED_COPY"
            else:
                base_sub = CATEGORY_DEST_DIRS[item.category]
                if assigned_topic and item.category == ResourceCategory.KNOWLEDGE:
                    safe_topic = assigned_topic.replace(" ", "_").replace("/", "_")
                    dest_path = out_root / base_sub / safe_topic / src_path.name
                else:
                    dest_path = out_root / base_sub / item.relative_path
                action = "COPIED"

            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dest_path)

            # VERIFY 階段：透過 SHA-256 驗證安全複製後檔案完整性
            integrity_ok = _sha256_of(dest_path) == item.sha256
            if integrity_ok:
                verified_count += 1

            entries.append(
                ClassificationEntry(
                    resource_id=item.resource_id,
                    source_path=item.path,
                    relative_path=item.relative_path,
                    assigned_category=item.category.value if not is_low_conf else "UNCLASSIFIED",
                    destination_path=str(dest_path),
                    action=action,
                    confidence=item.confidence,
                    confidence_level=item.confidence_level.value,
                    classification_basis=list(item.evidence),
                    assigned_topic=assigned_topic,
                    topic_confidence=topic_conf,
                    human_confirmed=item.human_confirmed,
                    verified_integrity=integrity_ok,
                    notes="低可信度資源，待人工確認分類。" if is_low_conf else "",
                )
            )

        result = OrganizationResult(
            source_root=inventory.root_path,
            output_root=str(out_root),
            total_entries=len(entries),
            verified_count=verified_count,
            unclassified_count=unclassified_count,
            secret_protected_count=secret_protected_count,
            entries=entries,
        )

        # 生成 soul.manifest.yaml 與 reports/resource_report.md
        manifest_path = generate_soul_manifest(
            inventory,
            result,
            out_root / "soul.manifest.yaml",
            project_name=project_name,
        )
        report_path = generate_resource_report(
            inventory,
            out_root / "reports" / "resource_report.md",
            conversion=conversion_summary,
            organization=result,
        )
        result.manifest_path = str(manifest_path)
        result.report_path = str(report_path)
        return result
