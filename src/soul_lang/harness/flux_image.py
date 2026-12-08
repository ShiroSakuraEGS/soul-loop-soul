"""Flux / Pollinations.ai 生圖引擎（支援 Pollinations.ai 免費 Flux、Hugging Face、BFL、Together、Fal、Replicate）。"""

from __future__ import annotations

import base64
import re
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Callable

import httpx

from soul_lang.entities.schemas import SoulEntity
from soul_lang.harness.models import HarnessArtifact
from soul_lang.models_engine.base import BaseModelAdapter
from soul_lang.security.secrets import SecretManager


def _clean_single_line(text: str, max_len: int = 200) -> str:
    """清除換行與多餘空白，確保可安全放進 URL Path 不會觸發 400/414/502。"""
    flat = re.sub(r"[\r\n\t]+", " ", str(text or ""))
    flat = re.sub(r"\s{2,}", " ", flat).strip()
    # 移除容易造成 URL Path 斷裂的斜線與問號
    flat = flat.replace("/", " ").replace("?", " ").replace("#", " ")
    return flat[:max_len].strip()


def _truncate_encoded_prompt(prompt: str, max_encoded_len: int = 480) -> str:
    """確保 URL 編碼後的 Prompt 長度在安全門檻內（避免中文 UTF-8 編碼爆長）。"""
    clean = _clean_single_line(prompt, max_len=400)
    encoded = urllib.parse.quote(clean, safe="")
    if len(encoded) <= max_encoded_len:
        return encoded
    # 逐字縮短直至 URL 編碼長度符合安全上限
    lo, hi = 20, len(clean)
    best = clean[:20]
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = clean[:mid].rstrip()
        if len(urllib.parse.quote(cand, safe="")) <= max_encoded_len:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return urllib.parse.quote(best, safe="")


def _refine_prompt_with_llm(
    raw_prompt: str,
    user_message: str,
    *,
    behavior_mode: str,
    adapter: BaseModelAdapter | None,
) -> str:
    """若有已連線 LLM，將使用者的中文長段需求濃縮翻譯為精準簡短的英文 Flux 視覺提示詞。"""
    if adapter is None:
        return raw_prompt
    style_desc = (
        "clean technical infographic diagram, white background, crisp black sci-fi drafting linework, clear visual hierarchy"
        if behavior_mode == "agent"
        else "high-craft editorial anime sci-fi illustration, clean composition, crisp lighting, studio quality"
    )
    sys_msg = (
        "You are an expert FLUX image prompt engineer. Convert the user's request into ONE concise English image "
        "generation prompt (20-40 English words, single line, NO Chinese characters, NO markdown, NO quotes, NO line breaks). "
        f"Enforce visual style: {style_desc}."
    )
    try:
        resp = adapter.generate_text(
            f"User request: {_clean_single_line(user_message, 320)}",
            system_prompt=sys_msg,
            temperature=0.4,
            max_tokens=120,
        )
        refined = _clean_single_line(resp.text, max_len=260).strip('"\'` ')
        if len(refined) >= 16 and refined.isascii():
            return refined
    except Exception:
        pass
    return raw_prompt


def build_flux_prompt(
    entity: SoulEntity,
    user_message: str,
    knowledge_hits: list[dict[str, str]],
    *,
    behavior_mode: str = "character",
) -> str:
    """依據角色型（融入外貌與美學風格）或代理型（嚴格依資料視覺化）組裝單行安全 Flux 提示詞。"""
    clean_req = _clean_single_line(user_message, max_len=140)
    facts = ", ".join(
        _clean_single_line(h.get("heading") or Path(h.get("source", "")).stem, max_len=40)
        for h in knowledge_hits[:3]
        if h.get("heading") or h.get("source")
    )
    if behavior_mode == "agent":
        base = (
            f"Clean editorial technical visualization, white background with crisp black sci-fi drafting linework, "
            f"strictly grounded in factual concepts: {clean_req}"
        )
        if facts:
            base += f", referencing topics: {facts[:90]}"
        return _clean_single_line(base + ", ultra-crisp vector aesthetic, high readability", max_len=300)

    appearance_hint = (
        f" Character aura: {_clean_single_line(entity.identity.appearance, 90)}."
        if entity.identity.appearance
        else ""
    )
    return _clean_single_line(
        f"High-craft anime-editorial sci-fi illustration for character '{_clean_single_line(entity.name, 40)}'. "
        f"Scene request: {clean_req}.{appearance_hint} "
        f"Clean composition, crisp lighting, studio quality, detailed linework.",
        max_len=300,
    )


