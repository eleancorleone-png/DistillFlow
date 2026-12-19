"""CI 090 B synthetic-only paired HTTP witness; never starts a server."""
import json
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import urlsplit

OLD = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_ci_admission_089.py")))
need, Session, Forms = (OLD[k] for k in ("need", "Session", "Forms"))


def verify(mode, url, pairing, manifest, expected_sha):
    need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/", url)
         and 1024 < urlsplit(url).port < 65536
         and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "PAIR_PROTOCOL")
    session = Session(url)
    before_code, before = session.request("/")
    need(before_code == 200 and "/keep-090" not in before, "UNPAIRED_B_KEEP")
    paired = session.pair(pairing[5:])
    doc = json.loads(Path(manifest).read_bytes())
    opts = doc["args"]
    pinned = [v for k, v in zip(opts[::2], opts[1::2], strict=True) if k.endswith("sha256")]
    need(len(pinned) >= 5 and all(p in paired for p in pinned)
         and re.search(r'<tr id="integer-review-case-1">', paired)
         and re.search(r'<tr id="integer-review-case-2">', paired), "PAIRED_ACTUAL_078")
    forms = Forms(paired).forms
    need('id="ci090-result-keep">KEPT<' not in paired, "PAIR_NOT_KEEP")
    if mode == "default":
        need(set(forms) == {"/stop"}, "DEFAULT_KEEP")
        need(session.request("/stop", forms["/stop"])[0] == 200, "DEFAULT_STOP")
        return
    need(set(forms) == {"/stop", "/keep-090"} and forms["/keep-090"].get("nonce"), "KEEP_FORM")
    form = forms["/keep-090"]
    if mode == "no_confirm":
        # The paired page already proved no Keep; the issuer now observes
        # a live paired process and an empty private result directory.
        return
    if mode == "stop":
        code, body = session.request("/stop", forms["/stop"])
        need(code == 200 and 'id="ci090-result-keep">KEPT<' not in body, "STOP_EFFECT")
    elif mode == "nonce":
        code, body = session.request("/keep-090", {"nonce": "z" * len(form["nonce"])})
        need(code == 403 and 'id="ci090-result-keep">KEPT<' not in body, "NONCE_EFFECT")
    else:
        need(mode == "keep", "UNKNOWN_MODE")
        code, body = session.request("/keep-090", form)
        need(code == 200 and f'id="ci090-result-keep">KEPT<' in body
             and f'id="ci090-result-sha256">{expected_sha}<' in body, "EXPLICIT_KEPT")
    try:
        code, body = session.request("/keep-090", form)
    except ConnectionRefusedError:
        return
    need(code == 403 and 'id="ci090-result-keep">KEPT<' not in body, "REPLAY_EFFECT")


if __name__ == "__main__":
    if sys.argv[1:2] == ["object-id"]:
        path = Path(sys.argv[2])
        f = OLD["bind"]()
        with OLD["opened"](f, path, access=0x20080, share=3) as handle:
            print("%d:%d" % tuple(OLD["identity"](f, path, handle, directory=False)))
        raise SystemExit(0)
    # Pairing secret arrives via stdin, not logs or a transient file.
    try:
        verify(sys.argv[1], *json.load(sys.stdin), sys.argv[2], sys.argv[3])
    except Exception as exc:
        message = str(exc)
        print(message if re.fullmatch(r"[A-Z0-9_]{2,80}", message) else type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)
