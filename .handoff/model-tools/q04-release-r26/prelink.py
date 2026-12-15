"""Q04 structural check only. Trusted caller supplies approved separately.

validate(role, ((basename, immutable_coff_bytes), ...),
         approved=(role, ((basename, lowercase_sha256), ...),
                         ((binding_symbol, owner_basename), ...)))
All containers are tuples. Pin every object, including each binding owner.
Profiles: executor (R25), controller (R16), observer (private component only).
The tracked graph covers project externals, entry points and sodium init.
It does not establish ABI correctness, vendor closure or runtime behavior.
Never derive approved from candidates. This API cannot authenticate the caller,
identify stubs inside already trusted bytes, or authorize a subsequent link.
"""
import ast
from hashlib import sha256
from pathlib import Path
import re
from struct import unpack_from
from types import FunctionType


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _parser():
    path = (Path(__file__).resolve().parents[2] / "checkpoints" /
            "DF6-W07-CONTROLLED-PROGRESS-001" / "split_inventory.py")
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() in {
        "f20720400aa771ff652b7b69a34f10506cdca2cefed4603cfdf1e38b51011e4e",  # LF
        "2217802215c0e8cebaf96b551de579452646b2203028f2fc5454e1b8938dd89f",  # CRLF
    }, "PARSER_PIN")
    # Compile only verified bytes. Omit the unrelated historical P manifest read.
    tree = ast.parse(raw, str(path))
    tree.body = [n for n in tree.body if
                 (isinstance(n, ast.FunctionDef) and n.name in ("require", "externals", "graph"))
                 or (isinstance(n, ast.Assign) and n.targets[0].id in ("ENTRY", "ATTEMPT"))]
    ns = {"unpack_from": unpack_from}
    exec(compile(tree, str(path), "exec"), ns)
    return ns


CP = _parser()
ATTEMPT = CP["ATTEMPT"]
INIT = "__imp_sodium_init"
CODEC = "nc05_binding_fixture_bytes"

# Each row specifies the sole provider followed by ALL external consumers.
# None marks a port that must have a separate approved provider.
EX, IPC, LEND = "executor_r15.obj", "nc05_ipc_client_byte_r2.obj", "lender_r15.obj"
REG, FRAME = "nc05_registration_cut_r1.obj", "nc05_held_registration_review_r2_c5287_cursor_r21.obj"
CU, EN = "custody_r24.obj", "enrollment_r25.obj"
CTL, SERVER, RX = "controller_transport_entry_r1.obj", "server_r15.obj", "rx_r15.obj"
LIFE, SLOT, USE = "server_lifecycle.obj", "slot_r15.obj", "nc05_at_use_r1.obj"
PROT, HASH = "protected_r16.obj", "nc05_control_hash_r1.obj"
OBS, CUT = "observer_r16.obj", "observer_private_cut_r1.obj"
PROFILES = {
    "executor": {
        "wmain": (EX,),
        ATTEMPT: (IPC, EX),
        "df_nc05_peer_hold_r15": (LEND, EX),
        "df_nc05_native_read_registration_r1": (REG, EX),
        "df_nc05_ipc_borrow_verified_controller_channel_r1": (LEND, IPC),
        "df_nc05_ipc_client_observation_r1": (IPC, LEND),
        "df_nc05_review_held_registration_candidate_r1": (FRAME, REG),
        "df_nc05_trusted_borrow_controller_enrollment_byte_r2": (EN, LEND),
        "df_nc05_trusted_confirm_controller_enrollment_byte_r2": (EN, LEND),
        "df_nc05_custody_acquire_authenticated_registration_read_lease_r1": (CU, REG),
        "df_nc05_custody_confirm_current_registration_read_lease_r1": (CU, REG),
        "df_q04_assertion_r24": (CU,),
        "df_q04_enrollment_message_r25": (EN,),
        "df_nc05_qualified_registrar_ed25519_root_r1": (None, CU, EN, FRAME),
        "df_q04_broker_current_custody_r24": (None, CU),
        "df_q04_release_policy_r24": (None, CU, EN),
        "df_q04_broker_current_enrollment_r25": (None, EN),
        "df_q04_controller_enrollment_public_key_r25": (None, EN),
    },
    "controller": {  # R16 protected cut, not the earlier partial controller
        "wmain": (CTL,),
        ATTEMPT: (USE, SLOT),
        "df_nc05_server_handshake_once_r1": (SERVER, CTL),
        "df_nc05_receive_match_r15": (RX, SERVER),
        "df_nc05_join_r15": (SLOT, SERVER),
        "df_nc05_refresh_peer_r15": (SERVER, SLOT),
        "df_nc05_authenticated_held_cut_r15": (PROT, SLOT),
        "df_nc05_control_hash_r1": (HASH, USE, SLOT),
        "df_nc05_protected_acquire_slot_r1": (SLOT,),
        "df_nc05_protected_recheck_slot_r1": (SLOT,),
        **{"df_nc05_rx_" + s + "_r1": (SERVER, RX)
           for s in ("claim_connected", "read_current", "retire")},
        **{"df_nc05_server_" + s + "_r1": (LIFE, SERVER)
           for s in ("begin", "end", "still_current")},
        **{"df_nc05_control_" + s + "_r1": (SLOT, USE)
           for s in ("enter", "current", "fixed_fixture_only", "leave")},
        CODEC: ("codec.obj", SLOT),
        "df_nc05_authority_read_lease_r16": (None, PROT),
        "df_nc05_protected_reject_slot_r1": (None, PROT, SLOT),
        "df_nc05_protected_nc05_only_at_use_r1": (None, SLOT),
        "df_nc05_protected_retire_controller_r1": (None, SLOT),
        "df_nc05_protected_server_snapshot_r1": (None, LIFE),
        "df_nc05_protected_server_retire_r1": (None, LIFE),
    },
    "observer": {
        "df_q04_observer_bind_r16": (OBS,),
        "df_q04_observer_finish_r16": (OBS,),
        "df_q04_observer_private_cut_r1": (CUT, OBS),
    },
}
CORE = frozenset(row[0] for profile in PROFILES.values() for row in profile.values() if row[0])