class FluxImageEngine:
    """透過 Flux 模型 API 生成圖像並儲存於 `artifacts/images/`（支援多種主流 Flux 供應商）。"""

    def __init__(
        self,
        artifacts_dir: Path,
        *,
        secret_manager: SecretManager | None = None,
        custom_invoker: Callable[[str, str], tuple[bytes, str]] | None = None,
        allow_pollinations_free: bool = True,
    ) -> None:
        self.image_dir = artifacts_dir / "images"
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.secret_manager = secret_manager or SecretManager()
        # 允許測試注入自訂圖片產生器，無須消耗真實額度
        self._custom_invoker = custom_invoker
        # 是否允許在無專屬金鑰時自動使用 Pollinations.ai 免費 Flux 端點
        self.allow_pollinations_free = allow_pollinations_free

    def _detect_flux_provider(self, preferred_provider: str = "flux") -> tuple[str, str] | None:
        """依偏好引擎與已設定金鑰決定實際生圖供應商（僅讀取記憶體／環境變數）。"""
        pref = (preferred_provider or "flux").strip().lower()

        # 若 .souls 明確指定 POLLINATIONS，優先走 Pollinations.ai（有金鑰則帶 Bearer，無金鑰若允許則走免費 Flux）
        if pref == "pollinations":
            pol_key = self.secret_manager.get_secret("POLLINATIONS_API_KEY", requester="harness.flux")
            if pol_key:
                return "pollinations_flux", pol_key
            if self.allow_pollinations_free:
                return "pollinations_flux_free", ""
            return None

        checks = (
            ("huggingface_flux", ("HF_TOKEN", "HUGGINGFACE_TOKEN")),
            ("bfl_flux", ("BFL_API_KEY",)),
            ("together_flux", ("TOGETHER_API_KEY",)),
            ("fal_flux", ("FAL_KEY",)),
            ("replicate_flux", ("REPLICATE_API_TOKEN",)),
            ("pollinations_flux", ("POLLINATIONS_API_KEY",)),
        )
        for provider, env_names in checks:
            for env in env_names:
                val = self.secret_manager.get_secret(env, requester="harness.flux")
                if val:
                    return provider, val

        # 皆未設定付費／專屬金鑰時，若允許則自動使用 Pollinations.ai 免費 Flux
        if self.allow_pollinations_free:
            return "pollinations_flux_free", ""
        return None

    def _invoke_flux_api(self, provider: str, api_key: str, prompt: str) -> tuple[bytes, str]:
        """呼叫對應 Flux 供應商 API 並回傳圖片位元組與 MIME 類型。"""
        if self._custom_invoker is not None:
            return self._custom_invoker(provider, prompt)

        timeout = httpx.Timeout(90.0)
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            if provider in ("pollinations_flux", "pollinations_flux_free"):
                encoded = _truncate_encoded_prompt(prompt, max_encoded_len=460)
                headers: dict[str, str] = {
                    "Accept": "image/*",
                    "User-Agent": "SoulLoopSoul/0.3",
                }
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                    # 有 POLLINATIONS_API_KEY 時優先走最新官方 gen.pollinations.ai，並以 image.pollinations.ai 備援
                    endpoints = (
                        f"https://gen.pollinations.ai/image/{encoded}?model=flux&width=1024&height=768&nologo=true",
                        f"https://image.pollinations.ai/prompt/{encoded}?model=flux&width=1024&height=768&nologo=true",
                    )
                else:
                    # 免金鑰免費模式僅使用支援免驗證的 image.pollinations.ai，避免誤打 gen.pollinations.ai 觸發 401
                    endpoints = (
                        f"https://image.pollinations.ai/prompt/{encoded}?model=flux&width=1024&height=768&nologo=true",
                        f"https://image.pollinations.ai/prompt/{encoded}?model=flux&width=768&height=512&nologo=true",
                    )
                last_err: Exception | None = None
                for url in endpoints:
                    try:
                        resp = client.get(url, headers=headers)
                        resp.raise_for_status()
                        ctype = resp.headers.get("content-type", "image/jpeg").split(";")[0].strip().lower()
                        if not ctype.startswith("image/") or len(resp.content) < 64:
                            raise RuntimeError(f"Pollinations 回傳非圖片內容（content-type={ctype}）")
                        return resp.content, ctype
                    except Exception as exc:
                        last_err = exc
                        continue
                hint = (
                    "（若免費通道繁忙，可至 https://enter.pollinations.ai 申請免費金鑰並設為 `POLLINATIONS_API_KEY`）"
                    if not api_key
                    else ""
                )
                raise RuntimeError(f"Pollinations.ai Flux 生成失敗：{last_err}{hint}")

            if provider == "huggingface_flux":
                resp = client.post(
                    "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"inputs": prompt},
                )
                resp.raise_for_status()
                return resp.content, resp.headers.get("content-type", "image/jpeg").split(";")[0]

            if provider == "bfl_flux":
                submit = client.post(
                    "https://api.bfl.ai/v1/flux-pro-1.1",
                    headers={"x-key": api_key, "Content-Type": "application/json"},
                    json={"prompt": prompt, "width": 1024, "height": 768},
                )
                submit.raise_for_status()
                polling_url = submit.json().get("polling_url")
                if not polling_url:
                    raise RuntimeError("BFL API 未回傳 polling_url")
                for _ in range(30):
                    time.sleep(1.5)
                    poll = client.get(polling_url, headers={"x-key": api_key})
                    poll.raise_for_status()
                    data = poll.json()
                    if data.get("status") == "Ready":
                        sample_url = data["result"]["sample"]
                        img = client.get(sample_url)
                        img.raise_for_status()
                        return img.content, "image/jpeg"
                    if data.get("status") in ("Error", "Failed"):
                        raise RuntimeError(f"BFL Flux 生成失敗：{data}")
                raise RuntimeError("BFL Flux 輪詢逾時")

            if provider == "together_flux":
                resp = client.post(
                    "https://api.together.xyz/v1/images/generations",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": "black-forest-labs/FLUX.1-schnell",
                        "prompt": prompt,
                        "width": 1024,
                        "height": 768,
                        "steps": 4,
                        "response_format": "b64_json",
                    },
                )
                resp.raise_for_status()
                b64 = resp.json()["data"][0]["b64_json"]
                return base64.b64decode(b64), "image/png"

            if provider == "fal_flux":
                resp = client.post(
                    "https://fal.run/fal-ai/flux/schnell",
                    headers={"Authorization": f"Key {api_key}", "Content-Type": "application/json"},
                    json={"prompt": prompt},
                )
                resp.raise_for_status()
                img_url = resp.json()["images"][0]["url"]
                img = client.get(img_url)
                img.raise_for_status()
                return img.content, "image/jpeg"

            if provider == "replicate_flux":
                resp = client.post(
                    "https://api.replicate.com/v1/models/black-forest-labs/flux-schnell/predictions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "Prefer": "wait",
                    },
                    json={"input": {"prompt": prompt}},
                )
                resp.raise_for_status()
                output = resp.json().get("output")
                img_url = output[0] if isinstance(output, list) else output
                img = client.get(img_url)
                img.raise_for_status()
                return img.content, "image/webp"

        raise RuntimeError(f"未知的 Flux 供應商：{provider}")

    def generate(
        self,
        entity: SoulEntity,
        user_message: str,
        knowledge_hits: list[dict[str, str]],
        *,
        behavior_mode: str = "character",
        adapter: BaseModelAdapter | None = None,
    ) -> HarnessArtifact:
        """執行 Flux / Pollinations 生圖；有連線模型時自動壓縮為精準單行英文 Prompt。"""
        artifact_id = f"img_{uuid.uuid4().hex[:10]}"
        base_prompt = build_flux_prompt(entity, user_message, knowledge_hits, behavior_mode=behavior_mode)
        flux_prompt = _refine_prompt_with_llm(
            base_prompt,
            user_message,
            behavior_mode=behavior_mode,
            adapter=adapter,
        )

        detected = self._detect_flux_provider(preferred_provider=entity.harness.image_provider)
        if detected is None and self._custom_invoker is None:
            return HarnessArtifact(
                artifact_id=artifact_id,
                kind="image",
                title="Flux / Pollinations 生圖提示詞（尚未設定金鑰）",
                status="missing_api_key",
                prompt_used=flux_prompt,
                provider=entity.harness.image_provider or "flux",
                behavior_mode=behavior_mode,
                detail=(
                    "尚未偵測到生圖 API 金鑰（且已停用 Pollinations 免金鑰模式）。"
                    "可於 `.souls` 設定 `生圖引擎 = POLLINATIONS` 免費使用 Pollinations.ai Flux，"
                    "或擇一設定環境變數：`POLLINATIONS_API_KEY`、`HF_TOKEN`、`BFL_API_KEY`、"
                    "`TOGETHER_API_KEY`、`FAL_KEY` 或 `REPLICATE_API_TOKEN`。"
                ),
            )

        provider, api_key = detected if detected is not None else ("custom_flux", "")
        try:
            img_bytes, mime = self._invoke_flux_api(provider, api_key, flux_prompt)
            ext = ".png" if "png" in mime else ".webp" if "webp" in mime else ".jpg"
            out_path = self.image_dir / f"{artifact_id}{ext}"
            out_path.write_bytes(img_bytes)
            return HarnessArtifact(
                artifact_id=artifact_id,
                kind="image",
                title=f"Flux 生圖 — {entity.name}",
                status="ready",
                file_path=str(out_path),
                preview_url=f"/api/artifacts/{artifact_id}",
                mime_type=mime,
                prompt_used=flux_prompt,
                provider=provider,
                behavior_mode=behavior_mode,
                detail=f"已透過 {provider}（FLUX）完成圖像生成。",
            )
        except Exception as exc:
            return HarnessArtifact(
                artifact_id=artifact_id,
                kind="image",
                title="Flux 生圖呼叫失敗",
                status="error",
                prompt_used=flux_prompt,
                provider=provider,
                behavior_mode=behavior_mode,
                detail=f"Flux API 呼叫失敗（{exc}），已保留生成提示詞供重試。",
            )
