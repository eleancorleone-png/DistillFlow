"""Build-only measurement of one fixed W09 candidate; no install or execution."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import sysconfig
import tempfile
import zipfile

SOURCE = "b20cee936a83f0686f36b775f03f07a7654ec72e"
TREE = "257d2899beda36bc02ed24d5af78a44210ae9d8f"
LAUNCHER = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
SCHEMA = "068557824c651d6d49b86ad132adeafe62ca788d918b3e1e2b224bf0f91320fd"
LABEL = "distillflow-personal-cloud@0.92.0"


def check(ok):
    if not ok:
        raise ValueError("W09_MEASUREMENT_HOLD")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout


def main():
    check(sys.version_info[:3] == (3, 11, 9) and sysconfig.get_platform() == "win-amd64")
    tools = Path(__file__).resolve().parent
    root = tools.parent
    check(run("git", "rev-parse", "HEAD^", cwd=root).decode().strip() == SOURCE)
    check(run("git", "rev-parse", SOURCE + "^{tree}", cwd=root).decode().strip() == TREE)
    names = ("build_personal_cloud_bundle.py", "build_private_read_companion_141.py",
             "bundle_installer.py", "freeze_local_registration_host_140.py", "local_mcpb_host_preview_128.py",
             "local_mcp_preview_126_windows.lock", "mcpb_manifest_128.json", "private_entry_v3.py",
             "private_protocol_v3.py", "rotate_private_v3.py")
    for name in names:
        check((tools / name).read_bytes() == run("git", "show", SOURCE + ":tools/" + name, cwd=root))
    with tempfile.TemporaryDirectory(prefix="df-w09-picker-build-") as temp:
        work = Path(temp).resolve()
        product = work / "product.zip"
        report = json.loads(run(sys.executable, "-B", "-S", tools/"build_personal_cloud_bundle.py",
                     "--registration-candidate", "--candidate-commit", SOURCE, "--output", product, cwd=root))
        product_raw = product.read_bytes()
        product_pin = sha(product_raw)
        check(report["status"] == "PACKED_FILE_ONLY" and report["candidate_commit"] == SOURCE
              and report["candidate_tree"] == TREE and report["package_label"] == LABEL
              and report["sha256"] == product_pin)
        _, members = runpy.run_path(str(tools/"bundle_installer.py"))["verify"](product_raw, product_pin)
        check(sha(members["preview/launch.py"]) == LAUNCHER)
        freeze = runpy.run_path(str(tools/"freeze_local_registration_host_140.py"))["freeze"]
        adapter = freeze((tools/"local_mcpb_host_preview_128.py").read_bytes(), candidate=SOURCE,
                         label=LABEL, archive_sha256=product_pin, launcher_sha256=LAUNCHER)
        core = (tools/"private_protocol_v3.py").read_bytes()
        stage = work/"stage"
        # These values are measurement inputs only; do not use as independent
        # approval to launch a runtime in this same build job.
        rotate = runpy.run_path(str(tools/"rotate_private_v3.py"))["rotate"]
        rotate(tools, stage, product, SOURCE, product_pin, sha(adapter), sha(core))
        sdk = work/"sdk"
        run(sys.executable, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
            "install", "--no-index", "--no-deps", "--require-hashes", "--only-binary=:all:",
            "--no-compile", "--no-cache-dir", "--target", sdk, "-r", tools/"local_mcp_preview_126_windows.lock")
        schema = work/"mcpb-manifest-v0.4.schema.json"
        run("curl.exe", "-q", "--fail", "--silent", "--show-error", "--max-time", "30", "--max-filesize", "65536",
            "--output", schema, "https://raw.githubusercontent.com/modelcontextprotocol/mcpb/d66d732877559cc1bb2f3621803cfa7d04c3af7c/schemas/mcpb-manifest-v0.4.schema.json")
        check(sha(schema.read_bytes()) == SCHEMA)
        assets = work/"assets.zip"
        built = json.loads(run(sys.executable, "-B", "-S", stage/"build_private_read_companion_141.py",
                              "--sdk", sdk, "--schema", schema, "--output", assets, cwd=stage))
        check(built["status"] == "COMPANION_ASSETS_BUILT" and built["product_candidate"] == SOURCE
              and built["archive_sha256"] == sha(assets.read_bytes()))
        with zipfile.ZipFile(assets) as archive:
            check(archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist())))
            check(archive.read("server/launch.py") == adapter and
                  archive.read("server/local_preview_mcp_protocol.py") == core)
        entry = (stage/"private_read_companion_141.py").read_bytes()
        for name, raw in (("product", product_raw), ("assets", assets.read_bytes()),
                          ("entry", entry), ("adapter", adapter), ("protocol", core)):
            print(f"DF_W09_MEASURE name={name} bytes={len(raw)} sha256={sha(raw)}", flush=True)
    print("DF_W09_MEASUREMENT=PASS SCOPE=BUILD_ONLY", flush=True)


if __name__ == "__main__":
    main()
