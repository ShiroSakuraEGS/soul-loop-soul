"""第四層偵測：資源關聯圖推導引擎（規格書第 6.4 節）。

分析不同檔案之間的顯式參照與結構關聯，推導可能屬於同一個 AI Character 或 Agent 的資源群組。
所有推導出的關係一律附帶 `confidence` 與 `evidence`，明確區分推測與已確認事實。
"""

from __future__ import annotations

from pathlib import Path

from soul_lang.discovery.file_detector import DetectedFileInfo
from soul_lang.discovery.models import RelationshipEdge, ResourceCategory, ResourceItem


def analyze_relationships(
    items: list[ResourceItem],
    file_infos: dict[str, DetectedFileInfo],
) -> list[RelationshipEdge]:
    """建立跨檔案的資源關聯圖（顯式參照 + 角色組裝鏈推導）。"""
    edges: list[RelationshipEdge] = []
    seen_keys: set[tuple[str, str, str]] = set()

    def add_edge(edge: RelationshipEdge) -> None:
        key = (edge.source_id, edge.target_id, edge.relation_type)
        if key not in seen_keys and edge.source_id != edge.target_id:
            seen_keys.add(key)
            edges.append(edge)

    # 1. 顯式檔案名稱或路徑參照偵測（高可信度）
    for src in items:
        src_info = file_infos.get(src.resource_id)
        if src_info is None or not src_info.is_text or not src_info.text_preview:
            continue
        content_lower = src_info.text_preview.lower()
        for dst in items:
            if src.resource_id == dst.resource_id:
                continue
            dst_name_low = dst.file_name.lower()
            dst_rel_low = dst.relative_path.lower()
            if len(dst_name_low) >= 5 and (dst_rel_low in content_lower or dst_name_low in content_lower):
                add_edge(
                    RelationshipEdge(
                        source_id=src.resource_id,
                        source_path=src.relative_path,
                        target_id=dst.resource_id,
                        target_path=dst.relative_path,
                        relation_type="EXPLICIT_REFERENCE",
                        confidence=0.92,
                        is_inferred=False,
                        evidence=f"`{src.relative_path}` 內容直接參照 `{dst.file_name}`",
                    )
                )

    # 2. 規格書第 6.4 節標準 AI 個體組裝鏈推導：
    #    SYSTEM_PROMPT -> CHARACTER -> MODEL -> MCP/API -> KNOWLEDGE / MEMORY
    by_cat: dict[ResourceCategory, list[ResourceItem]] = {}
    for item in items:
        by_cat.setdefault(item.category, []).append(item)

    chain_pairs: list[tuple[ResourceCategory, ResourceCategory, str]] = [
        (ResourceCategory.SYSTEM_PROMPT, ResourceCategory.CHARACTER, "角色提示詞與角色設定可能屬於同一 AI 個體"),
        (ResourceCategory.CHARACTER, ResourceCategory.MODEL, "角色設定與模型配置位於同一專案範圍，推測為角色推論引擎"),
        (ResourceCategory.MODEL, ResourceCategory.MCP, "模型配置與 MCP Server 同處專案內，推測為外部工具掛載關係"),
        (ResourceCategory.MODEL, ResourceCategory.API, "模型配置與 API 定義同處專案內，推測為外部服務整合關係"),
        (ResourceCategory.CHARACTER, ResourceCategory.KNOWLEDGE, "角色設定與知識庫文件同處專案內，推測為角色背景知識來源"),
        (ResourceCategory.CHARACTER, ResourceCategory.MEMORY, "角色設定與記憶檔案同處專案內，推測為角色對話連續性來源"),
        (ResourceCategory.AGENT, ResourceCategory.MCP, "Agent 定義與 MCP Server 同處專案內，推測為 Agent 執行工具"),
    ]

    for src_cat, dst_cat, reason in chain_pairs:
        src_list = by_cat.get(src_cat, [])
        dst_list = by_cat.get(dst_cat, [])
        if not src_list or not dst_list:
            continue
        # 避免組合爆炸：每個來源最多連結至前 3 個同類目標
        for src in src_list[:3]:
            for dst in dst_list[:3]:
                # 若位於相同或相鄰子目錄，稍微提升推測信心度（仍維持推測標記）
                same_parent = Path(src.relative_path).parent == Path(dst.relative_path).parent
                conf = 0.78 if same_parent else 0.68
                add_edge(
                    RelationshipEdge(
                        source_id=src.resource_id,
                        source_path=src.relative_path,
                        target_id=dst.resource_id,
                        target_path=dst.relative_path,
                        relation_type="CO_LOCATED_BUNDLE",
                        confidence=conf,
                        is_inferred=True,
                        evidence=reason,
                    )
                )

    return edges
