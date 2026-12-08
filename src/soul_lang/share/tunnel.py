"""Soul Loop Soul 0.3.2 — Cloudflare Quick Tunnel 自動下載與生命週期管理器。

運作流程：
1. 先從 PATH 尋找 `cloudflared`；找不到則檢查使用者快取目錄 `~/.soul/bin/`。
2. 若尚未安裝，依作業系統與 CPU 架構自動從 Cloudflare 官方 GitHub Releases 下載。
3. 在背景啟動 `cloudflared tunnel --url http://127.0.0.1:<port>`，透過正則擷取
   `https://<random>.trycloudflare.com` 公開網址。
4. 支援到期自動關閉（預設 2 小時）、`Ctrl+C`、`soul stop` 與網頁「結束分享」同步終止子行程。
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

import httpx

from soul_lang.errors import SoulError, SoulErrorCode

TRYCLOUDFLARE_URL_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
_DURATION_TOKEN_RE = re.compile(r"(\d+)\s*([smhdSMHD])")


def parse_duration_seconds(raw: str | int | None, *, default_seconds: int = 7200) -> int:
    """將時效字串（如 `2h`、`30m`、`1h30m`、`90s`）解析為秒數（預設 2 小時 = 7200 秒）。"""
    if raw is None:
        return default_seconds
    if isinstance(raw, int):
        return max(10, raw)
    txt = str(raw).strip()
    if not txt:
        return default_seconds
    if txt.isdigit():
        return max(10, int(txt))

    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    total = 0
    matched_any = False
    for num_str, unit in _DURATION_TOKEN_RE.findall(txt):
        matched_any = True
        total += int(num_str) * mult[unit.lower()]
    if not matched_any or total <= 0:
        raise SoulError(
            SoulErrorCode.S018,
            reason=f"無法解析分享時效 `{raw}`（支援格式如 `30m`、`2h`、`1h30m`、`120s`）。",
            location="share.tunnel.parse_duration_seconds",
        )
    return max(10, total)


def default_cloudflared_cache_dir() -> Path:
    """回傳使用者快取目錄下的 `cloudflared` 存放路徑（`~/.soul/bin`）。"""
    return (Path.home() / ".soul" / "bin").resolve()


def _resolve_cloudflared_download_url() -> tuple[str, str]:
    """依目前 OS 與 CPU 架構回傳 `(官方下載 URL, 目標檔名)`。"""
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    base = "https://github.com/cloudflare/cloudflared/releases/latest/download"

    if sys_name == "windows":
        fname = "cloudflared-windows-amd64.exe" if "64" in machine or "amd" in machine or "x86_64" in machine else "cloudflared-windows-386.exe"
        return f"{base}/{fname}", "cloudflared.exe"
    if sys_name == "darwin":
        fname = "cloudflared-darwin-arm64.tgz" if "arm" in machine or "aarch64" in machine else "cloudflared-darwin-amd64.tgz"
        return f"{base}/{fname}", fname
    # Linux（含 Google Colab）
    if "arm64" in machine or "aarch64" in machine:
        return f"{base}/cloudflared-linux-arm64", "cloudflared"
    return f"{base}/cloudflared-linux-amd64", "cloudflared"


def find_or_download_cloudflared(
    *,
    cache_dir: Path | None = None,
    auto_download: bool = True,
) -> Path:
    """依序尋找 PATH → `~/.soul/bin/`，找不到時自動從 Cloudflare 官方下載執行檔。"""
    in_path = shutil.which("cloudflared")
    if in_path:
        return Path(in_path).resolve()

    cdir = cache_dir or default_cloudflared_cache_dir()
    exe_name = "cloudflared.exe" if platform.system().lower() == "windows" else "cloudflared"
    cached_bin = cdir / exe_name
    if cached_bin.is_file() and cached_bin.stat().st_size > 100_000:
        return cached_bin

    if not auto_download:
        raise SoulError(
            SoulErrorCode.S018,
            reason="找不到 `cloudflared` 執行檔，且已停用自動下載。",
            location="share.tunnel",
            suggestion="請安裝 Cloudflare `cloudflared` 或啟用自動下載；本機模式不受影響。",
        )

    url, dl_name = _resolve_cloudflared_download_url()
    cdir.mkdir(parents=True, exist_ok=True)
    tmp_path = cdir / f"{dl_name}.downloading"
    try:
        with httpx.Client(timeout=httpx.Timeout(60.0), follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                resp.raise_for_status()
                with tmp_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=65536):
                        if chunk:
                            fh.write(chunk)

        if dl_name.endswith(".tgz"):
            import tarfile

            with tarfile.open(tmp_path, "r:gz") as tf:
                member = next((m for m in tf.getmembers() if m.name.endswith("cloudflared")), None)
                if member is None:
                    raise RuntimeError("下載之 tgz 封裝內找不到 cloudflared 執行檔")
                extracted = tf.extractfile(member)
                if extracted is None:
                    raise RuntimeError("無法解壓縮 cloudflared 執行檔")
                cached_bin.write_bytes(extracted.read())
            tmp_path.unlink(missing_ok=True)
        else:
            tmp_path.replace(cached_bin)

        if platform.system().lower() != "windows":
            cached_bin.chmod(cached_bin.stat().st_mode | stat.S_IEXEC)
        return cached_bin
    except Exception as exc:
        tmp_path.unlink(missing_ok=True)
        raise SoulError(
            SoulErrorCode.S018,
            reason=f"無法自動下載 `cloudflared`（可能沒有網路或 GitHub 連線受阻）：{exc}",
            location="share.tunnel.find_or_download_cloudflared",
            resource=url,
            suggestion="請確認網路連線，或手動安裝 cloudflared 至 PATH；本機 `http://127.0.0.1:8000` 照常運作。",
        ) from exc


class CloudflaredTunnelManager:
    """管理單一 Cloudflare Quick Tunnel 子行程與公開網址擷取。"""

    def __init__(
        self,
        *,
        binary_path: Path | None = None,
        cache_dir: Path | None = None,
        custom_starter: Callable[[str], str] | None = None,
    ) -> None:
        self.binary_path = binary_path
        self.cache_dir = cache_dir
        # 允許測試注入 mock starter，無需真實連網
        self._custom_starter = custom_starter
        self._proc: subprocess.Popen[str] | None = None
        self.public_url: str | None = None
        self._recent_logs: list[str] = []
        self._stop_event = threading.Event()

    def start(self, local_url: str, *, timeout_seconds: float = 30.0) -> str:
        """啟動 Quick Tunnel 並於時限內擷取 `https://xxx.trycloudflare.com` 網址。"""
        if self._custom_starter is not None:
            url = self._custom_starter(local_url)
            self.public_url = url
            return url

        exe = self.binary_path or find_or_download_cloudflared(cache_dir=self.cache_dir)
        cmd = [str(exe), "tunnel", "--url", local_url, "--no-autoupdate"]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:
            raise SoulError(
                SoulErrorCode.S018,
                reason=f"無法啟動 `cloudflared` 分享通道：{exc}",
                location="share.tunnel.start",
                suggestion="本機模式不受影響，請檢查防毒軟體或手動執行 `cloudflared --version` 確認。",
            ) from exc

        found_event = threading.Event()

        def _reader() -> None:
            assert self._proc is not None and self._proc.stdout is not None
            for line in self._proc.stdout:
                stripped = line.strip()
                if stripped:
                    self._recent_logs.append(stripped)
                    if len(self._recent_logs) > 40:
                        self._recent_logs.pop(0)
                    m = TRYCLOUDFLARE_URL_RE.search(stripped)
                    if m and self.public_url is None:
                        self.public_url = m.group(0)
                        found_event.set()
                if self._stop_event.is_set():
                    break

        t = threading.Thread(target=_reader, daemon=True)
        t.start()

        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if found_event.wait(timeout=0.25):
                assert self.public_url is not None
                return self.public_url
            if self._proc.poll() is not None:
                break

        self.stop()
        tail = " | ".join(self._recent_logs[-4:]) or "無輸出日誌"
        raise SoulError(
            SoulErrorCode.S018,
            reason=f"等待 Cloudflare Quick Tunnel 公開網址逾時（{int(timeout_seconds)} 秒內未取得連結；日誌：{tail}）。",
            location="share.tunnel.start",
            suggestion="請檢查網路連線或防火牆是否允許連至 Cloudflare；本機 Web Studio 仍可正常使用。",
        )

    def stop(self) -> None:
        """立即關閉 `cloudflared` 背景行程，使分享網址失效。"""
        self._stop_event.set()
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=4)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            finally:
                self._proc = None
        self.public_url = None

    @property
    def is_running(self) -> bool:
        if self._custom_starter is not None:
            return self.public_url is not None
        return self._proc is not None and self._proc.poll() is None and self.public_url is not None
