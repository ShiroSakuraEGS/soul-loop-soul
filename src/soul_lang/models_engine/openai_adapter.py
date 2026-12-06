"""OpenAI 及 OpenAI-Compatible 模型適配器（規格書第 11.3 節）。"""

from __future__ import annotations

import os
from typing import Any

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.models_engine.bulletproof import apply_reasoning_shield, parse_bulletproof_json
from soul_lang.security.secrets import SecretManager


class OpenAIAdapter(BaseModelAdapter):
    """支援 OpenAI 與任何 OpenAI-Compatible 端點的模型適配器。"""

    provider_name = "openai"

    def __init__(
        self,
        *,
        secret_manager: SecretManager | None = None,
        secret_name: str = "OPENAI_API_KEY",
        model: str = "gpt-4o-mini",
        base_url: str | None = None,
    ) -> None:
        self.secret_manager = secret_manager or SecretManager()
        self.secret_name = secret_name
        self.model = model
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL")

    def is_available(self) -> bool:
        return self.secret_manager.has_secret(self.secret_name)

    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> ModelResponse:
        api_key = self.secret_manager.get_secret(self.secret_name, required=True, requester="models_engine.openai")
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, base_url=self.base_url)
            messages: list[dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            resp = client.chat.completions.create(model=self.model, messages=messages)  # type: ignore[arg-type]
            raw_text = resp.choices[0].message.content or ""
            return ModelResponse(
                provider=self.provider_name,
                model=self.model,
                text=apply_reasoning_shield(raw_text),
            )
        except SoulError:
            raise
        except Exception as exc:
            raise SoulError(
                SoulErrorCode.S006,
                reason=f"OpenAI 模型 `{self.model}` 呼叫失敗：{exc}",
                location="models_engine.openai",
                resource=self.model,
            ) from exc

    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any] | list[Any]:
        resp = self.generate_text(prompt, system_prompt=system_prompt)
        return parse_bulletproof_json(resp.text)
