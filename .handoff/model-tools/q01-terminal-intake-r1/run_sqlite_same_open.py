"""Q01 isolated database/VFS replay; no download, credentials or live DB input.

Pass only the fixed sqlite-amalgamation-3500400.zip (SHA256 below). Windows:
use an x64 MSVC developer prompt. Linux requires --linux-fixtures after the
archive and exercises SQLite, not the Windows object guard or a real VFS pin.
"""
from hashlib import sha256, sha3_256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CP = HERE.parents[1] / "checkpoints"
D1 = CP / "Q01-Commissioned-D1-20261212/commissioned_d1.inc"
D2 = CP / "Q01-Commissioned-D2-20261212/read_window.inc"
PINS = CP / "DF6-W07-CONTROLLED-PROGRESS-003/C/Q01/linux-component-link.json"
ORIGINAL = CP / "DF6-W07-CONTROLLED-PROGRESS-008/q01_same_open_win32_008.cpp"
ZIP_SHA = "1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032"


class Refusal(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refusal(why)


def lf(path, digest=None):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    need(not digest or sha256(data).hexdigest() == digest, "historical_source_mismatch")
    return data


def terminal_fixture(root):
    # Reuse the same synthetic byte vector and raw pair checker. No inputs
    # from the caller, live database, production provider or user files.
    # Stage only the pinned sources in the new directory, never an
    # adjacent bytecode cache or another same-name module from the checkout.
    for name, pin in (
        ("test_terminal_pair.py", "d8f29f5c628876ab7877ff4e2b912238f6648dc5d745943d72fbe89ddaa303e9"),
        ("terminal_pair.py", "3ed0a47b1df46904c6eb13a04a43475fcdb906c8332dee786845978520fe6135"),
        ("terminal_intake.py", "2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa"),
    ):
        (root / name).write_bytes(lf(HERE / name, pin))
    sys.path.insert(0, str(root))
    from test_terminal_pair import Pair
    from terminal_intake import inspect
    pair = Pair()
    pair.setUp()
    v = pair.v
    check = inspect(v.terminal, v.sender_ack, pair.expected)
    need(check["reason"] == "caller_pins_match_only_not_provenance" and
         not check["authority"], "terminal_fixture")
    def array(name, data):
        return ("constexpr unsigned char " + name + "[]={" +
                ",".join(map(str, data)) + "};\n").encode("ascii")
    return (array("raw_terminal", v.terminal) + array("raw_ack", v.sender_ack) +
            array("raw_nonce", pair.expected.attempt_nonce))


def stage(root, archive):
    need(archive.is_file() and archive.stat().st_size == 2845716, "archive_size")
    raw = archive.read_bytes()
    need(sha256(raw).hexdigest() == ZIP_SHA, "archive_hash")
    pins = json.loads(lf(PINS, "3008625653d2da9da3941fffc87c80b6a9f190aed0aef8563ad45ab92f2ede6c"))
    with ZipFile(BytesIO(raw)) as zipped:
        for name, length, crc in (("sqlite3.c", 9282866, 0x054fd04e),
                                  ("sqlite3.h", 661968, 0x8f16f2ad)):
            info = zipped.getinfo("sqlite-amalgamation-3500400/" + name)
            need(info.file_size == length and info.CRC == crc, "entry_metadata")
            data = zipped.read(info)  # verifies actual member CRC too
            need(len(data) == length and
                 sha3_256(data).hexdigest() == pins["upstream_sha3_256"][name], "entry_hash")
            (root / name).write_bytes(data)
    # Compile the actual D1 stamp, comparisons and five declarations. No
    # placeholders for private object layouts or definitions of sealed ports.
    d1 = lf(D1, "7cdeeb0bd368e37b4f0245666af09744c921eb5a7239dfe99a3d46dc5e91f7a5")
    declarations, marker, _ = d1.partition(b"enum class stage {")
    need(marker, "D1_declaration_boundary")
    inputs = {
        "d1_contract.inc": declarations + b"}}\n",
        "read_window.inc": lf(D2, "1ba650fc8d85a5f850e8e1dfeda72bc74a5627146d6f737e4243d4ebb8985bb4"),
        "q01_terminal_candidate.hpp": lf(HERE / "q01_terminal_candidate.hpp"),
        "terminal_fixture.inc": terminal_fixture(root),
        "q01_candidate_factory.hpp": lf(HERE / "q01_candidate_factory.hpp"),
        "test_q01_candidate_factory.cpp": lf(HERE / "test_q01_candidate_factory.cpp"),
        ORIGINAL.name: lf(ORIGINAL, "ff935516e44793ace851d5fa4444819fdc9bcd2c76eef4c54435a5527a55fd22"),
        "q01_reader_owner.hpp": lf(HERE / "q01_reader_owner.hpp"),
        "q01_read_vfs.hpp": lf(HERE / "q01_read_vfs.hpp"),
        "sqlite_same_open.hpp": lf(HERE / "sqlite_same_open.hpp"),
        "test_sqlite_same_open.cpp": lf(HERE / "test_sqlite_same_open.cpp"),
    }
    for name, data in inputs.items():
        (root / name).write_bytes(data)
    return {name: sha256(data).hexdigest() for name, data in inputs.items()}


def main(out):
    win = sys.platform == "win32"
    need(len(sys.argv) >= 2 and ((win and len(sys.argv) == 2) or
         (sys.platform == "linux" and sys.argv[2:] == ["--linux-fixtures"])), "platform_arguments")
    need(sys.maxsize == 2**63 - 1, "x64_required")
    cc = shutil.which("cl.exe" if win else "cc")
    cxx = cc if win else shutil.which("g++")
    need(cc and cxx, "compiler")
    env = {k:v for k,v in os.environ.items() if k.upper() not in {"CL","_CL_","LINK","_LINK_"}}
    with TemporaryDirectory(prefix="df-q01-") as tmp:
        root = Path(tmp)
        out["stage"] = "inputs"
        out["source_lf_sha256"] = stage(root, Path(sys.argv[1]))
        out.update(archive_sha256=ZIP_SHA, sqlite="3.50.4")

        def run(label, args):
            out["stage"] = label
            return subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=120, check=True).stdout

        if win:
            run("sqlite_compile", [cc, "/nologo", "/TC", "/MD", "/Od", "/c", "/I.",
                 "/DSQLITE_THREADSAFE=1", "/DSQLITE_ENABLE_COLUMN_METADATA", "/D_CRT_SECURE_NO_WARNINGS", "sqlite3.c"])
            run("owner_link", [cxx, "/nologo", "/std:c++17", "/EHsc", "/MD", "/Od",
                 "/W4", "/WX", "/utf-8", "/I.", "/Feq01.exe", "test_sqlite_same_open.cpp",
                 "test_q01_candidate_factory.cpp", ORIGINAL.name, "sqlite3.obj", "/link", "/incremental:no", "/MACHINE:X64",
                 "OneCore.lib", "Kernel32.lib", "Advapi32.lib"])
            executable = root / "q01.exe"
            expected = b"SQLITE_WIN32_008_HELD_OBJECT_ONLY"
        else:
            run("sqlite_compile", [cc, "-I.", "-std=c11", "-O0", "-DSQLITE_THREADSAFE=1", "-DSQLITE_ENABLE_COLUMN_METADATA",
                 "-c", "sqlite3.c", "-o", "sqlite3.o"])
            run("owner_link", [cxx, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic",
                 "-I.", "test_sqlite_same_open.cpp", "test_q01_candidate_factory.cpp", "sqlite3.o", "-pthread", "-ldl", "-lm",
                 "-o", "q01"])
            executable = root / "q01"
            expected = b"SQLITE_UNIX_TRANSACTION_ONLY"
        out["image_sha256"] = sha256(executable.read_bytes()).hexdigest()
        receipt = run("transaction", [str(executable)]).splitlines()
        evidence = receipt.pop(0).split() if receipt else []
        need(len(evidence) == 4 and evidence[0] == b"Q01_R15_PARENT", "parent_scope")
        standard, extended, length = map(int, evidence[1:])
        need(standard > 8 and (standard < length <= extended - 8 if win else
                              extended == length == 0), "parent_limits")
        out.update(platform_parent_mx_pathname=standard,
                   longpath_parent_mx_pathname=extended or None,
                   longpath_database_utf8_bytes=length or None)
        need(receipt == [
            expected, b"Q01_R7_FACTORY_CANDIDATE_OBSERVATION_ONLY",
            b"Q01_R8_D2_SQLITE_TERMINAL_PROJECTION_ONLY",
            b"Q01_R9_REGISTERED_READER_D2_ONLY",
            b"Q01_R10_OWNER_LOCAL_DISPOSAL_ONLY",
            b"Q01_R11_FINAL_WINDOW_LOCAL_ONLY",
            b"Q01_R12_BOUND_SELECTION_LOCAL_ONLY",
            b"Q01_R13_SELECTED_CLOSURE_LOCAL_ONLY"], "fixture_output")
        out["stage"] = "cleanup"
    out.update(stage="complete", status="passed_synthetic_only", cleanup=not root.exists(),
               reader_parent_exact_pin=True, parent_copy_denied=True,
               oversized_reader_path_denied=True, mismatched_parent_denied=True,
               win32_longpath_selected=win, longpath_exceeds_win32_vfs_limit=win,
               longpath_stale_file_id_denied=win, longpath_busy_drain=win,
               longpath_stale_epoch_denied=win, g16_provenance_verified=False,
               selected_read_through_close=True, sampling_exception_drained=True,
               interrupt_held=True, lost_slot_drained=True, prior_revocation_veto=True,
               prior_identity_veto=True, prior_expiry_veto=True,
               selected_partial_drained=True, busy_reentry_denied=True,
               custody_swap_before_inspection_rejected=True,
               invalid_principal_before_registration=True,
               selected_factory=True, three_blob_parameters=True, selection_pin_retained=True,
               selected_duplicate_refused=True, selected_sql_override_refused=True,
               high_generation_blob=True, production_schema_bound=False,
               local_close_window=True, final_cut_floor_retained=True,
               close_hook_drift_rejected=True, busy_close_drain_only=True,
               final_epoch_change_rejected=True, protected_disposition=False,
               reader_owner_lifecycle=True, busy_close_retained=True, local_disposal_only=True,
               wrong_thread_disposal_rejected=True, reentrant_disposal_rejected=True,
               duplicate_terminal_row_rejected=True, partial_owner_drained=True,
               specialized_vfs_candidate=True, specialized_vfs_name="df-q01-held-ro-v1",
               specialized_vfs_d2=True, specialized_vfs_removed=True,
               stale_shared_lock_epoch_rejected=True, second_open_rejected=True,
               scoped_write_rejected=True, default_vfs_unchanged=True,
               visible_journal_rejected=True, wal_header_rejected=True,
               sealed_store_lock=False, production_vfs_qualified=False,
               d2_held_window=True, sqlite_terminal_candidate=True, vfs_owner_binding=True,
               protected_terminal_source=False, commissioned_enrollment=False,
               d2_principal="test_field_projection_only", native_qpc=win,
               sql_expression_rejected=True, text_for_blob_rejected=True,
               factory_lifecycle=True, factory_scope="borrowed_candidate_only",
               commissioned_provider=False, product_factory_linked=False,
               d1_declaration_types_checked=5, private_abi_verified=False,
               custody_drift_rejected=True, statement_reexecution_rejected=True,
               partial_acquisition_preserved=True, equal_next_row_rejected=True, terminal_release=False,
               sqlite_transaction=True, explicit_vfs="win32" if win else "unix",
               same_image_008=win, same_open_object_compared=win,
               same_file_separate_open_rejected=win, raw_handle_alias_rejected=win,
               file_id_drift_rejected=win, vfs_drift_rejected=True,
               generation_drift_rejected=True, wrong_owner_rejected=True,
               unheld_transaction_rejected=True)
    need(out["cleanup"], "cleanup")


if __name__ == "__main__":
    report = dict(scope="synthetic_only", platform=sys.platform, status="failed",
                  stage="platform", decision="HOLD_NO_LINK", acceptance=False,
                  authority=False, product_vfs=False, product_same_open_proven=False,
                  terminal_proven=False, dispatch=False, retry=False)
    try:
        main(report)
    except Exception as exc:
        report.update(status="failed", error=type(exc).__name__)
        if type(exc) is Refusal:
            report["reason"] = str(exc)
        if isinstance(exc, subprocess.CalledProcessError):
            combined = (exc.stdout or b"") + (exc.stderr or b"")
            report.update(exit_code=exc.returncode, diagnostic_sha256=sha256(combined).hexdigest(),
                          codes=sorted(set(re.findall(r"\b(?:C|D|LNK)[0-9]{4}\b",
                                                     combined.decode("ascii", "ignore"))))[:10])
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(1)
    print(json.dumps(report, sort_keys=True))
