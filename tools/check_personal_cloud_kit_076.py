"""CI only: assemble the fixed 076 kit; emit metadata, never binary transport."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from zipfile import ZIP_STORED, ZipFile

import build_personal_cloud_bundle as product
import build_personal_cloud_install_kit as kit
from bundle_installer import MAX_ARCHIVE, digest, need


P = "eca4147052618cc6786e718a5e75dffb1a1f337b"
INNER = "f8ee200c0c73c70b5c65105178f6a01cff3a334b33de13f2e3c290cf343d9b51"
INNER_BYTES = 1031845
FILES = 87
INSTALLER = "68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3"
INSTALLER_BLOB = "024e02d6a50a38060976c290c11bd53efddc83fe"
LABEL = "distillflow-personal-cloud@0.66.0"
ARCHIVE = "distillflow-0.66.0-kit.zip"
REPOSITORY = "eleancorleone-png/DistillFlow"
REF = "refs/heads/work/w14-current-offline-kit-first-verified-result-076"
MODULES = ("check_personal_cloud_kit_076.py", "build_personal_cloud_install_kit.py",
           "build_personal_cloud_bundle.py", "bundle_installer.py")


def create(repo, out, tool):
    need(product.OID.fullmatch(tool) and product.object_id(repo, "HEAD^{commit}") == tool,
         "DETACHED_TOOL_COMMIT_MISMATCH")
    # Detached HEAD, not a branch with a coincidentally matching revision.
    need(product.git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == b"HEAD", "TOOL_NOT_DETACHED")
    product.git(repo, "merge-base", "--is-ancestor", P, tool)
    tool_tree = product.object_id(repo, tool + "^{tree}")
    candidate_tree = product.object_id(repo, P + "^{tree}")
    tool_paths = tuple("tools/" + name for name in MODULES)
    tool_blobs = product.tree_files(repo, tool_tree, tool_paths)
    for relative in tool_paths:
        path = repo / relative
        need(path.is_file() and not path.is_symlink()
             and path.read_bytes() == product.read_blob(repo, tool_blobs[relative], 262144),
             "TOOL_WORKTREE_BYTES_MISMATCH")

    guide_blob = product.tree_files(repo, tool_tree, (kit.GUIDE_SOURCE_076,))[kit.GUIDE_SOURCE_076]
    guide = product.read_blob(repo, guide_blob, 65536)
    installer_blob = product.tree_files(repo, candidate_tree, (kit.INSTALLER_SOURCE,))[kit.INSTALLER_SOURCE]
    need(installer_blob == INSTALLER_BLOB and tool_blobs[kit.INSTALLER_SOURCE] == INSTALLER_BLOB,
         "INSTALLER_BLOB_MISMATCH")
    installer = product.read_blob(repo, installer_blob, 262144)
    need(digest(installer) == INSTALLER, "INSTALLER_PIN_MISMATCH")

    path = out / ARCHIVE
    receipt = kit.build(repo, path, P, kit_source_commit=tool, guide_source=kit.GUIDE_SOURCE_076)
    raw = path.read_bytes()
    outer = digest(raw)
    need(0 < len(raw) < 1536 * 1024 and receipt == {
        "status": "PACKED_OFFLINE_INSTALL_KIT", "candidate_commit": P,
        "candidate_tree": candidate_tree, "kit_source_commit": tool, "package_label": LABEL,
        "outer_sha256": outer, "inner_sha256": INNER, "installer_sha256": INSTALLER,
        "bytes": len(raw),
    }, "PACKAGING_RECEIPT_MISMATCH")
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 4 and {entry.filename for entry in entries} == kit.MEMBERS
             and all(entry.create_system == 3 and entry.external_attr >> 16 == 0o100644
                     and entry.compress_type == ZIP_STORED and 0 < entry.file_size < len(raw)
                     and entry.file_size == entry.compress_size for entry in entries), "ENVELOPE_MEMBERS")
        bodies = {entry.filename: archive.read(entry) for entry in entries}
    inner = bodies[kit.PRODUCT_NAME]
    need(len(inner) == INNER_BYTES and len(inner) <= MAX_ARCHIVE and digest(inner) == INNER
         and bodies[kit.GUIDE_NAME] == guide and bodies[kit.INSTALLER_NAME] == installer, "EMBEDDED_PINS")
    manifest = json.loads(bodies.pop(kit.MANIFEST_NAME))
    need(manifest == {
        "schema": kit.SCHEMA, "candidate_commit": P, "candidate_tree": candidate_tree,
        "kit_source_commit": tool, "package_label": LABEL, "inner_sha256": INNER,
        "members": {name: {"bytes": len(body), "sha256": digest(body)} for name, body in bodies.items()},
    }, "ENVELOPE_MANIFEST")
    with ZipFile(BytesIO(inner)) as archive:
        manifest = json.loads(archive.read("bundle-manifest.json"))
        need(manifest["id"] + "@" + manifest["version"] == LABEL and len(manifest["files"]) == FILES
             and sorted(archive.namelist()) == sorted([*manifest["files"], "bundle-manifest.json"]),
             "PRODUCT_MANIFEST")
    return {"outer_sha256": outer, "outer_bytes": len(raw), "candidate_commit": P, "kit_source_commit": tool}


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        need(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_EVENT_NAME") == "push"
             and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == REF,
             "FIXED_HOSTED_CI_REQUIRED")
        out = args.out
        need(out.is_absolute() and out.is_dir() and not out.is_symlink()
             and not any(out.iterdir()), "EMPTY_PRODUCTION_OUTPUT_REQUIRED")
        results = create(Path(__file__).resolve().parents[1], out, os.environ["GITHUB_SHA"])
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(json.dumps({"status": "HOLD", "scope": "fixed_kit_076_build", "reason": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(results, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