class _Tracked(set):
    """Also track the codec, project imports and alternate image entries."""
    def __contains__(self, name):
        plain = name.removeprefix("__imp_")
        return (super().__contains__(plain) or plain.startswith(("df_", "nc05_", "q04_"))
                or plain == "DllMain" or plain.endswith("CRTStartup"))


# Keep graph's original ENTRY set. Only externals needs the broader filter.
externals = FunctionType(CP["externals"].__code__, dict(CP, ENTRY=_Tracked(CP["ENTRY"])))


def _pairs(rows, value_type, what):
    require(type(rows) is tuple, what)
    result = {}
    for row in rows:
        require(type(row) is tuple and len(row) == 2 and type(row[0]) is str
                and type(row[1]) is value_type, what)
        key, value = row
        require(key not in result, "DUPLICATE_" + what + ":" + key)
        result[key] = value
    return result


def _check(role, inputs, approved):
    require(type(role) is str and role in PROFILES, "ROLE")
    require(approved is not None, "NO_APPROVAL")
    require(type(approved) is tuple and len(approved) == 3 and
            type(approved[0]) is str and approved[0] == role, "APPROVED_ROLE")
    profile = PROFILES[role]
    pins = _pairs(approved[1], str, "PIN")
    bindings = _pairs(approved[2], str, "OWNER")
    base = {row[0] for row in profile.values()} - {None}
    ports = {s: sorted(users) for s, (owner, *users) in profile.items() if owner is None}
    require(bindings.keys() == ports.keys(), "BINDING_SET")
    owners = set(bindings.values())
    require(not owners & CORE and all(re.fullmatch(r"[a-z0-9_][a-z0-9_.-]*\.obj", n)
                                     for n in owners), "BINDING_OWNER")
    require(pins.keys() == base | owners, "PIN_SET")
    require(len(set(pins.values())) == len(pins) and
            all(re.fullmatch("[0-9a-f]{64}", p) for p in pins.values()), "PIN_VALUE")
    blobs = _pairs(inputs, bytes, "OBJECT")
    require(blobs.keys() == pins.keys(), "OBJECT_SET")
    for name, data in blobs.items():
        require(sha256(data).hexdigest() == pins[name], "DIGEST:" + name)

    objects = {n: externals(blobs[n]) for n in sorted(blobs)}
    graph = CP["graph"](objects, sorted(objects))
    require(not graph["project_undef"], "UNRESOLVED:" + ",".join(sorted(graph["project_undef"])))
    expected = {s: owner or bindings[s] for s, (owner, *_) in profile.items()}
    actual = {s: n for n, (defs, _) in objects.items() for s in defs}
    require(actual == expected, "SYMBOL_OWNERS")
    partial = CP["graph"](objects, sorted(base))
    require(partial["project_undef"] == ports, "PORT_CONSUMERS")
    for name, (_, refs) in objects.items():
        wanted = {s for s, row in profile.items() if name in row[1:]}
        if name in (EX, CU, EN):
            wanted.add(INIT)
        require(refs == wanted, "REFERENCES:" + name)
    if role != "observer":
        require(not graph["not_reached_from_entry"], "DISCONNECTED")
    return dict(role=role, target="private_noentry_component" if role == "observer" else "console",
                sha256=pins, owners=actual, base_ports=partial["project_undef"], graph=graph)


def validate(role, inputs, *, approved=None):
    """Only candidate_link_eligible=True permits consideration of these exact bytes."""
    result = dict(scope="prelink_only", candidate_link_eligible=False, link_verified=False,
                  qualified=False, accepted=False, nc05_run=False, production_bound=False)
    try:
        result.update(_check(role, inputs, approved))
    except ValueError as exc:
        return dict(result, error=str(exc))
    return dict(result, candidate_link_eligible=True)
