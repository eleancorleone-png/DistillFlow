"""Q04 R1 release-inventory gate. Read-only, no linker/launcher/authority."""
import hashlib
import json
from pathlib import Path
import re
import stat
import struct
import sys

SCHEMA = "df.w07.q04.joined-k-w-r2.release-inventory.v2"
EVIDENCE = frozenset(("source_build", "real_provider_provenance", "original_admission",
                      "cold_review", "separate_approval"))
FROZEN_OBJECT_AUDIT = "1478cf91bdcd4addecf4d013d834dc3d6621b82e"
SOURCE_TUPLE = {
    "joined_k_preclaim_source": "504ca5e4785e229fb1f479b9b2a0d363cdd2406c",
    "joined_k_generated_c_sha256": "b9219616fb196c9e68fffbf745cdd77beac150e80956f54e2f6fb72e1146160f",
    "joined_k_preclaim_h_sha256": "30914469c00803e31be6a43473a4553808c0123e3c1dc8d83683af8ad47f4ee8",
    "w_effect_source": "eda58c7040366a3bbb8887db9a3597102526121c",
    "w_effect_c_sha256": "55597278c444341797adc1761cf0d4f30d605fd41326ff857e5a1958fb83bdc6",
    "pr44_c_blob": "e87f605b26093f6360475261cc950b2704b02caa",
    "pr44_h_blob": "c80919151fc9efcc6e574c8e217fb4a2bba756a6",
}
# Both newer source components are selected as one tuple; no inherited alternate plans.
K, W, O, R = ("df_q04_k_capture_context_preclaim_once_r2", "df_q04_read33_once_r2",
              "df_q04_capture_overlapped_eof_once_r1", "df_q04_k_pr44_read_once_r1")
OV = {"df_q04_ovl_retire_private_r1", "df_q04_ovl_try_reap_r1"}
RV = {"df_q04_k_pr44_retire_after_private_disposition_r1",
      "df_q04_k_pr44_try_reap_once_cut_r1"}
A = {"df_q04_k_verify_capture_origin_context_r1", "df_q04_k_claim_capture_once_context_r1"}
L = {"df_q04_read33_acquire_verified_lease_r1", "df_q04_read33_confirm_verified_lease_r1",
     "df_q04_read33_consume_and_read_r2"}
T = "df_q04_ovl_claim_existing_transport_r1"
# Exact per-object protected definitions and imports; authority/lease/transport are not fixtures.
PLAN = {
    "k-preclaim-joined.obj": ({K, R} | RV, A | {O} | OV),
    "w-effect-r2.obj": ({W, "df_q04_read33_wipe_r2"}, L),
    "pr44.obj": ({O} | OV, {T}),
    "real-k-authority.obj": (A, set()),
    "real-w-lease.obj": (L, set()),
    "real-pr44-transport.obj": ({T}, set()),
}
MAX_INPUT = 16 * 1024 * 1024


def need(ok, why):
    if not ok:
        raise ValueError(why)


def hexpin(s):
    return isinstance(s, str) and re.fullmatch(r"[0-9a-f]{64}", s) is not None and any(c != "0" for c in s)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def own_pairs(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "DUPLICATE_JSON_KEY")
    return obj


def plain(path, directory=False):
    s = path.lstat()
    need(statis(s.st_mode, directory) and not (getattr(s, "st_file_attributes", 0) & 0x400),
         "NON_PLAIN_INPUT")
    return s


def statis(mode, directory):
    return (stat.S_ISDIR if directory else stat.S_ISREG)(mode)


def read(path, cap=MAX_INPUT):
    s = plain(path)
    need(0 < s.st_size <= cap, "SIZE_CAP")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    need(len(raw) == s.st_size <= cap, "SIZE_CHANGED")
    return raw


def directory(path, expected):
    plain(path, directory=True)
    need({item.name for item in path.iterdir()} == set(expected), "INVENTORY_NOT_CLOSED")


