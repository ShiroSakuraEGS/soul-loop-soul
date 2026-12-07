"""資源探索引擎主流程（整合四層混合偵測、重複檔案檢測與安全掃描）。"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from soul_lang.discovery.file_detector import DetectedFileInfo, inspect_file, scan_directory
from soul_lang.discovery.models import DiscoveryInventory, DuplicateGroup, ResourceItem
from soul_lang.discovery.pattern_detector import identify_by_patterns
from soul_lang.discovery.relationship import analyze_relationships
from soul_lang.discovery.semantic_analyzer import refine_with_llm
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.sanitizer import inspect_untrusted_text
from soul_lang.security.secrets import detect_secrets


class DiscoveryEngine:
    """Soul Loop Soul 四層混合資源探索引擎（規格書第 6 節）。"""

    def __init__(
        self,
        *,
        policy: PermissionPolicy | None = None,
        model_adapter: Any | None = None,
    ) -> None:
        self.policy = policy or PermissionPolicy()
        self.model_adapter = model_adapter

    def discover(
        self,
        target_dir: str | Path,
        *,
        enable_llm: bool = False,
        target_categories: list[str] | None = None,
    ) -> DiscoveryInventory:
        """對指定資料夾執行完整唯讀掃描、四層識別、安全稽核與關聯推導。"""
        root = Path(target_dir).resolve()
        if not root.exists() or not root.is_dir():
            raise SoulError(
                SoulErrorCode.S001,
                reason=f"找不到要探索的資料夾：`{target_dir}`。",
                location="discovery.engine",
                resource=str(target_dir),
            )

        self.policy.require_operation("scan", resource=str(root))
        self.policy.ensure_path_allowed(root, operation="scan")

        scanned_paths = scan_directory(root)
        items: list[ResourceItem] = []
        file_infos: dict[str, DetectedFileInfo] = {}
        hash_groups: dict[str, list[str]] = defaultdict(list)
        warnings: list[str] = []

        for idx, file_path in enumerate(scanned_paths, start=1):
            res_id = f"RES-{idx:04d}"
            # 第一層：檔案格式、Magic Bytes 與基礎資訊偵測
            info = inspect_file(file_path, root)
            file_infos[res_id] = info
            hash_groups[info.sha256].append(info.relative_path)

            # 第二層：Pattern 規則特徵識別
            pattern_res = identify_by_patterns(info)

            # 安全稽核：同時掃描檔案內容與檔名本身的 Secret 偵測（防止使用者以 API Key 命名檔案而外洩）
            secret_findings = detect_secrets(info.text_preview) if info.is_text else []
            name_secret_findings = detect_secrets(info.path.name)
            if name_secret_findings:
                secret_findings = [*secret_findings, *name_secret_findings]
            injection_report = (
                inspect_untrusted_text(info.relative_path, info.text_preview)
                if info.is_text
                else None
            )

            if secret_findings:
                warnings.append(
                    f"檔案 `{info.relative_path}` 偵測到疑似明文憑證（{', '.join(sorted({f.secret_type for f in secret_findings}))}），"
                    "系統將禁止直接複製明文並於報告中強制遮蔽。"
                )
            if injection_report and injection_report.is_suspicious:
                warnings.append(
                    f"檔案 `{info.relative_path}` 含有潛在 Prompt Injection 特徵（{', '.join(injection_report.matched_patterns)}），"
                    "已標記為不可信輸入，禁止更改系統權限。"
                )

            item = ResourceItem(
                resource_id=res_id,
                path=str(info.path),
                relative_path=info.relative_path,
                file_name=info.path.name,
                extension=info.extension,
                detected_format=info.detected_format,
                mime_type=info.mime_type,
                size_bytes=info.size_bytes,
                sha256=info.sha256,
                modified_at=info.modified_at,
                category=pattern_res.category,
                secondary_categories=pattern_res.secondary_categories,
                confidence=pattern_res.confidence,
                confidence_level=pattern_res.confidence_level,
                evidence=pattern_res.evidence,
                purpose_summary=pattern_res.purpose_summary,
                has_secrets=bool(secret_findings),
                secret_types=sorted({f.secret_type for f in secret_findings}),
                untrusted_executable=info.untrusted_executable,
                prompt_injection_risk=bool(injection_report and injection_report.is_suspicious),
                injection_patterns=injection_report.matched_patterns if injection_report else [],
                metadata=pattern_res.extracted_metadata,
            )

            # 第三層：可選 LLM 語義分析（僅針對低可信度項目且使用者啟用模型時）
            if enable_llm and self.model_adapter is not None:
                item = refine_with_llm(item, info, model_adapter=self.model_adapter)

            items.append(item)

        # 第四層：跨資源關聯圖推導
        relationships = analyze_relationships(items, file_infos)

        # 彙整重複檔案報告
        duplicates = [
            DuplicateGroup(sha256=digest, paths=paths)
            for digest, paths in hash_groups.items()
            if len(paths) > 1
        ]
        if duplicates:
            warnings.append(f"偵測到 {len(duplicates)} 組重複檔案（SHA-256 相同），已記錄於重複資源清單。")

        counts = dict(Counter(item.category.value for item in items))
        inventory = DiscoveryInventory(
            root_path=str(root),
            total_files=len(items),
            resources=items,
            relationships=relationships,
            duplicates=duplicates,
            category_counts=counts,
            warnings=warnings,
        )

        # 若有指定過濾目標，保留完整清單但加上提示供執行期參考
        if target_categories:
            inventory.warnings.append(f"本次識別聚焦目標類別：{', '.join(target_categories)}")

        return inventory
