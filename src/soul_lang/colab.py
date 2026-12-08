"""Soul Loop Soul — Google Colab & Notebook 超精簡互動套件（兩三行完成降靈對話）。

靈感源自課程助教以 Google Colab 搭配吳恩達（Andrew Ng）`aisuite` 實作 AI 聊天機器人的經驗：
讓使用者只需極少資料與兩三行程式碼，就能自動下載示範資料夾、建立自帶知識庫與風格外貌的 AI 角色，
並直接使用 Colab 免費 GPU/CPU 跑輕量開源 LLM 或接雲端 API 展開多輪記憶對話。
"""

from __future__ import annotations

import io
import shutil
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.models_engine.bulletproof import apply_reasoning_shield
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import ChatTurnResult, SoulEntityRuntime
from soul_lang.security.secrets import SecretManager, auto_discover_and_bind_api_keys
from soul_lang.workspace_manager import AdaptiveCreateResult, adaptive_create_soul

DEFAULT_REPO_ZIP_URL = "https://github.com/ShiroSakuraEGS/soul-loop-soul/archive/refs/heads/main.zip"
DEFAULT_COLAB_HF_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"


class LocalTransformersAdapter(BaseModelAdapter):
    """專為 Google Colab 免費 GPU / CPU 設計的輕量開源 LLM 適配器（Hugging Face Transformers）。"""

    provider_name = "colab_local_llm"

    def __init__(
        self,
        model_id: str = DEFAULT_COLAB_HF_MODEL,
        *,
        max_new_tokens: int = 384,
        temperature: float = 0.7,
        _pipeline_factory: Any = None,
    ) -> None:
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self.temperature = temperature
        self._pipeline_factory = _pipeline_factory
        self._pipe: Any = None

    def is_available(self) -> bool:
        """檢查環境是否已安裝 `transformers`（或已注入測試工廠）。"""
        if self._pipeline_factory is not None:
            return True
        try:
            import transformers  # noqa: F401

            return True
        except ImportError:
            return False

    def _get_pipeline(self) -> Any:
        if self._pipe is not None:
            return self._pipe
        if self._pipeline_factory is not None:
            self._pipe = self._pipeline_factory(self.model_id)
            return self._pipe

        import torch
        from transformers import pipeline

        device_map = "auto" if torch.cuda.is_available() else None
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        self._pipe = pipeline(
            "text-generation",
            model=self.model_id,
            torch_dtype=dtype,
            device_map=device_map,
        )
        return self._pipe

    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> ModelResponse:
        """以 Colab 本機 GPU/CPU 執行輕量 LLM 推理並通過 Reasoning Shield 清理。"""
        pipe = self._get_pipeline()
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        outputs = pipe(
            messages,
            max_new_tokens=self.max_new_tokens,
            do_sample=self.temperature > 0,
            temperature=self.temperature if self.temperature > 0 else None,
            return_full_text=False,
        )
        raw = outputs[0]["generated_text"] if isinstance(outputs, list) and outputs else str(outputs)
        if isinstance(raw, list) and raw:
            # 部分新版本 transformers 會回傳對話訊息串列
            last = raw[-1]
            raw = last.get("content", str(last)) if isinstance(last, dict) else str(last)
        cleaned = apply_reasoning_shield(str(raw))
        return ModelResponse(
            provider=self.provider_name,
            model=self.model_id,
            text=cleaned.strip(),
            fallback_history=[self.model_id],
        )

    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any] | list[Any]:
        from soul_lang.models_engine.bulletproof import parse_bulletproof_json

        resp = self.generate_text(prompt, system_prompt=system_prompt)
        return parse_bulletproof_json(resp.text)


