"""guard/rules.py - decides the verdict. Qwen (guard/judge.py) only explains it."""


def decide(evidence: list[dict], registry: dict) -> str:
    types = {e["type"] for e in evidence}
    if "not_found" in types or not registry.get("exists", True):
        return "BLOCK"  # likely a hallucinated package name
    if "secret_read" in types:
        return "BLOCK"  # touched a honeypot credential
    if "network" in types and "shell_exec" in types:
        return "BLOCK"  # downloads and runs code
    if types or registry.get("lookalike_of"):
        return "WARN"
    return "ALLOW"
