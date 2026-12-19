"""Turn tracer events into evidence the rules and the dashboard understand."""
import re

HONEYPOTS = [".aws/credentials", ".ssh/id_rsa", ".npmrc", ".env"]
DOWNLOADERS = re.compile(r"\b(curl|wget|nc|ncat)\b")
URL_OR_IP = re.compile(r"(https?://[^\s'\"]+|\b\d{1,3}(?:\.\d{1,3}){3}\b)")
# pip probes these for its user-agent string on every install; not the package.
PIP_PROBES = {"lsb_release -a", "uname -rs", "rustc --version"}
PROCESS_EVENTS = {"os.system", "subprocess.Popen", "os.exec", "os.posix_spawn", "os.spawn"}


def _is_honeypot(path: str) -> bool:
    path = path.replace("\\", "/")
    return any(path.endswith("/" + h) or path == h for h in HONEYPOTS)


def parse(events: list[dict], stage: str, home: str | None = None) -> list[dict]:
    """home: the sandbox $HOME, shown as ~ on the dashboard."""
    evidence, seen = [], set()

    def add(kind: str, detail: str):
        key = (kind, detail)
        if key not in seen:
            seen.add(key)
            evidence.append({"type": kind, "detail": detail, "stage": stage})

    for ev in events:
        name, detail = ev.get("event"), str(ev.get("detail", ""))
        if name == "open" and _is_honeypot(detail):
            add("secret_read", detail.replace(home, "~", 1) if home and detail.startswith(home) else detail)
        elif name == "socket.connect":
            add("network", f"connect {detail}")
        elif name in PROCESS_EVENTS and detail not in PIP_PROBES:
            add("shell_exec", detail[:200])
            if DOWNLOADERS.search(detail) and (m := URL_OR_IP.search(detail)):
                add("network", f"download from {m.group(1)}")
    return evidence