def download_demo_workspace(
    target_dir: str | Path = "./soul_demo_workspace",
    *,
    overwrite: bool = False,
    repo_zip_url: str = DEFAULT_REPO_ZIP_URL,
) -> Path:
    """一鍵取得 `interactive_demo_workspace` 示範資料夾（本機優先複製，Colab 自動從 GitHub 下載）。"""
    dest = Path(target_dir).resolve()
    if dest.exists() and not overwrite:
        return dest
    if dest.exists() and overwrite:
        shutil.rmtree(dest)

    # 1. 若位於本機專案原始碼目錄，直接複製 examples/interactive_demo_workspace
    local_candidate = Path(__file__).resolve().parents[2] / "examples" / "interactive_demo_workspace"
    if local_candidate.is_dir():
        shutil.copytree(local_candidate, dest)
        return dest

    # 2. 在 Google Colab 或外部環境：自動從 GitHub 下載 main.zip 並解壓示範資料夾
    dest.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(repo_zip_url, timeout=30) as resp:
        zip_bytes = resp.read()

    prefix_marker = "examples/interactive_demo_workspace/"
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for member in zf.infolist():
            if prefix_marker not in member.filename or member.is_dir():
                continue
            rel = member.filename.split(prefix_marker, 1)[1]
            if not rel:
                continue
            out_file = dest / rel
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_bytes(zf.read(member.filename))

    return dest


