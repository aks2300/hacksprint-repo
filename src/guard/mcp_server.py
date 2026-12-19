"""guard/mcp_server.py - MCP tool for the coding agent (Claude Code, Cursor).

Thin client: forwards every call to the cloud API (API_URL in .env), so there
is no local API and every agent check shows up in /history.

    claude mcp add install-guard -- python src/guard/mcp_server.py
"""
import os

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer  # mcp 2.x (FastMCP was renamed)

load_dotenv()
API_URL = os.environ.get("API_URL", "").rstrip("/")

mcp = MCPServer("install-guard")


@mcp.tool()
def check_package(package: str, version: str = "latest", ecosystem: str = "pypi") -> dict:
    """Call BEFORE installing any Python package. Install Guard installs it in an
    isolated cloud sandbox holding fake secrets and returns ALLOW, WARN or BLOCK,
    with evidence, an explanation and a safer alternative if there is one.
    Never install a package whose verdict is BLOCK."""
    if not API_URL:
        return {"verdict": "WARN", "explanation": "API_URL is not set; run deploy/deploy.py first."}
    r = httpx.post(f"{API_URL}/check", timeout=180,
                   json={"package": package, "version": version, "ecosystem": ecosystem})
    r.raise_for_status()
    data = r.json()
    return {k: data.get(k) for k in ("package", "verdict", "explanation", "alternative", "evidence")}


if __name__ == "__main__":
    mcp.run()
