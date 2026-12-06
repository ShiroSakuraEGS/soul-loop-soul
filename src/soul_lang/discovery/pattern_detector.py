"""第二層偵測：基於確定性規則與特徵 Pattern 的 AI 資源識別（規格書第 6.2 & 6.4 節）。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import yaml

from soul_lang.discovery.file_detector import DetectedFileInfo
from soul_lang.discovery.models import ConfidenceLevel, ResourceCategory


@dataclass
class PatternMatchResult:
    """第二層 Pattern 偵測的評分與證據結果。"""

    category: ResourceCategory
    secondary_categories: list[ResourceCategory] = field(default_factory=list)
    confidence: float = 0.0
    confidence_level: ConfidenceLevel = ConfidenceLevel.LOW_CONFIDENCE
    evidence: list[str] = field(default_factory=list)
    purpose_summary: str = ""
    extracted_metadata: dict[str, Any] = field(default_factory=dict)


def _confidence_to_level(score: float) -> ConfidenceLevel:
    """將數值可信度映射為標準分級。"""
    if score >= 0.85:
        return ConfidenceLevel.CONFIRMED
    if score >= 0.65:
        return ConfidenceLevel.HIGH_CONFIDENCE
    return ConfidenceLevel.LOW_CONFIDENCE


def _try_parse_structured(info: DetectedFileInfo) -> Any:
    """嘗試安全解析 JSON / YAML 檔案以進行鍵名特徵檢查。"""
    if not info.is_text or not info.text_preview.strip():
        return None
    if info.detected_format == "JSON":
        try:
            return json.loads(info.text_preview)
        except Exception:
            return None
    if info.detected_format == "YAML":
        try:
            return yaml.safe_load(info.text_preview)
        except Exception:
            return None
    return None


def _collect_keys(obj: Any, prefix: str = "") -> set[str]:
    """遞迴收集 JSON/YAML 物件中的所有鍵名（小寫）。"""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            k_low = str(k).lower()
            keys.add(k_low)
            if prefix:
                keys.add(f"{prefix}.{k_low}")
            keys.update(_collect_keys(v, k_low))
    elif isinstance(obj, list):
        for item in obj[:20]:
            keys.update(_collect_keys(item, prefix))
    return keys


def identify_by_patterns(info: DetectedFileInfo) -> PatternMatchResult:
    """結合檔名、路徑、結構鍵名與內容正規特徵，推導 AI 資源分類與證據。"""
    scores: dict[ResourceCategory, float] = {cat: 0.0 for cat in ResourceCategory}
    evidences: dict[ResourceCategory, list[str]] = {cat: [] for cat in ResourceCategory}
    extracted: dict[str, Any] = {}

    rel_lower = info.relative_path.lower()
    name_lower = info.path.name.lower()
    text = info.text_preview
    text_lower = text.lower()
    structured = _try_parse_structured(info)
    keys = _collect_keys(structured) if structured is not None else set()

    def add_score(cat: ResourceCategory, pts: float, reason: str) -> None:
        scores[cat] = min(1.0, scores[cat] + pts)
        evidences[cat].append(reason)

    # --- 1. 二進位模型檔與 Ollama Modelfile ---
    if info.detected_format in {"GGUF_MODEL", "SAFETENSORS_MODEL", "OLLAMA_MODELFILE", "ONNX_MODEL"}:
        add_score(ResourceCategory.MODEL, 0.95, f"偵測到本地模型格式 `{info.detected_format}`")

    # --- 2. MCP Server / Client / Tool 特徵 ---
    if "mcp" in rel_lower:
        add_score(ResourceCategory.MCP, 0.45, "檔案路徑或名稱包含 `mcp` 關鍵字")
    if keys & {"mcpservers", "mcp_servers", "mcp_server", "inputschema"}:
        add_score(ResourceCategory.MCP, 0.60, "結構化配置包含 MCP 標準鍵名（`mcpServers` / `inputSchema`）")
    if re.search(r"(?i)\b(?:FastMCP|modelcontextprotocol|@mcp\.tool|mcp\.server|stdio_server)\b", text):
        add_score(ResourceCategory.MCP, 0.65, "內容包含 MCP SDK 或 Server 實作特徵")

    # --- 3. AI Model 配置特徵 ---
    if any(tok in rel_lower for tok in ("model_config", "models/", "providers.yaml", "llm_config", "ollama")):
        add_score(ResourceCategory.MODEL, 0.45, "檔案路徑符合模型配置慣例")
    provider_hits = re.findall(
        r"(?i)\b(openai|anthropic|gemini|gemma|ollama|lm\s*studio|huggingface|gpt-4|claude-3|gemma-4)\b",
        text,
    )
    if provider_hits:
        unique_providers = sorted({p.lower() for p in provider_hits})
        extracted["detected_providers"] = unique_providers
        if keys & {"provider", "providers", "model", "models", "model_name", "temperature", "max_tokens", "embedding_model"}:
            add_score(ResourceCategory.MODEL, 0.65, f"配置檔包含模型參數與供應商特徵：{', '.join(unique_providers[:5])}")
        elif info.detected_format in {"YAML", "JSON", "TOML", "ENV", "INI"}:
            add_score(ResourceCategory.MODEL, 0.45, f"設定檔提及語言模型供應商：{', '.join(unique_providers[:5])}")

    # --- 4. API 配置與文件特徵 ---
    if any(tok in rel_lower for tok in ("api_config", "apis/", "openapi", "swagger", "endpoint")):
        add_score(ResourceCategory.API, 0.45, "檔案路徑或名稱包含 API 特徵")
    if keys & {"openapi", "swagger", "endpoint", "base_url", "endpoints", "graphql"}:
        add_score(ResourceCategory.API, 0.55, "結構化檔案包含 API 規格或端點欄位（`openapi`/`endpoint`/`base_url`）")
    api_urls = re.findall(r"https?://[^\s'\"<>]+", text)
    if api_urls and info.detected_format in {"YAML", "JSON", "ENV", "INI", "TOML"}:
        extracted["detected_endpoints"] = api_urls[:5]
        add_score(ResourceCategory.API, 0.35, f"設定檔包含 HTTP(S) API 端點（共 {len(api_urls)} 個）")

    # --- 5. System Prompt / Instructions 特徵 ---
    if any(tok in name_lower for tok in ("system_prompt", "system-prompt", "sys_prompt", "developer_prompt", "role_prompt", "instructions")):
        add_score(ResourceCategory.SYSTEM_PROMPT, 0.65, "檔名直接指向 System Prompt 或指令文件")
    elif "prompt" in rel_lower:
        add_score(ResourceCategory.SYSTEM_PROMPT, 0.35, "路徑包含 `prompt` 關鍵字")
    if re.search(
        r"(?i)(?:^#+\s*system\s*prompt|you\s+are\s+(?:a|an)\s+|你的角色是|你是一位|系統提示詞|行為準則|system\s+instructions)",
        text,
        re.MULTILINE,
    ):
        add_score(ResourceCategory.SYSTEM_PROMPT, 0.45, "文本內容具備標準 System Prompt 指令結構")

    # --- 6. Character Profile / Persona 特徵 ---
    if any(tok in rel_lower for tok in ("character", "persona", "personality", "background", "relationships", "dialogue", "avatar")):
        add_score(ResourceCategory.CHARACTER, 0.55, "檔案路徑屬於角色／人格設定範疇")
    if re.search(r"(?i)(?:性格|人格特質|角色設定|角色背景|口頭禪|對話風格|personality|backstory|character\s+profile|traits)", text):
        add_score(ResourceCategory.CHARACTER, 0.40, "內容描述角色人格、背景或對話風格")
    if info.mime_type.startswith(("image/", "audio/")) and any(tok in rel_lower for tok in ("avatar", "voice", "character", "persona")):
        add_score(ResourceCategory.CHARACTER, 0.70, "多媒體資產位於角色頭像或語音路徑下")

    # --- 7. Agent & Workflow 特徵 ---
    if any(tok in rel_lower for tok in ("agents/", "agent_", "_agent")):
        add_score(ResourceCategory.AGENT, 0.50, "檔案路徑指向 AI Agent 定義")
    if keys & {"goal", "capabilities", "permissions", "autonomy"} or re.search(
        r"(?i)\b(?:AGENT\s+\"|CAPABILITIES:|PERMISSIONS:)\b", text
    ):
        add_score(ResourceCategory.AGENT, 0.50, "內容包含 Agent 目標、能力或權限宣告")
    if any(tok in rel_lower for tok in ("workflow", "pipeline")) or re.search(r"(?i)\bWORKFLOW:", text):
        add_score(ResourceCategory.WORKFLOW, 0.65, "檔案路徑或內容包含工作流程（Workflow）結構")

    # --- 8. Memory / Conversation History 特徵 ---
    if any(tok in rel_lower for tok in ("memory", "chat_history", "conversation", "dialogue_log", "chatlog")):
        add_score(ResourceCategory.MEMORY, 0.60, "檔案路徑屬於記憶或對話歷史範疇")
    if info.detected_format == "SQLITE" and any(tok in rel_lower for tok in ("memory", "chat", "vector", "chroma")):
        add_score(ResourceCategory.MEMORY, 0.85, "偵測到 SQLite 記憶或對話索引資料庫")
    if isinstance(structured, list) and structured and isinstance(structured[0], dict):
        if {"role", "content"} <= set(structured[0].keys()):
            add_score(ResourceCategory.MEMORY, 0.80, "JSON 陣列符合標準對話紀錄格式（含 `role` 與 `content`）")
    elif isinstance(structured, dict) and isinstance(structured.get("messages"), list):
        add_score(ResourceCategory.MEMORY, 0.80, "JSON 物件包含標準 `messages` 對話歷程陣列")

    # --- 9. Code 特徵 ---
    if info.untrusted_executable:
        add_score(ResourceCategory.CODE, 0.75, f"偵測到可執行程式碼檔案（`{info.detected_format}`，預設沙箱封鎖）")

    # --- 10. Knowledge 文件特徵 ---
    knowledge_formats = {"PDF", "DOCX", "XLSX", "PPTX", "HTML", "CSV", "TSV", "XML", "MARKDOWN", "TXT"}
    if info.detected_format in knowledge_formats:
        base_knowledge_score = 0.65 if info.detected_format in {"PDF", "DOCX", "XLSX", "PPTX", "HTML", "CSV"} else 0.50
        if any(tok in rel_lower for tok in ("knowledge", "docs", "research", "wiki", "notes", "report", "manual")):
            base_knowledge_score = min(0.90, base_knowledge_score + 0.30)
            add_score(ResourceCategory.KNOWLEDGE, base_knowledge_score, f"位於知識／文件目錄下的 `{info.detected_format}` 檔案")
        else:
            add_score(ResourceCategory.KNOWLEDGE, base_knowledge_score, f"支援轉換為 AI 知識庫的 `{info.detected_format}` 文件")

    # --- 11. 彙整最高分分類與次要分類 ---
    ranked = sorted(
        [(cat, score) for cat, score in scores.items() if cat != ResourceCategory.UNKNOWN and score > 0.0],
        key=lambda item: item[1],
        reverse=True,
    )

    if not ranked or ranked[0][1] < 0.35:
        return PatternMatchResult(
            category=ResourceCategory.UNKNOWN,
            confidence=ranked[0][1] if ranked else 0.1,
            confidence_level=ConfidenceLevel.LOW_CONFIDENCE,
            evidence=["無法透過已知 AI 資源特徵明確識別，建議歸類至 unclassified/ 並待人工確認"],
            purpose_summary="未識別資源（低可信度）",
            extracted_metadata=extracted,
        )

    top_cat, top_score = ranked[0]
    secondary = [cat for cat, sc in ranked[1:3] if sc >= 0.45]

    # 針對 MCP 腳本：若同時為可執行碼，保留 CODE 於次要標籤以便安全審計
    if top_cat == ResourceCategory.MCP and info.untrusted_executable and ResourceCategory.CODE not in secondary:
        secondary.append(ResourceCategory.CODE)

    purpose_map = {
        ResourceCategory.MODEL: "語言模型或供應商配置資源",
        ResourceCategory.API: "外部 API 介面定義或連線配置",
        ResourceCategory.MCP: "MCP Server 定義、設定或工具介面",
        ResourceCategory.SYSTEM_PROMPT: "AI 系統提示詞或行為指導指令",
        ResourceCategory.CHARACTER: "AI 角色設定、人格或背景資料",
        ResourceCategory.AGENT: "AI Agent 目標、能力與權限定義",
        ResourceCategory.KNOWLEDGE: "可轉換與索引之領域知識文件",
        ResourceCategory.MEMORY: "對話歷程、短期或長期記憶資料",
        ResourceCategory.CODE: "外部腳本或工具程式碼（受預設安全沙箱限制）",
        ResourceCategory.WORKFLOW: "多步驟任務流程或編排定義",
        ResourceCategory.UNKNOWN: "尚未明確分類的資源",
    }

    return PatternMatchResult(
        category=top_cat,
        secondary_categories=secondary,
        confidence=round(top_score, 3),
        confidence_level=_confidence_to_level(top_score),
        evidence=evidences[top_cat],
        purpose_summary=purpose_map[top_cat],
        extracted_metadata=extracted,
    )