class ColabSoulSession:
    """面向 Colab / Jupyter 的極簡互動對話工作階段（類似 aisuite 的直覺操作體驗）。"""

    def __init__(
        self,
        workspace: Path,
        runtime: SoulEntityRuntime,
        created: AdaptiveCreateResult | None = None,
        *,
        local_adapter: BaseModelAdapter | None = None,
    ) -> None:
        self.workspace = workspace
        self.runtime = runtime
        self.created = created
        self.local_adapter = local_adapter
        self.session_id = "colab_session"

    @property
    def name(self) -> str:
        return self.runtime.entity.name

    @property
    def appearance(self) -> str:
        return self.runtime.entity.identity.appearance

    @property
    def style_archetype(self) -> str:
        return self.runtime.entity.identity.style_archetype

    def profile(self) -> dict[str, Any]:
        """回傳目前 AI 角色／Agent 的結構化檔案（含自動生成的風格、性格、外貌與 System Prompt）。"""
        ent = self.runtime.entity
        return {
            "name": ent.name,
            "entity_type": ent.entity_type.value,
            "role": ent.identity.role,
            "language": ent.identity.language,
            "style_archetype": ent.identity.style_archetype,
            "traits": ent.identity.personality.traits,
            "speaking_style": ent.identity.personality.speaking_style,
            "appearance": ent.identity.appearance,
            "knowledge_sources": ent.knowledge.sources,
            "knowledge_chunks": len(self.runtime.knowledge.chunks),
            "system_prompt": ent.identity.generated_system_prompt,
        }

    def chat(self, message: str, *, use_model: bool = True, print_reply: bool = False) -> ChatTurnResult:
        """送出訊息並取得附來源引用與持久記憶的回覆。"""
        turn = self.runtime.chat(message, session_id=self.session_id, use_model=use_model)
        if print_reply:
            cite_str = f"\n[引用來源：{', '.join(dict.fromkeys(turn.citations))}]" if turn.citations else ""
            print(f"✦ {turn.entity_name} ({turn.model or turn.mode}):\n{turn.reply}{cite_str}")
        return turn

    def launch_web(
        self,
        *,
        port: int = 8000,
        mode: str = "window",
        height: int = 760,
        use_model: bool = True,
        share: bool = False,
        expire: str = "2h",
        code: str | None = None,
        max_per_user: int = 30,
        rate_limit: int = 30,
        run_trial: bool = False,
    ) -> Any:
        """在背景啟動 Soul Web Studio（8000 埠），支援 Colab 專屬 Proxy 或 `--share` Cloudflare 臨時分享結界。

        參數：
        - `port`: 監聽埠號（預設 8000）。
        - `mode`: `"window"`（Colab 顯示可點擊的專屬網頁連結）或 `"iframe"`（直接內嵌在儲存格中）。
        - `share`: 設為 `True` 時透過 Cloudflare Quick Tunnel 產生公開分享網址與 QR code（學生跨網段可直接掃碼對話）。
        - `expire`: 分享連結時效（預設 `"2h"`）。
        - `code`: 選填課堂代碼（訪客需輸入正確代碼才能進入）。
        - `run_trial`: 設為 `True` 時於開啟分享前自動執行 4 類靈魂試煉。
        """
        import threading
        import time

        import uvicorn

        from soul_lang.web_server import create_soul_web_app

        share_mgr = None
        tunnel = None
        if share:
            from soul_lang.design.trial_runner import run_soul_trial, verify_share_trial_gate
            from soul_lang.share.manager import ShareConfig, ShareSessionManager
            from soul_lang.share.tunnel import CloudflaredTunnelManager, parse_duration_seconds

            if run_trial:
                run_soul_trial(self.runtime, use_model=use_model)
            # 所有專案開啟臨時分享結界前皆須通過 4 類自動試煉
            verify_share_trial_gate(self.runtime)

            expire_sec = parse_duration_seconds(expire)
            tunnel = CloudflaredTunnelManager()
            share_mgr = ShareSessionManager(
                self.runtime.package_dir,
                ShareConfig(
                    enabled=True,
                    expire_seconds=expire_sec,
                    code=code,
                    max_per_guest=max_per_user,
                    global_rpm=rate_limit,
                    guest_log_retention_days=7,
                ),
                tunnel=tunnel,
            )

        web_app, _rt, _keys = create_soul_web_app(
            self.workspace,
            probe_local_models=False,
            default_use_model=use_model,
            auto_discover_api=False,
            runtime=self.runtime,
            share_manager=share_mgr,
        )

        config = uvicorn.Config(web_app, host="127.0.0.1", port=port, log_level="warning")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        time.sleep(0.8)

        # 若啟用 share，啟動 Cloudflare Quick Tunnel（Colab 自身 Proxy 僅筆記本擁有者可用，故改走 cloudflared）
        if share and share_mgr is not None and tunnel is not None:
            from soul_lang.share.qr import render_qr_svg, render_qr_terminal

            try:
                public_url = tunnel.start(f"http://127.0.0.1:{port}", timeout_seconds=30.0)
                share_mgr.activate(public_url)
                setattr(server, "share_url", public_url)
                setattr(server, "tunnel", tunnel)
                setattr(server, "share_manager", share_mgr)

                print(f"✦ 臨時分享結界已開啟（有效時間 {expire}）：{public_url}")
                if code:
                    print(f"  課堂代碼：{code}")
                try:
                    from IPython.display import HTML, display  # type: ignore[import-not-found]

                    svg = render_qr_svg(public_url, module_px=6)
                    code_badge = f"<p><b>課堂代碼：</b><code>{code}</code></p>" if code else ""
                    display(
                        HTML(
                            f'<div style="background:#fff;color:#0A0D14;border:2px solid #0A0D14;padding:16px;'
                            f'display:inline-block;font-family:sans-serif;box-shadow:4px 4px 0 #0A0D14;">'
                            f'<div style="font-weight:900;margin-bottom:8px;">✦ Soul Loop Soul · 課堂臨時分享結界</div>'
                            f'<div>{svg}</div>'
                            f'<p style="margin:8px 0 4px;"><a href="{public_url}" target="_blank">{public_url}</a></p>'
                            f'{code_badge}'
                            f'<p style="font-size:12px;color:#475569;margin:0;">訪客模式已鎖定為純聊天｜時效：{expire}</p>'
                            f'</div>'
                        )
                    )
                except ImportError:
                    print(render_qr_terminal(public_url))
            except Exception as exc:
                print(f"⚠ 無法建立 Cloudflare 臨時分享結界（{exc}），已自動降級為本機／Colab 單人模式。")

        # 若位於 Google Colab，仍同時開啟老師端管理介面（Colab 內建 Port Proxy）
        try:
            from google.colab import output as colab_output  # type: ignore[import-not-found]

            if mode.lower() == "iframe":
                print(f"✦ 已在 Colab 內嵌啟動 Soul Web Studio（Port {port}）")
                colab_output.serve_kernel_port_as_iframe(port, height=height)
            else:
                print(f"✦ Soul Web Studio 主持端已啟動（Port {port}），點擊下方專屬連結開啟完整介面：")
                colab_output.serve_kernel_port_as_window(port)
        except ImportError:
            print(f"✦ Soul Web Studio 主持端已啟動：http://127.0.0.1:{port}/")

        return server

    def launch_interactive(self, *, use_model: bool = True) -> None:
        """在 Colab / 終端機啟動連續互動對話迴圈（輸入 exit 離開）。"""
        print(f"✦ {self.name} 已降臨！（輸入 exit 結束對話）")
        if self.style_archetype:
            print(f"  風格原型：{self.style_archetype}")
        if self.appearance:
            print(f"  外貌設定：{self.appearance}")
        print("-" * 60)
        while True:
            try:
                user_msg = input("你 > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n已結束互動。")
                break
            if not user_msg:
                continue
            if user_msg.lower() in {"exit", "quit", "bye", "離開"}:
                print(f"✦ {self.name}：下次見！")
                break
            self.chat(user_msg, use_model=use_model, print_reply=True)
            print()


