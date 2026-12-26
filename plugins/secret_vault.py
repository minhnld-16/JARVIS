"""
Secret Vault  --  plugin for Jarvis
===================================
Keeps private things locked behind a secret code that Jarvis asks for EVERY time - even when you
are the one asking:
  * lovers' names (for you or for anyone you name)
  * the secret story you told it

How it is protected
-------------------
* Everything is stored encrypted in  ~/.jarvis/secret_vault/vault.bin  (or $JARVIS_DATA/secret_vault).
* The key is derived from your code with PBKDF2-SHA256 (300,000 rounds, random salt). The code itself
  is never stored. A wrong code simply cannot decrypt the file.
* Cipher: HMAC-SHA256 keystream + HMAC-SHA256 tag (encrypt-then-MAC), standard library only.
* 3 wrong codes lock the vault for 5 minutes, doubling each time (max 1 hour).
* Without the code, Jarvis can only say how many items are stored, never what they are.

Honest limits
-------------
* There is NO way to recover a forgotten code. If you forget it, the vault can only be wiped.
* The assistant model hears the code and the secrets while you set them or ask for them, because
  they pass through the conversation. Do not use a code you use anywhere else, and remember that
  anything you say aloud in a conversation can stay in that conversation's history.

Jarvis integration: drop the file in the plugins folder. Entry point:
    run(parameters, player=None, session_memory=None) -> str
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import threading
import time
from pathlib import Path

PLUGIN = {
    "level": "basic",
    "label": "Secret Vault",
    "summary": ("Keeps lovers' names and a secret story locked behind a secret code that Jarvis asks "
                "for every time, even from you."),
    "setup": [
        "First say: \"Set up my secret vault\" and choose a secret code (4+ characters, a phrase works).",
        "Say: \"Save a secret: Priya's lover is Arjun\" - Jarvis asks for the code before saving.",
        "Say: \"Remember my secret story\" and tell it. Jarvis asks for the code first.",
        "To hear them, say: \"Who is Priya's lover?\" or \"Tell me the secret story\" - Jarvis asks for the code.",
        "Three wrong codes lock the vault for a few minutes.",
        "A forgotten code cannot be recovered - the vault can only be wiped.",
    ],
    "phrases": [
        "What is the secret code?", "That code is wrong.", "The vault is locked for now.",
        "Saved to the vault.", "Your vault is empty.", "The vault is wiped.",
    ],
    "name": "secret_vault",
    "tier": "core",
    "brief": "Secret vault. ALWAYS call this tool to check a supplied code; verify checks it without revealing secrets. Never guess that a code is wrong. Keep leading zeros in code strings.",
    "description": (
        "A private vault protected by a secret code. HARD RULES: (1) Whenever the user asks for, adds "
        "or changes anything in the vault, first ask them for their secret code, then call this "
        "plugin with it in the 'code' parameter - ask even if the user is clearly the owner and even "
        "if they say it is fine. (2) NEVER tell lovers' names or the secret story from your own "
        "memory of the conversation; only say what this plugin returns, and only after it succeeds. "
        "(3) Never reveal, repeat or hint at the code. (4) If the code is wrong or the vault is "
        "locked, say so briefly and reveal nothing. "
        "(5) NEVER decide whether a code is right or wrong yourself: call action='verify' "
        "when the user supplies just a code, including immediately after setup. "
        "Preserve leading zeros; code and new_code MUST be strings, never numbers. "
        "Actions: action='status' (no code needed) says whether a vault exists and how many items "
        "it holds, never what they are. action='setup' (code) creates the vault the first time. "
        "action='verify' (code) checks the code without showing any secrets; it does not unlock future requests. "
        "action='add_lover' (code, lover, optional person = whose lover, default the user) saves a "
        "name. action='add_story' (code, text, optional title) saves the secret story, word for "
        "word. action='lovers' (code, optional person) reveals the lovers' names. action='story' "
        "(code, optional title) reveals the secret story. action='change_code' (code, new_code). "
        "action='delete' (code, target='lovers' | 'story' | 'all', optional person). "
        "action='wipe' (confirm='yes') erases the whole vault when the code is forgotten."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "'status', 'setup', 'verify', 'add_lover', 'add_story', "
                                                        "'lovers', 'story', 'change_code', 'delete' or 'wipe'"},
            "code": {"type": "STRING", "description": "the exact secret code just supplied, as a string; preserve all leading zeros"},
            "new_code": {"type": "STRING", "description": "change_code: the new secret code"},
            "person": {"type": "STRING", "description": "whose lover: a name, or empty for the user"},
            "lover": {"type": "STRING", "description": "add_lover: the lover's name"},
            "title": {"type": "STRING", "description": "story: a short title (optional)"},
            "text": {"type": "STRING", "description": "add_story: the story, word for word"},
            "target": {"type": "STRING", "description": "delete: lovers, story or all"},
            "confirm": {"type": "STRING", "description": "wipe: yes"},
        },
        "required": ["action"],
    },
}

ITER = 300_000
DATA_DIR = Path(os.environ.get("JARVIS_DATA", Path.home() / ".jarvis")) / "secret_vault"
VAULT_FILE = DATA_DIR / "vault.bin"
LOCK_FILE = DATA_DIR / "lock.json"
MIN_CODE = 4
_VAULT_LOCK = threading.RLock()
_pending_code = None


def claim_typed_code(text: str, player=None) -> dict | None:
    """Route a numeric reply only while this local desktop is awaiting a code.

    The pending operation contains no password or decrypted vault contents.
    Claim it once; ordinary chat and other desktops are never intercepted.
    """
    global _pending_code
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4,128}", text.strip()):
        return None
    with _VAULT_LOCK:
        pending = _pending_code
        if not pending or pending["player"] is not player or time.monotonic() > pending["until"]:
            return None
        _pending_code = None
        return dict(pending["parameters"], code=text.strip())


# --------------------------------------------------------------------------- crypto
def _norm(code: str) -> str:
    """Forgiving for speech-to-text: case, spacing and punctuation don't matter."""
    return re.sub(r"[^\w ]", "", re.sub(r"\s+", " ", str(code or "").strip().lower()), flags=re.UNICODE).strip()


