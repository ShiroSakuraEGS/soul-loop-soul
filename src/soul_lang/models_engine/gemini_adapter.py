"""Google Gemini & Gemma 4 模型適配器（內建四層自動備援鏈與防彈解析）。

強制輪替備援鏈：
gemini-3.5-flash-lite -> gemini-3.1-flash-lite -> gemma-4-26b-a4b-it -> gemma-4-31b-it
"""

from __future__ import annotations

from typing import Any, Callable

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.models_engine.bulletproof import (
    apply_reasoning_shield,
    extract_non_thought_text,
    parse_bulletproof_json,
)
from soul_lang.security.secrets import SecretManager

# 多模型自動備援鏈：Gemini 3.5 Flash Lite -> Gemini 3.1 Flash Lite -> Gemma 4 26B -> Gemma 4 31B
GEMINI_FALLBACK_CHAIN: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
)


class GeminiGemmaAdapter(BaseModelAdapter):
    """Google Gemma 4 / Gemini 統一模型適配器（符合防彈 JSON 與 Reasoning Shield 標準）。"""

    provider_name = "google_gemini"

    def __init__(
        self,
        *,
        secret_manager: SecretManager | None = None,
        secret_name: str = "GEMINI_API_KEY",
        fallback_chain: tuple[str, ...] = GEMINI_FALLBACK_CHAIN,
        invoker: Callable[[str, str, str | None], Any] | None = None,
    ) -> None:
        self.secret_manager = secret_manager or SecretManager()
        self.secret_name = secret_name
        self.fallback_chain = fallback_chain
        # 允許測試注入自訂 invoker 以驗證備援鏈與 Reasoning Shield，無須消耗真實配額
        self._custom_invoker = invoker

    def _resolve_api_key(self) -> str | None:
        return (
            self.secret_manager.get_secret(self.secret_name, requester="models_engine.gemini")
            or self.secret_manager.get_secret("GOOGLE_API_KEY", requester="models_engine.gemini")
        )

    def is_available(self) -> bool:
        """檢查是否已有自訂呼叫器或合法的 GEMINI_API_KEY / GOOGLE_API_KEY。"""
        if self._custom_invoker is not None:
            return True
        return self._resolve_api_key() is not None

    def _extract_response_text(self, raw_response: Any) -> str:
        """從 google-genai 回應物件安全擷取文字，並優先濾除 `thought=True` 的 part。"""
        if isinstance(raw_response, str):
            return apply_reasoning_shield(raw_response)

        # 若為 google-genai GenerateContentResponse，優先逐一檢查 candidates[].content.parts
        candidates = getattr(raw_response, "candidates", None)
        if candidates:
            for cand in candidates:
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) if content is not None else None
                if parts:
                    filtered = extract_non_thought_text(list(parts))
                    if filtered.strip():
                        return apply_reasoning_shield(filtered)

        # 若為字典型回應結構（例如 mock 或 REST JSON）
        if isinstance(raw_response, dict):
            parts = raw_response.get("parts")
            if isinstance(parts, list):
                return apply_reasoning_shield(extract_non_thought_text(parts))
            return apply_reasoning_shield(str(raw_response.get("text", "")))

        raw_text = getattr(raw_response, "text", "") or ""
        return apply_reasoning_shield(str(raw_text))

    def _invoke_single_model(self, model_name: str, prompt: str, system_prompt: str | None) -> Any:
        if self._custom_invoker is not None:
            return self._custom_invoker(model_name, prompt, system_prompt)

        api_key = self._resolve_api_key()
        if not api_key:
            raise SoulError(
                SoulErrorCode.S007,
                reason=f"尚未設定 `{self.secret_name}` 或 `GOOGLE_API_KEY` 環境變數。",
                location="models_engine.gemini",
                resource=model_name,
            )

        from google import genai
        from google.genai import types

        # AQ. 開頭為 Google Vertex AI Express API Key，自動啟用 vertexai=True
        client = (
            genai.Client(api_key=api_key, vertexai=True)
            if api_key.startswith("AQ.")
            else genai.Client(api_key=api_key)
        )
        # Gemma 系列部分模型不接受獨立 system_instruction，安全合併至 contents
        if model_name.startswith("gemma-") and system_prompt:
            combined_prompt = f"[System Instructions]\n{system_prompt}\n\n[User Request]\n{prompt}"
            return client.models.generate_content(model=model_name, contents=combined_prompt)

        config = types.GenerateContentConfig(system_instruction=system_prompt) if system_prompt else None
        return client.models.generate_content(model=model_name, contents=prompt, config=config)

    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> ModelResponse:
        """依序沿著五層備援鏈呼叫模型，直到成功取得通過 Reasoning Shield 清理的回應。"""
        errors: list[str] = []
        tried: list[str] = []

        for model_name in self.fallback_chain:
            tried.append(model_name)
            try:
                raw_resp = self._invoke_single_model(model_name, prompt, system_prompt)
                cleaned_text = self._extract_response_text(raw_resp)
                if cleaned_text.strip():
                    return ModelResponse(
                        provider=self.provider_name,
                        model=model_name,
                        text=cleaned_text,
                        fallback_history=tried,
                    )
                errors.append(f"{model_name}: 回傳空白內容")
            except Exception as exc:
                errors.append(f"{model_name}: {exc}")

        raise SoulError(
            SoulErrorCode.S006,
            reason=f"Gemini/Gemma 備援鏈所有模型皆呼叫失敗：{' | '.join(errors)}",
            location="models_engine.gemini",
            resource=",".join(self.fallback_chain),
        )

    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any] | list[Any]:
        """執行備援鏈呼叫並通過防彈級 JSON 解析管線回傳結構化資料。"""
        resp = self.generate_text(prompt, system_prompt=system_prompt)
        return parse_bulletproof_json(resp.text)