def summon(
    folder: str | Path | None = None,
    *,
    entity_type: str = "character",
    name: str | None = None,
    goal: str | None = None,
    model: str = "auto",
    hf_model: str = DEFAULT_COLAB_HF_MODEL,
    api_key: str | None = None,
    provider: str = "google_gemini",
    demo_dir: str | Path = "./soul_demo_workspace",
) -> ColabSoulSession:
    """兩三行程式碼完成「資料夾 → 自適應降靈 → 可對話 AI 角色／Agent」。

    參數：
    - `folder`: 目標資料夾路徑；若省略（`None`），自動下載示範資料夾！
    - `entity_type`: `"character"`（自動依資料夾風格隨機生成性格與外貌）或 `"agent"`（任務導向）。
    - `model`: `"auto"`（自動偵測 API Key，否則降級檢索）或 `"colab_llm"`（用 Colab 運算資源跑輕量開源 LLM）。
    - `hf_model`: 當 `model="colab_llm"` 時使用的 Hugging Face 模型（預設 `Qwen/Qwen2.5-0.5B-Instruct`）。
    - `api_key`: 可選直接傳入的 API Key（僅存於記憶體，絕不寫入磁碟）。
    """
    ws = Path(folder).resolve() if folder is not None else download_demo_workspace(demo_dir)
    pkg_dir = ws / ".soul_package"

    created: AdaptiveCreateResult | None = None
    if not (pkg_dir / "entity.json").exists():
        created = adaptive_create_soul(
            ws,
            syntax_mode="zh",
            entity_type=entity_type,
            goal=goal,
            name=name,
        )

    # 自動安全綁定資料夾內或傳入的 API 金鑰（僅存於記憶體）
    sm, _detected = auto_discover_and_bind_api_keys(ws)
    if api_key:
        env_key = "OPENAI_API_KEY" if provider.lower() == "openai" else "GEMINI_API_KEY"
        sm.set_runtime_secret(env_key, api_key, source="colab.summon")

    reg = ModelRegistry(secret_manager=sm)
    local_adapter: LocalTransformersAdapter | None = None

    if model.lower() in ("colab_llm", "local_llm", "transformers"):
        local_adapter = LocalTransformersAdapter(model_id=hf_model)
        if local_adapter.is_available():
            # 註冊為最高優先的本機 Colab 模型適配器
            reg.adapters["colab_local_llm"] = local_adapter
            orig_select = reg.select_adapter

            def _prefer_colab_local(*, preferred_provider: str = "AUTO", strategy: str = "BALANCED", probe_local: bool = True):
                return local_adapter if local_adapter.is_available() else orig_select(
                    preferred_provider=preferred_provider, strategy=strategy, probe_local=probe_local
                )

            reg.select_adapter = _prefer_colab_local  # type: ignore[method-assign]

    rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=False)
    return ColabSoulSession(ws, rt, created, local_adapter=local_adapter)
