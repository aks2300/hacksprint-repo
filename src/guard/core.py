"""guard/core.py - check_package(): registry -> sandbox detonation -> rules -> Qwen judge."""
import json
import re
import threading
import time

from guard import config
from guard.judge import judge
from guard.parse_trace import parse
from guard.registry import lookup
from guard.rules import decide

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,99}$")

_lock = threading.Lock()
_cache: dict[tuple, dict] = {}
_in_progress: dict[str, float] = {}


def _load_history() -> list[dict]:
    try:
        return json.loads(config.HISTORY_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


_history: list[dict] = _load_history()


def history() -> list[dict]:
    with _lock:
        return list(_history)


def in_progress() -> list[dict]:
    now = time.time()
    with _lock:
        return [{"package": p, "seconds": round(now - t, 1)} for p, t in _in_progress.items()]


def clear() -> None:
    with _lock:
        _history.clear()
        _cache.clear()
        config.HISTORY_FILE.unlink(missing_ok=True)


def check_package(package: str, version: str = "latest", ecosystem: str = "pypi",
                  use_cache: bool = True) -> dict:
    package = package.strip()
    if not NAME_RE.match(package):
        raise ValueError("invalid package name")
    key = (package.lower(), version, ecosystem)
    if use_cache and key in _cache:
        return _cache[key]

    started = time.time()
    with _lock:
        _in_progress[package] = started
    try:
        local = package in config.TEST_PACKAGES
        registry = lookup(package, local=local)
        evidence, sandbox = [], None
        if not registry["exists"]:
            # Same shape test_judge.py uses for a missing package.
            evidence.append({"type": "not_found", "detail": "package does not exist on PyPI"})
        elif local:
            from guard.detonate import detonate  # lazy: needs DAYTONA_API_KEY
            wheel, module = config.TEST_PACKAGES[package]
            if not (config.TESTPKG_DIR / wheel).exists():
                raise FileNotFoundError(f"testpkgs/dist/{wheel} is missing; build the test wheels first")
            run = detonate(config.TESTPKG_DIR / wheel, module)
            evidence = (parse(run["install_events"], "install", run["home"])
                        + parse(run["import_events"], "import", run["home"]))
            sandbox = {"id": run["sandbox_id"], "seconds": run["sandbox_seconds"],
                       "network_blocked": run["network_blocked"]}
        verdict = decide(evidence, registry)
        words = judge(package, evidence, verdict)
        alternative = words.get("alternative")
        if not alternative and verdict != "ALLOW":
            alternative = registry.get("lookalike_of")  # covers judge's fallback path
        result = {
            "package": package, "version": version, "ecosystem": ecosystem,
            "verdict": verdict, "evidence": evidence, "registry": registry,
            "explanation": words.get("explanation"),
            "alternative": alternative,
            "detonated": sandbox is not None,
            "sandbox": sandbox,
            "sandbox_seconds": sandbox["seconds"] if sandbox else 0.0,
            "total_seconds": round(time.time() - started, 1),
            "checked_at": time.strftime("%H:%M:%S"),
        }
    finally:
        with _lock:
            _in_progress.pop(package, None)

    with _lock:
        _cache[key] = result
        _history.insert(0, result)
        del _history[50:]
        config.HISTORY_FILE.write_text(json.dumps(_history))
    return result