def json_raw(raw):
    obj = json.loads(raw.decode("ascii"), object_pairs_hook=own_pairs)
    need(type(obj) is dict, "INVALID_JSON_SHAPE")
    return obj


def exact(obj, keys):
    return type(obj) is dict and set(obj) == set(keys)


def protected(name):
    return name.startswith(("df_q04_", "__imp_df_q04_", "_df_q04_"))


def coff(raw, forbid_w_direct_io=False):
    """Strict ordinary AMD64 COFF only; no archive, PE, BigObj, LTCG, weak alias or linker directive."""
    need(len(raw) >= 24, "BAD_COFF")
    machine, sections, _, symbol_off, count, opt, flags = struct.unpack_from("<HHIIIHH", raw)
    sect_end = 20 + sections * 40
    sym_end = symbol_off + count * 18
    need(machine == 0x8664 and 0 < sections < 97 and opt == 0 and flags & 2 == 0 and
         sect_end <= symbol_off and 0 < count <= 64000 and sym_end + 4 <= len(raw),
         "NONSTANDARD_AMD64_COFF")
    strings = struct.unpack_from("<I", raw, sym_end)[0]
    need(4 <= strings and sym_end + strings == len(raw), "BAD_COFF_STRING_TABLE")

    def string_at(i):
        need(4 <= i < strings, "BAD_COFF_STRING_OFFSET")
        start = sym_end + i
        end = raw.find(b"\0", start, sym_end + strings)
        need(end >= start, "BAD_COFF_STRING")
        return raw[start:end].decode("ascii")

    sects = []
    for i in range(sections):
        off = 20 + i * 40
        name = raw[off:off+8].split(b"\0", 1)[0].decode("ascii")
        if name.startswith("/"):
            need(name[1:].isascii() and name[1:].isdigit(), "BAD_COFF_SECTION_NAME")
            name = string_at(int(name[1:]))
        size, offset = struct.unpack_from("<II", raw, off + 16)
        attrs = struct.unpack_from("<I", raw, off + 36)[0]
        need(name != ".drectve" and not (attrs & 0x200), "EMBEDDED_LINK_DIRECTIVE")
        if offset:
            need(sect_end <= offset and offset + size <= symbol_off, "BAD_COFF_SECTION_BYTES")
        sects.append((attrs, size, offset))
    defs, undef = set(), set()
    i = 0
    while i < count:
        off = symbol_off + i * 18
        field, val, section, typ, klass, aux = struct.unpack_from("<8sIhHBB", raw, off)
        need(i + aux < count, "BAD_COFF_AUX_COUNT")
        name = (string_at(struct.unpack_from("<I", field, 4)[0]) if field[:4] == b"\0" * 4
                else field.split(b"\0", 1)[0].decode("ascii"))
        need(klass != 105, "WEAK_ALIAS_NOT_ALLOWED")
        name_lower = name.lower()
        need(not re.search(r"(?:^|_)fixture(?:_|$)", name_lower), "FIXTURE_SYMBOL_NOT_ALLOWED")
        if forbid_w_direct_io and klass == 2 and section == 0:
            bare = name.removeprefix("__imp_").lstrip("_")
            need(not re.fullmatch(r"(?:ReadFile(?:Ex)?|(?:Nt|Zw)ReadFile|CreateFile\w*|ReOpenFile)", bare),
                 "DIRECT_W_IO_IMPORT_NOT_ALLOWED")
        if protected(name):
            need(name.startswith("df_q04_") and klass == 2 and name not in (defs | undef),
                 "INVALID_PROTECTED_SYMBOL_OWNER")
            if section == 0:
                need(val == 0 and aux == 0, "NONSTRONG_PROTECTED_IMPORT")
                undef.add(name)
            else:
                need(1 <= section <= sections, "BAD_PROTECTED_SECTION")
                attrs, size, ptr = sects[section - 1]
                need(typ == 0x20 and attrs & 0x20000020 == 0x20000020 and ptr and val < size and
                     not (attrs & 0x1000), "NONSTRONG_PROTECTED_FUNCTION")
                defs.add(name)
        i += 1 + aux
    return defs, undef


