"""本地 Ollama 模型適配器（規格書第 11.3 節）。"""

from __future__ import annotations

import os
from typing import Any

import httpx

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.models_engine.bulletproof import apply_reasoning_shield, parse_bulletproof_json


class OllamaAdapter(BaseModelAdapter):
    """透過本機 HTTP API 連接 Ollama 本地語言模型。"""

    provider_name = "ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str = "llama3.2",
        timeout_seconds: float = 30.0,
    ) -> None:
        self.base_url = (base_url or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        """以極短逾時探測本機 Ollama 服務是否已啟動（不影響離線啟動速度）。"""
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=0.6)
            return resp.status_code == 200
        except Exception:
            return False

    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            resp = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            text = apply_reasoning_shield(str(data.get("response", "")))
            return ModelResponse(provider=self.provider_name, model=self.model, text=text)
        except Exception as exc:
            raise SoulError(
                SoulErrorCode.S006,
                reason=f"無法連接本地 Ollama 模型 `{self.model}`（{self.base_url}）：{exc}",
                location="models_engine.ollama",
                resource=self.base_url,
            ) from exc

    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any] | list[Any]:
        resp = self.generate_text(prompt, system_prompt=system_prompt)
        return parse_bulletproof_json(resp.text)
