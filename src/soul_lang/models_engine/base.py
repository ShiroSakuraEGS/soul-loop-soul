"""模型供應商抽象介面（Provider Adapter，規格書第 11 節）。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelResponse:
    """統一的模型呼叫回傳結構。"""

    provider: str
    model: str
    text: str
    fallback_history: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseModelAdapter(ABC):
    """所有模型供應商（Gemini/Gemma 4、OpenAI、Ollama 等）的抽象基底介面。"""

    provider_name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        """回傳此供應商在目前環境中是否具備可用憑證或服務連線。"""

    @abstractmethod
    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> ModelResponse:
        """產生純文字回應（須經過必要清理）。"""

    @abstractmethod
    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any] | list[Any]:
        """產生並透過防彈管線解析為結構化 JSON。"""
