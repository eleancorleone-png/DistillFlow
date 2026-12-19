"""CI 090 HTTP witness: drives the installed server, never starts it."""
import json
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import urlsplit

OLD = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_ci_admission_089.py")))
need, Session, Forms = (OLD[k] for k in ("need", "Session", "Forms"))


def verify(mode, url, pairing, manifest):
    need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/", url)
         and 1024 < urlsplit(url).port < 65536
         and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "PAIR_PROTOCOL")
    session = Session(url)
    paired = session.pair(pairing[5:])
    doc = json.loads(Path(manifest).read_bytes())
    opts = doc["args"]
    pinned = [v for k, v in zip(opts[::2], opts[1::2], strict=True) if k.endswith("sha256")]
    need(len(pinned) >= 5 and all(p in paired for p in pinned)
         and re.search(r'<tr id="integer-review-case-1">', paired)
         and re.search(r'<tr id="integer-review-case-2">', paired), "PAIRED_ACTUAL_078")
    forms = Forms(paired).forms
    need("WOULD_KEEP" not in paired, "PAIR_NOT_KEEP")
    if mode == "default":
        need(set(forms) == {"/stop"}, "DEFAULT_KEEP")
        need(session.request("/stop", forms["/stop"])[0] == 200, "DEFAULT_STOP")
        return
    need(set(forms) == {"/stop", "/admit-089"} and forms["/admit-089"].get("nonce"), "KEEP_FORM")
    form = forms["/admit-089"]
    if mode == "stop":
        code, body = session.request("/stop", forms["/stop"])
        need(code == 200 and "WOULD_KEEP" not in body, "STOP_EFFECT")
    elif mode == "nonce":
        code, body = session.request("/admit-089", {"nonce": "z" * len(form["nonce"])})
        need(code == 403 and "WOULD_KEEP" not in body, "NONCE_EFFECT")
    else:
        need(mode == "keep", "UNKNOWN_MODE")
        code, body = session.request("/admit-089", form)
        need(code == 200 and re.search(r"""id=["']ci089-admission["']>WOULD_KEEP<""", body),
             "EXPLICIT_WOULD_KEEP")
    try:
        code, body = session.request("/admit-089", form)
    except ConnectionRefusedError:
        return
    need(code == 403 and "WOULD_KEEP" not in body, "REPLAY_EFFECT")


if __name__ == "__main__":
    # Pairing secret arrives via stdin, not logs or a transient file.
    try:
        verify(sys.argv[1], *json.load(sys.stdin), sys.argv[2])
    except Exception as exc:
        message = str(exc)
        print(message if re.fullmatch(r"[A-Z0-9_]{2,80}", message) else type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)
