"""
Scam Detonator demo UI (Streamlit).

Run:
    pip install streamlit requests
    streamlit run app.py
"""

import base64
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests
import streamlit as st
from PIL import Image, ImageDraw

# ================== CONFIG: change these ==================
API_URL = "http://localhost:8000/check"   # Thi Wa's FastAPI endpoint
REQUEST_FIELD = "message"                  # body sent: {"message": "<pasted text>"}
TIMEOUT_S = 90
EXAMPLES = {                               # Robin's fake test pages + one real safe site
    "Parcel SMS (fake)": "SingPost: Your parcel is held. Pay S$1.99 to release: https://YOUR-TEST-PAGE.vercel.app/parcel",
    "Lion City Bank (fake)": "https://YOUR-TEST-PAGE.vercel.app/lioncitybank",
    "gov.sg (safe)": "https://www.gov.sg",
}
# ==========================================================

STEPS = [
    ("Reading the message", "Pulling out every link"),
    ("Starting a throwaway computer", "Fresh Daytona sandbox"),
    ("Opening the link inside it", "Headless browser, following redirects"),
    ("Collecting evidence", "Forms, downloads, screenshot"),
    ("Judging the page", "Qwen looks at the evidence"),
]

VERDICT_STYLE = {
    "scam": ("⛔ SCAM! DO NOT BE ", "#ef4444", "rgba(239,68,68,.14)"),
    "suspicious": ("⚠️ SUSPICIOUS", "#f59e0b", "rgba(245,158,11,.14)"),
    "safe": ("✅ SAFE", "#22c55e", "rgba(34,197,94,.14)"),
}

DEFAULT_NEXT = {
    "scam": "Do not open this link. Report it on ScamShield (call 1799) and delete the message.",
    "suspicious": "Don't enter any details. If it claims to be your bank, call the number on the back of your card.",
    "safe": "Looks fine, but never share an OTP with anyone.",
}


# ---------------- backend ----------------
def call_backend(text: str, mock: bool) -> dict:
    if mock:
        time.sleep(5)
        return mock_response(text)
    r = requests.post(API_URL, json={REQUEST_FIELD: text}, timeout=TIMEOUT_S)
    r.raise_for_status()
    return r.json()


def as_list(x):
    if x is None or x == "":
        return []
    return x if isinstance(x, list) else [x]


def label_of(item, *keys):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for k in keys:
            if item.get(k):
                return str(item[k])
    return str(item)


def normalize(raw: dict) -> dict:
    """Accepts many response shapes so the backend doesn't have to match exactly."""
    r = raw.get("result") or raw.get("data") or raw
    ev = r.get("evidence") or r.get("detonation") or r

    verdict = str(r.get("verdict") or r.get("label") or r.get("classification") or "suspicious").lower()
    if verdict not in VERDICT_STYLE:
        verdict = "suspicious"

    conf = r.get("confidence", r.get("score"))
    if isinstance(conf, (int, float)) and conf <= 1:
        conf = round(conf * 100)

    reasons = r.get("reasons") or r.get("reason") or r.get("explanation") or ""
    if isinstance(reasons, list):
        reasons = " ".join(map(str, reasons))

    shot = (r.get("screenshot") or ev.get("screenshot") or r.get("screenshot_base64")
            or ev.get("screenshot_base64") or r.get("screenshot_url") or "")

    return {
        "verdict": verdict,
        "conf": conf,
        "reason": reasons,
        "next": r.get("next_steps") or r.get("advice") or r.get("what_to_do") or DEFAULT_NEXT[verdict],
        "screenshot": shot,
        "final_url": ev.get("final_url") or r.get("final_url") or "",
        "chain": as_list(ev.get("redirect_chain") or ev.get("redirects") or r.get("redirect_chain")),
        "forms": as_list(ev.get("form_fields") or ev.get("forms") or r.get("form_fields")),
        "downloads": as_list(ev.get("downloads") or r.get("downloads")),
    }


def screenshot_to_image(shot):
    """Returns something st.image can show: bytes, PIL image, or URL."""
    if isinstance(shot, Image.Image):
        return shot
    if not shot:
        return None
    if isinstance(shot, str) and shot.startswith("http"):
        return shot
    if isinstance(shot, str) and shot.startswith("data:"):
        shot = shot.split(",", 1)[1]
    try:
        return base64.b64decode(shot)
    except Exception:
        return None


# ---------------- mock data for rehearsal ----------------
def fake_page(title, color, lines, fields=()):
    img = Image.new("RGB", (800, 500), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 800, 70], fill=color)
    d.text((30, 25), title, fill="white")
    y = 110
    for line in lines:
        d.text((30, y), line, fill="#333333")
        y += 30
    for f in fields:
        d.rectangle([30, y, 530, y + 40], fill="#f3f4f6", outline="#cccccc")
        d.text((42, y + 13), f, fill="#999999")
        y += 55
    if fields:
        d.rectangle([30, y, 530, y + 46], fill=color)
        d.text((240, y + 16), "Pay S$1.99", fill="white")
    return img


