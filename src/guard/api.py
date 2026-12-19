"""guard/api.py - Install Guard HTTP API. Runs in a Daytona sandbox behind a public URL.

    uvicorn guard.api:app --app-dir src --host 0.0.0.0 --port 8000
"""
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from guard import config, core
from guard.judge import MODEL

app = FastAPI(title="Install Guard", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])


class CheckIn(BaseModel):
    package: str
    version: str = "latest"
    ecosystem: str = "pypi"
    fresh: bool = False  # true = skip the cache and detonate again


@app.get("/health")
def health():
    return {"ok": True, "model": MODEL,
            "daytona_configured": bool(os.getenv("dtn_ba0f52cb926df8872bdbbe95d0b48d7f1574aaac452f008219a225cad0587539")),
            "test_packages": list(config.TEST_PACKAGES)}


@app.post("/check")
def check(body: CheckIn):
    if body.ecosystem != "pypi":
        raise HTTPException(400, "only pypi is supported in this version")
    try:
        return core.check_package(body.package, body.version, body.ecosystem,
                                  use_cache=not body.fresh)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"check failed: {type(e).__name__}: {e}")


@app.get("/history")
def history():
    return core.history()


@app.get("/status")
def status():
    return {"in_progress": core.in_progress(), "history": core.history()}


@app.post("/reset")
def reset():
    core.clear()
    return {"ok": True}
