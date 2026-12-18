"""Hosted 076 witness: verified kit -> one install -> one browser result."""
import ctypes
from ctypes import wintypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import sys
from zipfile import ZipFile, BadZipFile, ZIP_STORED
import winreg

# Isolated Python only admits the explicitly staged, read-only witness siblings.
sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
try:
    import test_personal_cloud_standard_user as identity
    import check_personal_cloud_workspace_preview as ui
    import check_personal_cloud_first_task as first
    import check_personal_cloud_workspace_half as sample
    import check_personal_cloud_pinned_data as bounded
    import check_personal_cloud_half_transaction as oracle
finally:
    sys.path.pop(0)

PRODUCT = "eca4147052618cc6786e718a5e75dffb1a1f337b"
INNER = "f8ee200c0c73c70b5c65105178f6a01cff3a334b33de13f2e3c290cf343d9b51"
INSTALLER = "68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3"
LABEL = "distillflow-personal-cloud@0.66.0"
SIZE, COUNT, LIMIT = 1031845, 87, 1572864
NAMES = ("INSTALL.md", "bundle_installer.py", "distillflow-product.zip", "kit-manifest.json")
NEED = identity.need


class OuterHold(ValueError):
    pass


def digest(raw):
    return sha256(raw).hexdigest()


def unpack(raw, pin, length, staging, workspace, tool):
    # Test the exact installer entry seam with the wrong O pin and no output.
    # Construct a ZipFile only after these checks, on the same verified bytes.
    if len(raw) != length or digest(raw) != pin:
        raise OuterHold("OUTER_PIN")
    if os.path.lexists(staging) or os.path.lexists(workspace):
        raise OuterHold("EXISTING_TARGET")
    with ZipFile(BytesIO(raw), "r") as archive:
        entries = archive.infolist()
        NEED(tuple(e.filename for e in entries) == NAMES
             and all(e.orig_filename == e.filename and e.create_system == 3
                     and stat.S_IFMT(e.external_attr >> 16) == stat.S_IFREG
                     and e.compress_type == ZIP_STORED and not e.flag_bits & 1
                     and 0 < e.file_size <= LIMIT for e in entries), "OUTER_MEMBERS")
        contents = {name: archive.read(name) for name in NAMES}
    manifest = ui.exact(contents[NAMES[3]])
    NEED(manifest == {
        "schema": "DF-PERSONAL-CLOUD-INSTALL-KIT/1", "candidate_commit": PRODUCT,
        "candidate_tree": manifest["candidate_tree"], "package_label": LABEL,
        "inner_sha256": INNER, "kit_source_commit": tool,
        "members": {k: {"bytes": len(contents[k]), "sha256": digest(contents[k])}
                    for k in NAMES[:3]},
    } and re.fullmatch(r"[a-f0-9]{40}", manifest["candidate_tree"])
         and digest(contents[NAMES[1]]) == INSTALLER
         and len(contents[NAMES[2]]) == SIZE and digest(contents[NAMES[2]]) == INNER,
         "INNER_INSTALLER_OR_MANIFEST_PIN")
    staging.mkdir()
    for name in NAMES:
        with (staging / name).open("xb") as f:
            f.write(contents[name])
    return manifest["candidate_tree"]


def checkout_denial(checkout):
    # Python's Windows CRT can surface PermissionError/errno without a
    # winerror. Ask Win32 for just FILE_LIST_DIRECTORY or FILE_READ_DATA,
    # not a broader generic-read mask that could fail on unrelated rights.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    invalid = ctypes.c_void_p(-1).value
    for label, path, flags in (
        ("ROOT", checkout, 0x02000000),  # FILE_FLAG_BACKUP_SEMANTICS: open a directory
        ("PROBE", checkout / "tools" / "bundle_installer.py", 0),
    ):
        ctypes.set_last_error(0)
        # Exact checkout and ordinary file were resolved by the trusted parent.
        # OPEN_EXISTING, share read/write/delete, no create or write access.
        handle = create(str(path), 0x0001, 0x0007, None, 3, flags, None)
        code = ctypes.get_last_error()
        if handle != invalid:
            NEED(close(handle), "CHECKOUT_NATIVE_CLOSE_FAILED")
            NEED(False, "CHECKOUT_" + label + "_READABLE")
        # Missing paths, sharing violations and generic OSError do not pass.
        NEED(code == 5, "CHECKOUT_" + label + "_NATIVE_" + str(code))

