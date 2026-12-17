"""036 CI-only: independently assemble and verify two copies; emit pins only."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import sys
from zipfile import ZIP_STORED, ZipFile

import build_personal_cloud_bundle as product
import build_personal_cloud_install_kit as kit


CANDIDATE = "b898165a4e5dff57dbfadcb7b02375e7522072b8"
INNER = "1f4f4693fb886b47f9e221bd622c356657e9b00178dee66ca1cb945cac5f915b"
INSTALLER = "68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3"
INSTALLER_BLOB = "024e02d6a50a38060976c290c11bd53efddc83fe"
LABEL = "distillflow-personal-cloud@0.31.0"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def create(repo, out, tool):
    check(product.OID.fullmatch(tool) and product.object_id(repo, "HEAD^{commit}") == tool,
          "TOOL_COMMIT")
    tree = product.object_id(repo, CANDIDATE + "^{tree}")
    tool_tree = product.object_id(repo, tool + "^{tree}")
    installer_oid = product.tree_files(repo, tree, (kit.INSTALLER_SOURCE,))[kit.INSTALLER_SOURCE]
    guide_oid = product.tree_files(repo, tool_tree, (kit.GUIDE_SOURCE,))[kit.GUIDE_SOURCE]
    check(installer_oid == INSTALLER_BLOB, "INSTALLER_BLOB")
    guide = product.read_blob(repo, guide_oid, 65536)
    first = out / "one"
    second = out / "two"
    first.mkdir()
    second.mkdir()
    a, b = first / "distillflow-0.31.0-kit.zip", second / "distillflow-0.31.0-kit.zip"
    receipts = [kit.build(repo, path, CANDIDATE, kit_source_commit=tool) for path in (a, b)]
    raw = a.read_bytes()
    check(0 < len(raw) < (1536 * 1024) and raw == b.read_bytes()
          and receipts[0] == receipts[1], "REPEAT_BUILD")
    receipt = receipts[0]
    check(receipt == {"status": "PACKED_OFFLINE_INSTALL_KIT", "candidate_commit": CANDIDATE,
                      "candidate_tree": tree, "kit_source_commit": tool, "package_label": LABEL,
                      "outer_sha256": digest(raw), "inner_sha256": INNER,
                      "installer_sha256": INSTALLER, "bytes": len(raw)}, "BUILD_RECEIPT")
    with ZipFile(BytesIO(raw)) as wrapper:
        entries = wrapper.infolist()
        check(len(entries) == 4 and {m.filename for m in entries} == kit.MEMBERS
              and all(m.create_system == 3 and stat.S_ISREG(m.external_attr >> 16)
                      and m.compress_type == ZIP_STORED and 0 < m.file_size < len(raw)
                      and m.file_size == m.compress_size for m in entries), "FOUR_REGULAR_MEMBERS")
        bodies = {entry.filename: wrapper.read(entry) for entry in entries}
    check(bodies[kit.GUIDE_NAME] == guide, "GUIDE_FROM_PINNED_SOURCE")
    installer = bodies[kit.INSTALLER_NAME]
    inner = bodies[kit.PRODUCT_NAME]
    check(digest(installer) == INSTALLER and len(inner) == 796816 and digest(inner) == INNER,
          "EMBEDDED_BYTES")
    manifest = json.loads(bodies.pop(kit.MANIFEST_NAME))
    check(manifest == {"schema": kit.SCHEMA, "candidate_commit": CANDIDATE,
                       "candidate_tree": tree, "kit_source_commit": tool, "package_label": LABEL,
                       "inner_sha256": INNER,
                       "members": {name: {"bytes": len(body), "sha256": digest(body)}
                                   for name, body in bodies.items()}}, "FOUR_MEMBER_MANIFEST")
    with ZipFile(BytesIO(inner)) as inner_zip:
        m = json.loads(inner_zip.read("bundle-manifest.json"))
        check(m["id"] + "@" + m["version"] == LABEL and len(m["files"]) == 77
              and sorted(inner_zip.namelist()) == sorted([*m["files"], "bundle-manifest.json"]),
              "INNER_MANIFEST")
    # The ordinary Git blob ID is safe metadata, not a signature or publication.
    from hashlib import sha1
    git_header = ("blob " + str(len(raw))).encode("ascii") + bytes([0])
    return dict(receipt, status="W14_036_FIXED_KIT_REBUILT_TWICE",
                guide_blob=guide_oid, guide_sha256=digest(guide),
                installer_blob=installer_oid, outer_git_blob=sha1(git_header + raw).hexdigest(),
                inner_bytes=len(inner), inner_payload_files=len(m["files"]),
                outer_members=sorted(kit.MEMBERS), binary_published=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        check(os.environ.get("GITHUB_ACTIONS") == "true", "HOSTED_CI_REQUIRED")
        out = args.out
        check(out.is_absolute() and out.is_dir() and not out.is_symlink()
              and not any(out.iterdir()), "EMPTY_PRODUCTION_OUTPUT_REQUIRED")
        result = create(Path(__file__).resolve().parents[1], out, os.environ["GITHUB_SHA"])
    except Exception:
        print('{"status":"HOLD","scope":"fixed_kit_036_build"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
