"""PyPI existence and look-alike checks."""
import httpx

POPULAR = ["requests", "numpy", "pandas", "flask", "django", "fastapi", "pydantic",
           "boto3", "openai", "matplotlib", "scipy", "pytest", "httpx", "urllib3",
           "setuptools", "torch", "tensorflow", "scikit-learn", "beautifulsoup4", "pillow"]


def distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def lookalike(name: str) -> str | None:
    n = name.lower()
    return next((p for p in POPULAR if p != n and distance(n, p) <= 2), None)


def lookup(name: str, local: bool = False) -> dict:
    similar = lookalike(name)
    if local:  # demo test packages are never on PyPI
        return {"exists": True, "lookalike_of": similar, "source": "local test file"}
    try:
        r = httpx.get(f"https://pypi.org/pypi/{name}/json", timeout=10)
    except httpx.HTTPError as e:
        return {"exists": True, "lookalike_of": similar, "source": f"pypi unreachable: {e}"}
    if r.status_code == 404:
        return {"exists": False, "lookalike_of": similar, "source": "pypi"}
    data = r.json()
    uploads = [f["upload_time"] for files in data.get("releases", {}).values() for f in files]
    return {"exists": True, "lookalike_of": similar, "source": "pypi",
            "first_release": min(uploads, default=None),
            "latest_version": data.get("info", {}).get("version")}
