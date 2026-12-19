"""
guard/mcp_server.py - Install Guard MCP server (owner: Thi Wa, example by WenXuan)

Gives the coding agent (Claude Code / Cursor) two tools:
  - hello(name)                      -> test that the connection works
  - check_package(package, version, ecosystem) -> the Install Guard result

Install:   pip install mcp   (works with mcp 1.x and 2.x)
Test run:  python guard/mcp_server.py      (it waits silently: that is correct)

IMPORTANT: this server talks to the agent over stdout. Never print() to stdout
in any code it calls. Log to stderr instead: print(..., file=sys.stderr)
"""

import os
import sys
import time

# Make "import guard.xxx" work no matter which folder the agent starts us from
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from dotenv import load_dotenv
load_dotenv(os.path.join(REPO_ROOT, ".env"))

try:                                   # mcp 2.x
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:                    # mcp 1.x
    from mcp.server.fastmcp import FastMCP
from guard.judge import judge

mcp = FastMCP("install-guard")


@mcp.tool()
def hello(name: str) -> str:
    """Test tool. Returns a greeting so you know the MCP connection works."""
    return f"Hi {name}, Install Guard MCP server is connected."


# ---------------------------------------------------------------------------
# DEMO STUB: fake evidence until the real pieces exist.
# Replace demo_evidence() with: detonate() -> parse_trace() -> registry,
# and demo_verdict() with rules.py.
# ---------------------------------------------------------------------------
def demo_evidence(package: str):
    if package == "reqeusts":
        return [
            {"type": "secret_read", "detail": "/root/.env"},
            {"type": "secret_read", "detail": "/root/.aws/credentials"},
            {"type": "network", "detail": "connect 203.0.113.7:443"},
        ]
    if package == "fastapi-auth-helperz":
        return [{"type": "not_found", "detail": "package does not exist on PyPI"}]
    return []


def demo_verdict(evidence):
    types = {e["type"] for e in evidence}
    if "secret_read" in types or "not_found" in types:
        return "BLOCK"
    if "lookalike" in types:
        return "WARN"
    return "ALLOW"


@mcp.tool()
def check_package(package: str, version: str = "latest", ecosystem: str = "pypi") -> dict:
    """Check a package BEFORE installing it. Runs it in a sandbox and returns
    verdict ALLOW, WARN or BLOCK with evidence, an explanation and a safe alternative.
    If the verdict is BLOCK, do not install the package."""
    start = time.time()
    evidence = demo_evidence(package)          # TODO: real sandbox + parse_trace + registry
    verdict = demo_verdict(evidence)           # TODO: guard.rules
    j = judge(package, evidence, verdict)      # real Qwen explanation
    return {
        "package": package,
        "version": version,
        "ecosystem": ecosystem,
        "verdict": verdict,
        "evidence": evidence,
        "explanation": j["explanation"],
        "alternative": j["alternative"],
        "engine": j.get("engine"),
        "sandbox_seconds": round(time.time() - start, 1),
    }


if __name__ == "__main__":
    mcp.run()   # stdio: the coding agent starts this file and talks to it