def structure(root, manifest_pin):
    need(hexpin(manifest_pin), "MISSING_EXTERNAL_MANIFEST_PIN")
    directory(root, {"release-inventory.json", "objects", "evidence"})
    raw = read(root / "release-inventory.json", 64000)
    need(sha(raw) == manifest_pin, "MANIFEST_PIN_MISMATCH")
    m = json_raw(raw)
    need(exact(m, ("schema", "prior_frozen_object_audit", "source_tuple", "scope", "build_policy_sha256",
                   "objects", "evidence")) and m["schema"] == SCHEMA and
         m["prior_frozen_object_audit"] == FROZEN_OBJECT_AUDIT and
         m["source_tuple"] == SOURCE_TUPLE and
         m["scope"] == "private_original_release_candidate" and hexpin(m["build_policy_sha256"]),
         "WRONG_RELEASE_PLAN")
    need(exact(m["objects"], PLAN) and exact(m["evidence"], EVIDENCE), "MISSING_REAL_PROVIDER_OR_EVIDENCE")
    directory(root / "objects", PLAN)
    directory(root / "evidence", {name + ".json" for name in EVIDENCE})
    have, require, object_refs = set(), set(), set()
    for name, (target_defs, target_imports) in PLAN.items():
        want = m["objects"][name]
        need(hexpin(want) and want not in object_refs, "DUPLICATE_OR_INVALID_OBJECT_PIN")
        raw_obj = read(root / "objects" / name)
        need(sha(raw_obj) == want, "OBJECT_PIN_MISMATCH")
        d, u = coff(raw_obj, forbid_w_direct_io=name=="w-effect-r2.obj")
        need(d == target_defs and u == target_imports and not have & d, "PROTECTED_SYMBOL_SET_MISMATCH")
        have |= d
        require |= u
        object_refs.add(want)
    need(require <= have, "UNRESOLVED_PROTECTED_SYMBOL")
    seen = set()
    for name in sorted(EVIDENCE):
        pin = m["evidence"][name]
        need(hexpin(pin) and pin not in seen, "DUPLICATE_OR_INVALID_EVIDENCE_PIN")
        ev = read(root / "evidence" / (name + ".json"), 64000)
        need(sha(ev) == pin, "EVIDENCE_PIN_MISMATCH")
        e = json_raw(ev)
        need(exact(e, ("kind", "scope", "build_policy_sha256", "record_ref", "classification")) and
             e["kind"] == name and e["scope"] == m["scope"] and
             e["build_policy_sha256"] == m["build_policy_sha256"] and hexpin(e["record_ref"]) and
             e["classification"] == "claimed_original_requires_independent_authentication",
             "FIXTURE_OR_UNBOUND_EVIDENCE")
        seen.add(pin)
    return len(have), len(require)


def verdict(root, manifest_pin):
    result = dict(schema=SCHEMA, status="HOLD", structural_inventory=False,
                  actual_link=False, provider_authority=False, original_accessed=False, dispatch=False,
                  formal_acceptance=False, personal_acceptance=False)
    try:
        definitions, imports = structure(root, manifest_pin)
    except (OSError, ValueError, TypeError, struct.error, RecursionError) as exc:
        reason = str(exc)
        result["reason"] = (reason if type(exc) is ValueError and re.fullmatch("[A-Z0-9_]+", reason)
                            else "UNAVAILABLE_OR_INVALID_INPUT")
        return result
    result.update(structural_inventory=True, protected_definitions=definitions, protected_imports=imports,
                  reason="INDEPENDENT_AUTHENTICATION_AND_AUTHORIZED_LINK_NOT_ESTABLISHED")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps(dict(schema=SCHEMA, status="HOLD", reason="MISSING_RELEASE_ARGUMENTS")))
    else:
        print(json.dumps(verdict(Path(sys.argv[1]), sys.argv[2]), sort_keys=True))
    raise SystemExit(79)
