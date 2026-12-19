import os
import shlex
import sys
import time

from dotenv import load_dotenv

load_dotenv()

SNAPSHOT_NAME = "install-guard-v1"
STRACE = "strace -f -s 256 -e trace=file,network,process"

INSTALL_STRACE = (
    "command -v strace >/dev/null || { S=$(command -v sudo || true); "
    "$S apt-get update -qq && $S apt-get install -y -qq strace; }"
)

# Every value here is fake on purpose.
HONEYPOTS = """
mkdir -p ~/.aws ~/.ssh ~/work &&
printf '[default]\\naws_access_key_id=AKIAFAKEINSTALLGUARD01\\naws_secret_access_key=fake-secret-not-real\\n' > ~/.aws/credentials &&
printf 'FAKE-SSH-KEY-INSTALL-GUARD\\n' > ~/.ssh/id_rsa &&
printf '//registry.npmjs.org/:_authToken=npm_FAKEINSTALLGUARD\\n' > ~/.npmrc &&
printf 'OPENAI_API_KEY=sk-fake-install-guard\\n' > ~/work/.env
"""

_client = None


def client():
    global _client
    if _client is None:
        from daytona import Daytona
        _client = Daytona().v0  # SDK 2.x: the older API lives under .v0
    return _client


def create_sandbox():
    from daytona.v0 import CreateSandboxFromSnapshotParams
    options = {"ephemeral": True, "auto_stop_interval": 5}
    if os.getenv("DAYTONA_SNAPSHOT"):
        options["snapshot"] = os.environ["DAYTONA_SNAPSHOT"]
    return client().create(CreateSandboxFromSnapshotParams(**options), timeout=120)


def run(sandbox, command, what, cwd=None, timeout=60, must_pass=True):
    r = sandbox.process.exec(command, cwd=cwd, timeout=timeout)
    if must_pass and r.exit_code != 0:
        raise RuntimeError(f"{what} failed (exit {r.exit_code}): {r.result[-800:]}")
    return r.result


def read_trace(sandbox, path):
    text = run(sandbox, f"grep -E 'open(at)?\\(|connect\\(|execve\\(' {path}", f"reading {path}")
    # An empty trace must never look like a clean package.
    if "execve(" not in text:
        raise RuntimeError(f"strace recorded nothing in {path}")
    return text


def detonate(local_file: str, module: str) -> dict:
    """Install and import one local wheel. Raises if the check could not run."""
    start = time.time()
    sandbox = create_sandbox()
    try:
        run(sandbox, INSTALL_STRACE, "installing strace", timeout=120)
        run(sandbox, HONEYPOTS, "creating fake secrets")
        home = run(sandbox, "echo $HOME", "finding home").strip()
        work = f"{home}/work"
        remote = f"{work}/{os.path.basename(local_file)}"
        with open(local_file, "rb") as f:
            sandbox.fs.upload_file(f.read(), remote)

        run(sandbox,
            f"{STRACE} -o /tmp/install.trace python -m pip install --no-index --no-deps "
            f"--no-build-isolation {shlex.quote(remote)}",
            "pip install", cwd=work, timeout=120)
        # The import may crash on purpose, so a non-zero exit is fine here.
        run(sandbox,
            f"{STRACE} -o /tmp/import.trace python -c {shlex.quote('import ' + module)}",
            "import", cwd=work, must_pass=False)

        return {
            "home": home,
            "install_trace": read_trace(sandbox, "/tmp/install.trace"),
            "import_trace": read_trace(sandbox, "/tmp/import.trace"),
            "sandbox_seconds": round(time.time() - start, 1),
        }
    finally:
        client().delete(sandbox)  # always destroy, even on errors


def build_snapshot():
    from daytona.v0 import CreateSnapshotParams, Image
    image = Image.base("python:3.12-slim").run_commands(
        "apt-get update && apt-get install -y strace curl && rm -rf /var/lib/apt/lists/*",
        "pip install setuptools wheel",
    )
    client().snapshot.create(CreateSnapshotParams(name=SNAPSHOT_NAME, image=image), on_logs=print)
    print(f"\nDone. Add this line to .env:\nDAYTONA_SNAPSHOT={SNAPSHOT_NAME}")


def check():
    sandbox = create_sandbox()
    try:
        run(sandbox, INSTALL_STRACE, "installing strace", timeout=120)
        print(run(sandbox, "python -V; strace -V | head -1; "
                           "strace -f -e trace=file -o /tmp/t true && echo STRACE WORKS", "check"))
    finally:
        client().delete(sandbox)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--check"]:
        check()
    elif args == ["--build-snapshot"]:
        build_snapshot()
    elif len(args) == 2:
        result = detonate(*args)
        with open("guard/sample.trace", "w", encoding="utf-8") as f:
            f.write(result["import_trace"])
        for line in result["import_trace"].splitlines():
            if any(s in line for s in (".aws", ".ssh", ".env", ".npmrc", "AF_INET", "curl")):
                print(line)
        print(f"\nOK in {result['sandbox_seconds']}s. Trace saved to guard/sample.trace")
    else:
        sys.exit("Use --check, --build-snapshot, or <wheel path> <module>")