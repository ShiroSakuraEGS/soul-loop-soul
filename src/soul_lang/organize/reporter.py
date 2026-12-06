"""資源報告與 Manifest 產出器（生成 `resource_report.md` 與 `soul.manifest.yaml`）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from soul_lang.discovery.models import DiscoveryInventory
from soul_lang.organize.models import OrganizationResult
from soul_lang.transform.models import ConversionSummary


def generate_resource_report(
    inventory: DiscoveryInventory,
    output_path: str | Path,
    *,
    conversion: ConversionSummary | None = None,
    organization: OrganizationResult | None = None,
) -> Path:
    """生成人類與 AI 皆易讀的 Markdown 資源探索與整理報告（規格書第 5.3 & 6.5 節）。"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        "# Soul Loop Soul 資源探索與整理報告（Resource Report）\n",
        f"- **探索根目錄**：`{inventory.root_path}`",
        f"- **掃描時間**：`{inventory.scanned_at}`",
        f"- **掃描檔案總數**：{inventory.total_files}",
        f"- **推導關聯總數**：{len(inventory.relationships)}",
        f"- **重複檔案群組**：{len(inventory.duplicates)}\n",
    ]

    # 1. 分類統計
    lines.append("## 1. 資源分類統計\n")
    lines.append("| 資源類別 | 檔案數量 |")
    lines.append("|---|---|")
    for cat, count in sorted(inventory.category_counts.items()):
        lines.append(f"| `{cat}` | {count} |")
    lines.append("")

    # 2. 完整資源明細
    lines.append("## 2. 資源識別明細\n")
    lines.append("| ID | 相對路徑 | 格式 | 類別 | 可信度 | 分級 | 安全標記 | 識別依據 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for item in inventory.resources:
        flags: list[str] = []
        if item.has_secrets:
            flags.append(f"SECRET({','.join(item.secret_types)})")
        if item.untrusted_executable:
            flags.append("UNTRUSTED_CODE")
        if item.prompt_injection_risk:
            flags.append("INJECTION_RISK")
        flag_str = ", ".join(flags) if flags else "SAFE"
        basis = "；".join(item.evidence[:2]) if item.evidence else "-"
        lines.append(
            f"| `{item.resource_id}` | `{item.relative_path}` | `{item.detected_format}` | "
            f"`{item.category.value}` | {item.confidence:.2f} | `{item.confidence_level.value}` | "
            f"`{flag_str}` | {basis} |"
        )
    lines.append("")

    # 3. 資源關聯圖
    lines.append("## 3. 資源關聯分析（Relationship Graph）\n")
    if inventory.relationships:
        lines.append("> [!NOTE]")
        lines.append("> 標示為「推測」的關聯皆為結構推導結果，須經人工確認方可視為正式事實。\n")
        lines.append("| 來源資源 | 目標資源 | 關聯類型 | 狀態 | 可信度 | 依據 |")
        lines.append("|---|---|---|---|---|---|")
        for edge in inventory.relationships:
            status = "推測" if edge.is_inferred else "已確認參照"
            lines.append(
                f"| `{edge.source_path}` | `{edge.target_path}` | `{edge.relation_type}` | "
                f"{status} | {edge.confidence:.2f} | {edge.evidence} |"
            )
    else:
        lines.append("_本次掃描未偵測到跨檔案關聯。_")
    lines.append("")

    # 4. 重複檔案報告
    if inventory.duplicates:
        lines.append("## 4. 重複資源報告（SHA-256 一致）\n")
        for idx, dup in enumerate(inventory.duplicates, start=1):
            lines.append(f"### 重複群組 #{idx} (`{dup.sha256[:12]}...`)")
            for p in dup.paths:
                lines.append(f"- `{p}`")
        lines.append("")

    # 5. 資料轉換摘要
    if conversion is not None:
        lines.append("## 5. 資料轉換摘要\n")
        lines.append(
            f"- 總處理數：{conversion.total_processed}｜成功：{conversion.succeeded}｜"
            f"跳過：{conversion.skipped}｜失敗：{conversion.failed}"
        )
        if conversion.knowledge_index_path:
            lines.append(f"- 知識索引檔：`{conversion.knowledge_index_path}`")
        lines.append("")

    # 6. 安全分類整理摘要
    if organization is not None:
        lines.append("## 6. 安全分類整理摘要（Safe-by-Default）\n")
        lines.append(f"- 整理模式：`{organization.mode}`（保留全部原始檔案，未執行移動或刪除）")
        lines.append(f"- 整理項目總數：{organization.total_entries}（完整性驗證通過：{organization.verified_count}）")
        lines.append(f"- 低可信度歸入 `unclassified/`：{organization.unclassified_count}")
        lines.append(f"- 敏感憑證隔離保護：{organization.secret_protected_count}\n")

    # 7. 安全與系統提醒
    if inventory.warnings:
        lines.append("## 7. 安全警訊與系統提醒\n")
        for warn in inventory.warnings:
            lines.append(f"- {warn}")
        lines.append("")

    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def generate_soul_manifest(
    inventory: DiscoveryInventory,
    organization: OrganizationResult,
    output_path: str | Path,
    *,
    project_name: str | None = None,
) -> Path:
    """產出標準 `soul.manifest.yaml`（資源清單、關聯圖與分類依據）。"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    manifest_data: dict[str, Any] = {
        "manifest_version": "0.1.0",
        "project_name": project_name or Path(inventory.root_path).name,
        "source_root": inventory.root_path,
        "output_root": organization.output_root,
        "generated_at": organization.organized_at,
        "safety_policy": {
            "mode": organization.mode,
            "originals_modified": False,
            "originals_deleted": False,
        },
        "summary": {
            "total_files": inventory.total_files,
            "category_counts": inventory.category_counts,
            "unclassified_count": organization.unclassified_count,
            "secret_protected_count": organization.secret_protected_count,
            "duplicate_groups": len(inventory.duplicates),
        },
        "resources": [entry.model_dump() for entry in organization.entries],
        "relationships": [edge.model_dump() for edge in inventory.relationships],
        "duplicates": [dup.model_dump() for dup in inventory.duplicates],
    }

    out.write_text(
        yaml.safe_dump(manifest_data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return out
