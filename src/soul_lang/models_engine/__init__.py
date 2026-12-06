"""Soul Loop Soul 模型引擎套件（規格書第 11 節）。"""

from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.models_engine.bulletproof import (
    apply_reasoning_shield,
    auto_repair_truncated_json,
    convert_prose_to_json,
    extract_non_thought_text,
    parse_bulletproof_json,
)
from soul_lang.models_engine.gemini_adapter import GEMINI_FALLBACK_CHAIN, GeminiGemmaAdapter
from soul_lang.models_engine.ollama_adapter import OllamaAdapter
from soul_lang.models_engine.openai_adapter import OpenAIAdapter
from soul_lang.models_engine.registry import ModelRegistry, ProviderStatus

__all__ = [
    "BaseModelAdapter",
    "ModelResponse",
    "apply_reasoning_shield",
    "auto_repair_truncated_json",
    "convert_prose_to_json",
    "extract_non_thought_text",
    "parse_bulletproof_json",
    "GEMINI_FALLBACK_CHAIN",
    "GeminiGemmaAdapter",
    "OpenAIAdapter",
    "OllamaAdapter",
    "ModelRegistry",
    "ProviderStatus",
]
