"""Soul Loop Soul 0.3.2 — 臨時分享結界套件（Cloudflared Quick Tunnel、QR Code、訪客模式與限流）。"""

from soul_lang.share.manager import GuestLogStore, GuestSession, ShareConfig, ShareSessionManager
from soul_lang.share.qr import generate_qr_matrix, render_qr_svg, render_qr_terminal
from soul_lang.share.tunnel import (
    TRYCLOUDFLARE_URL_RE,
    CloudflaredTunnelManager,
    default_cloudflared_cache_dir,
    find_or_download_cloudflared,
    parse_duration_seconds,
)

__all__ = [
    "ShareConfig",
    "GuestSession",
    "GuestLogStore",
    "ShareSessionManager",
    "CloudflaredTunnelManager",
    "TRYCLOUDFLARE_URL_RE",
    "parse_duration_seconds",
    "default_cloudflared_cache_dir",
    "find_or_download_cloudflared",
    "generate_qr_matrix",
    "render_qr_terminal",
    "render_qr_svg",
]
