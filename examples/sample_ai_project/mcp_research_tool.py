"""範例 MCP Server 腳本（用於驗證 Soul 探索器識別為 MCP + UNTRUSTED_CODE 且絕不自動執行）。"""

# 假想的 FastMCP 工具定義（僅供靜態識別示範，不會在探索階段被執行）
SERVER_FRAMEWORK = "FastMCP"


def search_papers(query: str) -> list[str]:
    """模擬檢索研究文獻。"""
    return [f"Paper matching: {query}"]