def mock_response(text: str) -> dict:
    if re.search(r"gov\.sg", text, re.I):
        return {
            "verdict": "safe", "confidence": 0.94,
            "reasons": ["This is the real gov.sg website. It does not ask for a password, card number or download."],
            "final_url": "https://www.gov.sg/", "redirect_chain": [], "form_fields": [], "downloads": [],
            "screenshot": fake_page("gov.sg", "#b4121b", ["A Singapore Government Agency Website"]),
        }
    return {
        "verdict": "scam", "confidence": 0.97,
        "reasons": ["The page asks for your card number and CVV to pay a S$1.99 'parcel fee', but the address is "
                    "lcb-parcel-release.top, not a real courier's site. It got there through 3 redirects to hide where it goes."],
        "final_url": "https://lcb-parcel-release.top/pay",
        "redirect_chain": ["https://bit.ly/3xParcel", "https://track-sg-post.click/r", "https://lcb-parcel-release.top/pay"],
        "form_fields": ["card_number", "expiry", "cvv", "name"], "downloads": [],
        "screenshot": fake_page("Parcel Delivery - Payment Required", "#d97706",
                                ["Your parcel is on hold. Pay S$1.99 to release."],
                                ["Card number", "MM/YY", "CVV"]),
    }


# ---------------- UI ----------------
st.set_page_config(page_title="Install Guard", page_icon="🛡️", layout="wide")

st.markdown("""
<style>
.verdict-card {border-radius:14px; padding:22px 26px; margin-bottom:18px;}
.verdict-label {font-size:46px; font-weight:800; line-height:1.05;}
.verdict-conf {font-size:15px; opacity:.75; margin-top:6px;}
.verdict-reason {font-size:20px; line-height:1.45; margin-top:14px;}
.verdict-next {font-size:16px; margin-top:14px; padding-top:12px; border-top:1px solid rgba(128,128,128,.3);}
</style>
""", unsafe_allow_html=True)

head_l, head_r = st.columns([4, 1])
with head_l:
    st.title("INSTALL GUARD")
    st.caption("Clicking the link for you, so you STAY SAFE on the internet 🤝")
with head_r:
    mock = st.toggle("Demo data (no backend)", value=False)

if "msg" not in st.session_state:
    st.session_state.msg = ""

ex_cols = st.columns(len(EXAMPLES))
for col, (label, text) in zip(ex_cols, EXAMPLES.items()):
    if col.button(label):
        st.session_state.msg = text

with st.form("check_form"):
    msg = st.text_area("Paste a suspicious link or the whole message", key="msg", height=90,
                       placeholder="e.g. Your parcel is held. Pay S$1.99 at https://...")
    submitted = st.form_submit_button("🔍 Check", type="primary")

left, right = st.columns([1, 2], gap="large")

if submitted and msg.strip():
    with left:
        st.subheader("What the agent is doing")
        status = st.status("Checking the link…", expanded=True)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call_backend, msg.strip(), mock)

        urls = re.findall(r"https?://\S+", msg)
        with status:
            for i, (title, detail) in enumerate(STEPS):
                if i == 0:
                    st.write(f"✅ **{title}** - found {len(urls)} link(s)" if urls else f"✅ **{title}**")
                    time.sleep(0.7)
                    continue
                st.write(f"⏳ **{title}** - {detail}")
                # wait a bit per step, but don't hold things up once the answer is back
                t_end = time.time() + 1.6
                while time.time() < t_end and not future.done():
                    time.sleep(0.1)
            while not future.done():
                time.sleep(0.2)

        try:
            d = normalize(future.result())
        except Exception as e:
            status.update(label="Check failed", state="error")
            st.error(f"Couldn't reach the checker: {e}\n\nTurn on **Demo data** to run without the backend.")
            st.stop()

    with status:
        hops = len(d["chain"])
        st.write(f"🌐 Opened: {hops} redirect(s) → `{d['final_url'] or 'page loaded'}`")
        if d["forms"]:
            st.write("🚩 Form asks for: " + ", ".join(label_of(f, "name", "type", "label") for f in d["forms"]))
        else:
            st.write("✅ No password or card form")
        if d["downloads"]:
            st.write("🚩 Tries to download: " + ", ".join(label_of(x, "filename", "name") for x in d["downloads"]))
        st.write(f"🧠 Verdict: **{d['verdict'].upper()}**")
        st.write("🗑️ Sandbox deleted - nothing touched your device")
    status.update(label="Done", state="complete", expanded=True)

    with right:
        label, color, bg = VERDICT_STYLE[d["verdict"]]
        conf_txt = f"{d['conf']}% confident" if d["conf"] is not None else ""
        st.markdown(f"""
<div class="verdict-card" style="background:{bg}; border:2px solid {color};">
  <div class="verdict-label" style="color:{color};">{label}</div>
  <div class="verdict-conf">{conf_txt}</div>
  <div class="verdict-reason">{d['reason']}</div>
  <div class="verdict-next"><b>What to do:</b> {d['next']}</div>
</div>""", unsafe_allow_html=True)

        st.markdown("##### What the page looks like (opened in the sandbox, not on your device)")
        img = screenshot_to_image(d["screenshot"])
        if img is not None:
            st.image(img)
        else:
            st.info("No screenshot returned.")
        if d["final_url"]:
            st.caption(f"Final address: {d['final_url']}")

        with st.expander("Evidence", expanded=True):
            if d["chain"]:
                st.markdown("**Redirect chain**")
                for i, u in enumerate(d["chain"], 1):
                    st.markdown(f"{i}. `{label_of(u, 'url')}`")
            if d["forms"]:
                st.markdown("**Form fields found:** " + ", ".join(f"`{label_of(f, 'name', 'type', 'label')}`" for f in d["forms"]))
            if d["downloads"]:
                st.markdown("**Downloads attempted:** " + ", ".join(f"`{label_of(x, 'filename', 'name')}`" for x in d["downloads"]))
            if not (d["chain"] or d["forms"] or d["downloads"]):
                st.write("Nothing risky found.")

elif submitted:
    st.warning("Paste a link or message first.")
else:
    with right:
        st.info("Paste a link and press **Check**. The link is opened in a throwaway sandbox, never on your device.")