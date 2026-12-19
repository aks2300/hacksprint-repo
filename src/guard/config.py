import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]  # repo root (src/guard/config.py -> repo)
load_dotenv(ROOT / ".env")

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
TESTPKG_DIR = ROOT / "testpkgs" / "dist"
HISTORY_FILE = ROOT / "history.json"

# Demo packages (Robin's test wheels): name -> (wheel file in testpkgs/dist, import name).
# Only these get detonated; every other name gets registry + look-alike checks.
TEST_PACKAGES = {
    "ig-clean-demo": ("ig_clean_demo-0.0.1-py3-none-any.whl", "ig_clean_demo"),
    "reqeusts": ("reqeusts-0.0.1-py3-none-any.whl", "reqeusts"),
    "ig-dropper-demo": ("ig_dropper_demo-0.0.1-py3-none-any.whl", "ig_dropper_demo"),
}
