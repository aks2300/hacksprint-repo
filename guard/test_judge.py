"""
guard/test_judge.py - runs judge() on 3 hand-written cases, 3 times each.
Run from the repo root:   python -m guard.test_judge
"""

import time
from guard.judge import judge, MODEL

CASES = [
    ("ig-clean-demo", [], "ALLOW"),
    ("reqeusts", [
        {"type": "secret_read", "detail": "/root/.env"},
        {"type": "secret_read", "detail": "/root/.aws/credentials"},
        {"type": "network", "detail": "connect 203.0.113.7:443"},
    ], "BLOCK"),
    ("fastapi-auth-helperz", [
        {"type": "not_found", "detail": "package does not exist on PyPI"},
    ], "BLOCK"),
]

print(f"Model: {MODEL}\n")
all_ok = True
for package, evidence, verdict in CASES:
    print(f"=== {package} ({verdict}) ===")
    outputs = []
    for run in range(3):
        start = time.time()
        out = judge(package, evidence, verdict)
        secs = time.time() - start
        ok = isinstance(out, dict) and "explanation" in out and "alternative" in out
        all_ok &= ok
        outputs.append(out)
        print(f"run {run+1} ({secs:.1f}s): {out}")
    same = all(o == outputs[0] for o in outputs)
    print("same all 3 times:", same, "\n")

print("ALL VALID JSON" if all_ok else "SOME OUTPUTS INVALID")