class ActualLeaf(bounded.Retention064):
    """Reuse explicit keep and the 069 receiver, but read the original leaf."""
    def after(self, ui, launcher, cwd, home, raw, left, right):
        path = home / bounded.LEAF_064
        pin = digest(raw)
        doc = oracle.exact_json(raw)
        NEED(path.read_bytes() == raw and doc["schema"] == bounded.NEW_SCHEMA_064
             and doc["baseline"] == left and doc["candidate"] == right,
             "SAME_LEAF_ACTUAL_ROWS")
        before = path.lstat(), ui.stamp(home)
        sentinel = cwd / "outside-069"
        sentinel.mkdir()
        view = home / "view-069"
        NEED(not view.exists(), "FRESH_READER_ALREADY_PRESENT")
        proof = bounded._pinned_browser_069(
            ui, self.driver, launcher, home, sentinel / "missing", sentinel, raw, pin)
        view.rmdir()
        sentinel.rmdir()
        after = path.lstat()
        NEED(before[0].st_ino != 0 and (before[0].st_dev, before[0].st_ino)
             == (after.st_dev, after.st_ino) and path.read_bytes() == raw
             and before[1] == ui.stamp(home) and proof["pin"] == "MATCH"
             and proof["origin"] == "UNVERIFIED" and proof["stopped_and_listener_closed"]
             and proof["no_file_or_project_drift"], "SAME_LEAF_CHANGED")
        self.data.update(original_saved_leaf_read=True, producer_stopped_before_fresh_reader=True,
                         fresh_reader_browser_pin="MATCH", origin="UNVERIFIED",
                         fresh_reader_stopped=True, receiver_no_result_reexecution=True,
                         result_sha256=pin, bytes_retained=len(raw))


