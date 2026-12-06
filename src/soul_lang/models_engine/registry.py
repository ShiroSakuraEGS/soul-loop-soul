"""模型註冊表與自動供應商選擇器（規格書第 11.4 節）。"""

from __future__ import annotations

from dataclasses import dataclass

from soul_lang.models_engine.base import BaseModelAdapter
from soul_lang.models_engine.gemini_adapter import GeminiGemmaAdapter
from soul_lang.models_engine.ollama_adapter import OllamaAdapter
from soul_lang.models_engine.openai_adapter import OpenAIAdapter
from soul_lang.security.secrets import SecretManager


@dataclass
class ProviderStatus:
    """單一模型供應商的可用性診斷結果。"""

    provider: str
    available: bool
    detail: str


class ModelRegistry:
    """管理多個模型供應商並依策略（AUTO / LOCAL_FIRST / CLOUD_FIRST / PRIVACY_FIRST）自動選擇。"""

    def __init__(self, *, secret_manager: SecretManager | None = None) -> None:
        self.secret_manager = secret_manager or SecretManager()
        self.adapters: dict[str, BaseModelAdapter] = {
            "google_gemini": GeminiGemmaAdapter(secret_manager=self.secret_manager),
            "openai": OpenAIAdapter(secret_manager=self.secret_manager),
            "ollama": OllamaAdapter(),
        }

    def check_providers(self, *, probe_local: bool = True) -> list[ProviderStatus]:
        """檢測所有已註冊模型供應商的就緒狀態。"""
        statuses: list[ProviderStatus] = []
        for name, adapter in self.adapters.items():
            if name == "ollama" and not probe_local:
                statuses.append(ProviderStatus(provider=name, available=False, detail="未探測本地服務（離線模式）"))
                continue
            avail = adapter.is_available()
            if name == "google_gemini":
                detail = "已設定 GEMINI_API_KEY / GOOGLE_API_KEY（啟用五層備援鏈）" if avail else "缺少 GEMINI_API_KEY"
            elif name == "openai":
                detail = "已設定 OPENAI_API_KEY" if avail else "缺少 OPENAI_API_KEY"
            else:
                detail = "本地 Ollama 服務已啟動" if avail else "本地 Ollama 服務未啟動"
            statuses.append(ProviderStatus(provider=name, available=avail, detail=detail))
        return statuses

    def select_adapter(
        self,
        *,
        preferred_provider: str = "AUTO",
        strategy: str = "BALANCED",
        probe_local: bool = True,
    ) -> BaseModelAdapter | None:
        """依偏好與排程策略選出第一個可用模型供應商；無可用連線時回傳 None（不拋錯）。"""
        pref = preferred_provider.upper()
        if pref in ("GOOGLE", "GEMINI", "GEMMA", "GOOGLE_GEMINI"):
            ad = self.adapters["google_gemini"]
            return ad if ad.is_available() else None
        if pref == "OPENAI":
            ad = self.adapters["openai"]
            return ad if ad.is_available() else None
        if pref == "OLLAMA":
            ad = self.adapters["ollama"]
            return ad if (probe_local and ad.is_available()) else None

        # AUTO 策略排序
        strat = strategy.upper()
        if strat in ("LOCAL_FIRST", "PRIVACY_FIRST"):
            order = ["ollama"] if strat == "PRIVACY_FIRST" else ["ollama", "google_gemini", "openai"]
        elif strat == "CLOUD_FIRST":
            order = ["google_gemini", "openai", "ollama"]
        else:
            order = ["google_gemini", "openai", "ollama"]

        for name in order:
            if name == "ollama" and not probe_local:
                continue
            adapter = self.adapters[name]
            if adapter.is_available():
                return adapter
        return None