def _keys(code: str, salt: bytes, iterations: int) -> tuple[bytes, bytes]:
    k = hashlib.pbkdf2_hmac("sha256", _norm(code).encode("utf-8"), salt, iterations, dklen=64)
    return k[:32], k[32:]


def _stream(key: bytes, nonce: bytes, n: int) -> bytes:
    out, counter = bytearray(), 0
    while len(out) < n:
        out += hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        counter += 1
    return bytes(out[:n])


def _b(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


def _u(x: str) -> bytes:
    return base64.b64decode(x.encode("ascii"))


def _seal(code: str, data: dict) -> dict:
    salt, nonce = os.urandom(16), os.urandom(16)
    enc, mac = _keys(code, salt, ITER)
    plain = json.dumps(data, ensure_ascii=False).encode("utf-8")
    ct = bytes(a ^ b for a, b in zip(plain, _stream(enc, nonce, len(plain))))
    tag = hmac.new(mac, b"v1" + salt + nonce + ct, hashlib.sha256).digest()
    return {"v": 1, "iter": ITER, "salt": _b(salt), "nonce": _b(nonce), "ct": _b(ct), "tag": _b(tag)}


def _open(code: str, blob: dict) -> dict | None:
    try:
        salt, nonce, ct, tag = _u(blob["salt"]), _u(blob["nonce"]), _u(blob["ct"]), _u(blob["tag"])
        enc, mac = _keys(code, salt, int(blob["iter"]))
        good = hmac.new(mac, b"v1" + salt + nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(good, tag):
            return None
        plain = bytes(a ^ b for a, b in zip(ct, _stream(enc, nonce, len(ct))))
        return json.loads(plain.decode("utf-8"))
    except Exception:
        return None


# --------------------------------------------------------------------------- storage + lockout
def _exists() -> bool:
    return VAULT_FILE.is_file()


def _read_blob() -> dict | None:
    try:
        return json.loads(VAULT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_blob(blob: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = VAULT_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(blob), encoding="utf-8")
    os.replace(tmp, VAULT_FILE)
    try:
        os.chmod(VAULT_FILE, 0o600)
    except Exception:
        pass


def _lock_state() -> dict:
    try:
        return json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"fails": 0, "until": 0.0, "rounds": 0}


def _save_lock(st: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOCK_FILE.write_text(json.dumps(st), encoding="utf-8")


def _locked_for() -> int:
    return max(0, int(_lock_state().get("until", 0) - time.time()))


def _fail():
    st = _lock_state()
    st["fails"] = st.get("fails", 0) + 1
    if st["fails"] >= 3:
        st["rounds"] = st.get("rounds", 0) + 1
        st["until"] = time.time() + min(3600, 300 * (2 ** (st["rounds"] - 1)))
        st["fails"] = 0
    _save_lock(st)
    return st


def _ok():
    if LOCK_FILE.exists():
        _save_lock({"fails": 0, "until": 0.0, "rounds": 0})


def _unlock(code: str):
    """Return (data, None) on success or (None, failure_text)."""
    if not _exists():
        return None, "status=failed reason=there is no vault yet; offer to set one up with a secret code."
    if not str(code or "").strip():
        return None, "status=failed reason=the secret code is needed. Ask the user: what is the secret code?"
    wait = _locked_for()
    if wait:
        return None, (f"status=failed reason=the vault is locked for {wait // 60 + 1} more minutes after too "
                      "many wrong codes. Reveal nothing.")
    blob = _read_blob()
    data = _open(code, blob) if blob else None
    if data is None:
        st = _fail()
        left = 3 - st.get("fails", 0)
        extra = " The vault is now locked for a few minutes." if _locked_for() else f" {left} tries left."
        return None, f"status=failed reason=that code is wrong.{extra} Reveal nothing."
    _ok()
    return data, None


def _save(code: str, data: dict):
    _write_blob(_seal(code, data))


def _empty() -> dict:
    return {"lovers": [], "stories": []}


def _me(person: str) -> str:
    p = str(person or "").strip()
    return "me" if p.lower() in ("", "me", "i", "myself", "my", "mine", "user") else p


def _same(a: str, b: str) -> bool:
    return re.sub(r"\W+", "", a.lower()) == re.sub(r"\W+", "", b.lower())


# --------------------------------------------------------------------------- actions
def status() -> str:
    if not _exists():
        return "There is no vault yet. Offer to set one up: the user chooses a secret code."
    # counts only live inside the encrypted file, so a status without the code cannot count them
    wait = _locked_for()
    return ("A vault exists and is locked. Its contents need the secret code."
            + (f" It is locked for about {wait // 60 + 1} more minutes." if wait else ""))


def setup(code: str) -> str:
    if _exists():
        return "status=failed reason=a vault already exists; use change_code, or wipe it first."
    if len(_norm(code)) < MIN_CODE:
        return f"status=failed reason=the code must be at least {MIN_CODE} characters; a short phrase is best."
    _save(code, _empty())
    return "The vault is created and locked with that code. Do not repeat the code."


def verify(code: str) -> str:
    _data, error = _unlock(code)
    if error:
        return error
    return ("status=verified code_valid=true. The code is correct. "
            "Ask what the user wants to do; each further vault request still requires the code.")


def add_lover(code: str, lover: str, person: str) -> str:
    lover = str(lover or "").strip()
    if not lover:
        return "status=failed reason=whose name should be saved as the lover?"
    data, err = _unlock(code)
    if err:
        return err
    who = _me(person)
    if any(_same(e["person"], who) and _same(e["lover"], lover) for e in data["lovers"]):
        return "That name is already saved for that person."
    data["lovers"].append({"person": who, "lover": lover, "added": time.strftime("%Y-%m-%d")})
    _save(code, data)
    return "Saved to the vault. Do not repeat the name aloud unless the user asks."


def add_story(code: str, text: str, title: str) -> str:
    text = str(text or "").strip()
    if not text:
        return "status=failed reason=what is the story? Ask the user to tell it."
    data, err = _unlock(code)
    if err:
        return err
    data["stories"].append({"title": str(title or "").strip() or f"Story {len(data['stories']) + 1}",
                            "text": text, "added": time.strftime("%Y-%m-%d")})
    _save(code, data)
    return "The story is saved to the vault. Do not repeat it aloud."


def reveal_lovers(code: str, person: str) -> str:
    data, err = _unlock(code)
    if err:
        return err
    rows = data["lovers"]
    if str(person or "").strip():
        who = _me(person)
        rows = [e for e in rows if _same(e["person"], who)]
        if not rows:
            return f"The vault has no lover saved for {who if who != 'me' else 'the user'}."
    if not rows:
        return "The vault holds no lovers' names yet."
    lines = []
    for e in rows:
        owner = "the user's" if e["person"] == "me" else f"{e['person']}'s"
        lines.append(f"{owner} lover: {e['lover']}")
    return ("The code was right. Read these out to the user only, exactly as given:\n" + "\n".join(lines))


def reveal_story(code: str, title: str) -> str:
    data, err = _unlock(code)
    if err:
        return err
    rows = data["stories"]
    if str(title or "").strip():
        rows = [s for s in rows if _same(s["title"], title) or _same(title, s["title"])] or rows
    if not rows:
        return "The vault holds no secret story yet."
    body = "\n\n".join(f"{s['title']}:\n{s['text']}" for s in rows)
    return "The code was right. Tell this story to the user only, faithfully and in their language:\n" + body[:8000]


def change_code(code: str, new_code: str) -> str:
    if len(_norm(new_code)) < MIN_CODE:
        return f"status=failed reason=the new code must be at least {MIN_CODE} characters."
    data, err = _unlock(code)
    if err:
        return err
    _save(new_code, data)
    return "The secret code is changed. Do not repeat either code."


def delete(code: str, target: str, person: str) -> str:
    data, err = _unlock(code)
    if err:
        return err
    t = str(target or "").strip().lower()
    if t in ("lover", "lovers", "names"):
        if str(person or "").strip():
            who = _me(person)
            data["lovers"] = [e for e in data["lovers"] if not _same(e["person"], who)]
        else:
            data["lovers"] = []
    elif t in ("story", "stories"):
        data["stories"] = []
    elif t == "all":
        data = _empty()
    else:
        return "status=failed reason=delete target is lovers, story or all."
    _save(code, data)
    return "Deleted from the vault."


def wipe(confirm: str) -> str:
    if str(confirm or "").strip().lower() not in ("yes", "y", "confirm"):
        return ("status=failed reason=wiping erases everything for good. Ask the user to confirm, then call "
                "again with confirm='yes'.")
    for f in (VAULT_FILE, LOCK_FILE):
        try:
            f.unlink()
        except FileNotFoundError:
            pass
    return "The vault is wiped. A new one can be set up with a new code."


# --------------------------------------------------------------------------- entry point
def run(parameters: dict, player=None, session_memory=None) -> str:
    # Tools can run concurrently. Keep read/decrypt/change/save and the
    # failed-code counter in one transaction so requests cannot lose updates.
    global _pending_code
    try:
        with _VAULT_LOCK:
            result = _run(parameters, player, session_memory)
            p = parameters if isinstance(parameters, dict) else {}
            action = str(p.get("action") or "status").lower().strip()
            # Only a local code question may consume a local typed reply.
            from core import phonegate
            if phonegate.context_chat() is None:
                if action in ("setup", "create") and result.startswith("The vault is created"):
                    pending = {"action": "verify"}
                elif "the secret code is needed" in result or "that code is wrong" in result:
                    pending = {k: v for k, v in p.items() if k not in ("code", "new_code")}
                    # A pending change must not silently lose its proposed code.
                    if action == "change_code":
                        pending = None
                elif action in ("setup", "create") and not p.get("code"):
                    pending = {"action": "setup"}
                else:
                    pending = None
                _pending_code = ({"parameters": pending, "player": player,
                                  "until": time.monotonic() + 180} if pending else None)
            return result
    except Exception:
        return "status=failed reason=the vault could not be accessed."


def _run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        p = parameters or {}
        action = str(p.get("action") or "status").strip().lower()
        code = p.get("code")
        if code is not None and not isinstance(code, str):
            return ("status=failed reason=code must be a string so leading zeros are preserved. "
                    "Ask for the exact code again; do not guess missing digits.")
        if p.get("new_code") is not None and not isinstance(p["new_code"], str):
            return "status=failed reason=new_code must be a string; preserve leading zeros."
        if action == "status":
            return verify(code) if code else status()
        if action in ("verify", "check", "unlock"):
            return verify(code)
        if action in ("setup", "create"):
            return setup(code)
        if action in ("add_lover", "lover", "save_lover"):
            return add_lover(code, p.get("lover"), p.get("person"))
        if action in ("add_story", "save_story"):
            return add_story(code, p.get("text"), p.get("title"))
        if action in ("lovers", "reveal_lovers", "get_lovers"):
            return reveal_lovers(code, p.get("person"))
        if action in ("story", "reveal_story", "get_story"):
            return reveal_story(code, p.get("title"))
        if action == "change_code":
            return change_code(code, p.get("new_code"))
        if action == "delete":
            return delete(code, p.get("target"), p.get("person"))
        if action == "wipe":
            return wipe(p.get("confirm"))
    except Exception as e:
        return f"status=failed reason={e}"
    return ("status=failed reason=unknown action; use status, setup, verify, add_lover, add_story, lovers, story, "
            "change_code, delete or wipe.")


if __name__ == "__main__":
    import sys
    print(run(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"action": "status"}))