def main(data, sid, inner, passed_inputs, passed_scratch, tool, outer, installer, size, checkout):
    NEED(sys.platform == "win32" and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and sys.version_info >= (3, 11),
         "ISOLATED_WINDOWS_PYTHON_REQUIRED")
    NEED(re.fullmatch(r"S-1-5-21(?:-\d+){4}", sid)
         and re.fullmatch(r"[a-f0-9]{40}", tool) and re.fullmatch(r"[a-f0-9]{64}", outer)
         and re.fullmatch(r"[1-9][0-9]{0,6}", size) and SIZE < int(size) <= LIMIT
         and (inner, installer) == (INNER, INSTALLER), "OUTSIDE_PIN_INPUTS")
    inputs = Path(passed_inputs).resolve(strict=True)
    scratch = Path(passed_scratch).resolve(strict=True)
    checkout = Path(checkout)  # Do not resolve via the denied production path.
    NEED(inputs.parent == scratch.parent == Path(__file__).resolve().parents[2]
         and Path.cwd().resolve() == scratch and checkout.is_absolute()
         and not scratch.is_relative_to(checkout) and not inputs.is_relative_to(checkout)
         and not any((p / ".git").exists() for p in (scratch, *scratch.parents))
         and set(os.environ) <= {"SystemRoot", "SYSTEMROOT", "WINDIR", "SystemDrive", "SYSTEMDRIVE",
                                "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "PATH",
                                "GECKOWEBDRIVER"}, "SEPARATE_RECIPIENT")
    data["phase"] = "standard-user-and-fresh-profile"
    NEED(identity.whoami("/user", scratch) == {sid}
         and identity.USERS_SID in (groups := identity.whoami("/groups", scratch))
         and identity.ADMIN_SID not in groups and identity.elevation_flag() == 0
         and not identity.ctypes.windll.shell32.IsUserAnAdmin(), "NOT_ORDINARY_USER_TOKEN")
    with winreg.OpenKey(winreg.HKEY_USERS, sid):
        fresh = scratch / "profile"
        NEED(all(Path(os.environ[key]).resolve() == fresh for key in
                 ("USERPROFILE", "APPDATA", "LOCALAPPDATA"))
             and set(scratch.iterdir()) == {fresh} and not list(fresh.iterdir()),
             "CONSUMER_HAS_OLD_CACHE")
    data["phase"] = "producer-checkout-denial"
    checkout_denial(checkout)
    data.update(ordinary_user=True, fresh_profile=True, native_checkout_denied=True,
                credential_environment_not_inherited=True, checkout_denial_api="CreateFileW_READ_DATA")
    data["phase"] = "outer-gate"
    kit = inputs / "consumer-kit.zip"
    NEED(kit.resolve(strict=True) == kit and kit.stat().st_size == int(size), "OUTER_SIZE")
    with kit.open("rb") as f:
        raw = f.read(LIMIT + 1)
    stage = scratch / "verified-kit"
    target = scratch / "workspace"
    before = ui.stamp(scratch)
    wrong = ("1" if outer[0] == "0" else "0") + outer[1:]
    try:
        unpack(raw, wrong, int(size), stage, target, tool)
    except OuterHold as exc:
        NEED(str(exc) == "OUTER_PIN" and not stage.exists() and not target.exists()
             and ui.stamp(scratch) == before, "WRONG_PIN_TOUCHED_TARGET")
    else:
        NEED(False, "WRONG_PIN_ACCEPTED")
    tree = unpack(raw, outer, int(size), stage, target, tool)
    data.update(outer_sha256=outer, outer_bytes=int(size), inner_sha256=INNER,
                installer_sha256=INSTALLER, candidate_commit=PRODUCT, tool_commit=tool,
                wrong_pin_refused_before_unpack=True)
    data["phase"] = "installer-verify-and-install"
    install, bundle = stage / NAMES[1], stage / NAMES[2]

    def invoke(path, status, *args):
        trial = identity.python(path, *args, cwd=scratch)
        NEED(not trial.stderr, "PRODUCT_EMITTED_UNEXPECTED_STDERR")
        return identity.reply(trial, "076_PRODUCT", status)

    verified = invoke(install, "VERIFIED_NOT_INSTALLED", "verify", bundle, "--sha256", INNER)
    package = verified["package"]
    NEED(package["id"] + "@" + package["version"] == LABEL
         and len(package["files"]) == COUNT and not target.exists(), "FIXED_PAYLOAD_MISMATCH")
    target.mkdir()
    invoke(install, "WORKSPACE_READY", "init-workspace", target)
    receipt = invoke(install, "FILES_INSTALLED_NOT_EXECUTED", "install", bundle,
                     "--sha256", INNER, "--workspace", target)
    installed = target / LABEL
    NEED(receipt["sha256"] == INNER and receipt["workspace_relative_path"] == LABEL
         and receipt["package"] == package
         and ui.exact((installed / "bundle-manifest.json").read_bytes()) == receipt,
         "SAME_INSTALL_RECEIPT")
    source = ui.exact((installed / "SOURCE-PROVENANCE.json").read_bytes())
    NEED(source["candidate_commit"] == PRODUCT and source["candidate_tree"] == tree,
         "SAME_INSTALL_PROVENANCE")
    frozen = ui.stamp(installed)
    try:
        unpack(raw, outer, int(size), stage, target, tool)
    except OuterHold as exc:
        NEED(str(exc) == "EXISTING_TARGET" and ui.stamp(installed) == frozen,
             "EXISTING_INSTALL_CHANGED")
    else:
        NEED(False, "EXISTING_INSTALL_REPLACED")

    data["phase"] = "same-install-doctor"
    launcher = installed / "preview" / "launch.py"
    doctor = invoke(launcher, "INSTALLED_SOURCE_CONSISTENT", "doctor")
    NEED(doctor == {"status": "INSTALLED_SOURCE_CONSISTENT",
                    "scope": "INSTALLED_SOURCE_RECORD_ONLY"} and ui.stamp(installed) == frozen,
         "SAME_INSTALL_DOCTOR")
    data.update(doctor=doctor["status"], install_target=LABEL, inner_bytes=SIZE,
                payload_files=COUNT, existing_install_not_overwritten=True)

    data["phase"] = "installed-helper-binding"
    sys.path.insert(0, str(installed))
    try:
        from distillflow import edit_cli, file_personal, local_context
    finally:
        sys.path.pop(0)
    modules = edit_cli, file_personal, local_context
    for module in modules:
        NEED(Path(module.__file__).resolve(strict=True)
             == installed / "distillflow" / (module.__name__.rsplit(".", 1)[-1] + ".py"),
             "WITNESS_IMPORT_OUTSIDE_INSTALL")
    root = scratch / "browser-witness"
    root.mkdir()
    caller, chosen = root / "caller", root / "selected"
    caller.mkdir()
    first._private(ui, chosen, sid)
    keep = {}
    browser = {"pinned_keep_064": keep}
    snapshot = ui.stamp(caller)
    try:
        with ui.browser(root, browser) as visual:
            sample._visit(ui, visual, launcher, chosen, modules, browser, cancel=False,
                          bounded=bounded, first_launch_cwd=caller, retention=ActualLeaf(keep))
    finally:
        # Only a fixed phase label, not a trace, path, pairing code or nonce.
        data["phase"] = browser.get("phase", "BROWSER_START")
    NEED(browser["driver_cleanup"] == "SESSION_DELETED_TREE_STOPPED"
         and ui.stamp(caller) == snapshot and ui.stamp(installed) == frozen
         and keep["initial_isolation_directory_only_in_selected_root"]
         and keep["pre_snapshot_no_source_work_preview_or_transaction"]
         and keep["snapshot_only_after_explicit_approval"]
         and keep["distinct_stage_nonces"] == 2 and keep["visible_verdict"]
         and keep["file_missing_until_click"] and keep["positive_browser_click"]
         and keep["original_saved_leaf_read"], "SAME_INSTALL_BROWSER_CHAIN")
    checkout_denial(checkout)
    fields = ("distinct_stage_nonces", "file_missing_until_click", "positive_browser_click",
              "original_saved_leaf_read", "producer_stopped_before_fresh_reader",
              "fresh_reader_browser_pin", "origin", "fresh_reader_stopped",
              "receiver_no_result_reexecution", "result_sha256", "bytes_retained")
    data.update(status="WINDOWS_STANDARD_USER_CURRENT_KIT_076_PASS", phase="complete",
                first_result={key: keep[key] for key in fields}, installed_bytes_unchanged=True,
                browser_scope="one_047_072_positive_chain_and_069_reader",
                result_payload_transferred=False, formal_acceptance=False, release=False)


if __name__ == "__main__":
    evidence = {"status": "HOLD", "phase": "start", "sha256": INNER}
    try:
        main(evidence, *sys.argv[1:])
    except (OSError, ValueError, KeyError, RuntimeError, BadZipFile, ui.Held) as exc:
        code = str(exc)
        evidence["reason"] = code if re.fullmatch(r"[A-Z_0-9]{4,68}", code) else type(exc).__name__
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(0 if evidence["status"] == "WINDOWS_STANDARD_USER_CURRENT_KIT_076_PASS" else 2)
