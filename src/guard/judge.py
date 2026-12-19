"""
guard/judge.py - WenXuan (Role 2, Agent & AI)

Qwen turns the evidence into a short explanation and a safe alternative.
The rules (guard/rules.py) already decide the verdict; Qwen only explains it.

Use:
    from guard.judge import judge
    out = judge("reqeusts", evidence_list, "BLOCK")
    out["explanation"], out["alternative"]

Needs .env with QWEN_API_KEY and QWEN_BASE_URL.
Optional: QWEN_MODEL (default qwen4-35b-a3b; strong option: qwen4-max).

Backup on Nosana (optional): if Qwen Cloud fails, judge() tries an open-weight
Qwen model that the team runs on a Nosana GPU, then a plain-text fallback.
Set in .env:  NOSANA_BASE_URL=https://<your-nosana-deployment>/v1
              NOSANA_MODEL=qwen3.5:9b
              NOSANA_API_KEY=<only if the deployment needs one>
The result says which engine answered in "engine": qwen-cloud | nosana | fallback.
"""

import os
import sys
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

MODEL = os.environ.get("QWEN_MODEL", "qwen4-35b-a3b")
client = OpenAI(
    api_key=os.environ["QWEN_API_KEY"],
    base_url=os.environ["QWEN_BASE_URL"],
    timeout=15,
)

SYSTEM_PROMPT = """You are a security analyst checking a software package before a coding agent installs it.
You get: the package name, the verdict (ALLOW, WARN or BLOCK, already decided by rules), and evidence from a sandbox run.

Write the explanation in at most 2 short sentences, in plain English, using ONLY the evidence given.
Do not invent behaviour that is not in the evidence. Do not change the verdict.
If the package name looks like a typo of a popular package (for example reqeusts -> requests), put the real package name in "alternative".
If the package does not exist, say so, and suggest the most likely real package if there is an obvious one.
If there is no sensible alternative, use null.

Reply with JSON only, exactly this shape:
{"explanation": "...", "alternative": "package-name or null"}"""


def _fallback(package, evidence, rule_verdict):
    """Used if Qwen is slow, down, or returns bad JSON, so the demo never breaks."""
    if not evidence:
        text = f"{package} did nothing suspicious in the sandbox."
    else:
        details = "; ".join(f"{e.get('type')}: {e.get('detail')}" for e in evidence[:3])
        text = f"Verdict {rule_verdict} for {package}. Evidence: {details}."
    return {"explanation": text, "alternative": None}


NOSANA_BASE_URL = os.environ.get("NOSANA_BASE_URL")
NOSANA_MODEL = os.environ.get("NOSANA_MODEL")
nosana = None
if NOSANA_BASE_URL and NOSANA_MODEL:
    nosana = OpenAI(api_key=os.environ.get("NOSANA_API_KEY", "none"),
                    base_url=NOSANA_BASE_URL, timeout=20)


def _ask(llm, model, user_msg, json_mode=True):
    if json_mode:
        kwargs = {"response_format": {"type": "json_object"}}
    else:
        # Nosana/Ollama Qwen: turn off "thinking" (otherwise 2+ minutes), cap length
        kwargs = {"max_tokens": 300, "extra_body": {"reasoning_effort": "none"}}
    resp = llm.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        **kwargs,
    )
    text = resp.choices[0].message.content.strip()
    if text.startswith("```"):                      # some open models wrap JSON in ```
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    alt = data.get("alternative")
    if alt in ("null", "", "None"):
        alt = None
    return {"explanation": str(data.get("explanation", "")).strip(), "alternative": alt}


def judge(package, evidence, rule_verdict):
    """Return {"explanation": str, "alternative": str | None, "engine": str}."""
    user_msg = json.dumps({"package": package, "verdict": rule_verdict, "evidence": evidence})
    try:
        return {**_ask(client, MODEL, user_msg), "engine": "qwen-cloud"}
    except Exception as e:
        print(f"[judge] Qwen Cloud failed: {e}", file=sys.stderr)
    if nosana:
        try:
            return {**_ask(nosana, NOSANA_MODEL, user_msg, json_mode=False), "engine": "nosana"}
        except Exception as e:
            print(f"[judge] Nosana failed: {e}", file=sys.stderr)
    return {**_fallback(package, evidence, rule_verdict), "engine": "fallback"}
