"""Detonate a package in a throwaway Daytona sandbox (Daytona Python SDK 2.x).

Each check gets a fresh sandbox that is deleted afterwards. Outbound network is
blocked when the Daytona plan allows it, so even a real malicious package
can't phone home; the tracer still records the attempt.
"""
import json
import re
import time
from pathlib import Path

from daytona import Daytona

FILES = Path(__file__).parent / "sandbox_files"
SAFE_MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
SAFE_WHEEL = re.compile(r"^[A-Za-z0-9_.\-]+\.whl$")

_daytona = None


def _client() -> Daytona:
    global _daytona
    if _daytona is None:
        _daytona = Daytona()  # reads DAYTONA_API_KEY
    return _daytona


def _create_sandbox():
    common = dict(
        name="install-guard-detonation",
        labels={"app": "install-guard", "role": "detonation"},
        # Safety net: Daytona deletes it after 10 minutes even if we crash.
        lifecycle_policy={"timeout_seconds": 600, "on_timeout": "delete"},
    )
    try:
        return _client().v2.create("python:3.12", network_policy={"block_all": True}, **common), True
    except Exception as e:  # plan without network policies: run without it
        print(f"[detonate] network block unavailable ({type(e).__name__}); continuing without it")
        return _client().v2.create("python:3.12", **common), False


def _read_jsonl(sb, path: str) -> list[dict]:
    text = sb.process.run(f"cat {path} 2>/dev/null || true").stdout
    out = []
    for line in text.splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def detonate(wheel_path: str | Path, module: str) -> dict:
    wheel_path = Path(wheel_path)
    if not SAFE_MODULE.match(module) or not SAFE_WHEEL.match(wheel_path.name):
        raise ValueError("unsafe module or wheel name")

    start = time.time()
    sb, network_blocked = _create_sandbox()
    try:
        home = sb.process.run("echo $HOME").stdout.strip() or "/tmp"
        work = f"{home}/ig"
        sb.process.run(f"mkdir -p {work}/tracer")
        sb.fs.upload_file(FILES / "sitecustomize.py", f"{work}/tracer/sitecustomize.py")
        sb.fs.upload_file(FILES / "run.sh", f"{work}/run.sh")
        sb.fs.upload_file(wheel_path, f"{work}/{wheel_path.name}")

        result = sb.process.run(f"bash {work}/run.sh {work}/{wheel_path.name} {module}", timeout=120)
        return {
            "home": home,
            "work": work,
            "install_events": _read_jsonl(sb, f"{work}/install.jsonl"),
            "import_events": _read_jsonl(sb, f"{work}/import.jsonl"),
            "runner_output": result.output[-2000:],
            "network_blocked": network_blocked,
            "sandbox_id": sb.id,
            "sandbox_seconds": round(time.time() - start, 1),
        }
    finally:
        try:
            sb.delete()  # always destroy, even on errors
        except Exception as e:
            print(f"[detonate] delete failed for {sb.id}: {e}")
