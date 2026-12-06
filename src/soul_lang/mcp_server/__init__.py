"""Soul Loop Soul 官方 MCP Server 套件（星界迴路魔導中樞 / Astral Circuit Grimoire）。"""

from soul_lang.mcp_server.handlers import SoulMCPService
from soul_lang.mcp_server.lore import LangMode, SERVER_INSTRUCTIONS, normalize_lang
from soul_lang.mcp_server.server import create_mcp_server, main, run_mcp_server

__all__ = [
    "LangMode",
    "SERVER_INSTRUCTIONS",
    "SoulMCPService",
    "create_mcp_server",
    "main",
    "normalize_lang",
    "run_mcp_server",
]
