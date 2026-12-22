"""Assemble one offline transport kit around the existing fixed product ZIP."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

import build_personal_cloud_bundle as product
import bundle_installer as bundle


INSTALLER_SOURCE = "tools/bundle_installer.py"
GUIDE_SOURCE = "tools/OFFLINE_INSTALL_KIT.md"
_GUIDED_KEEP_GUIDE = "tools/OFFLINE_INSTALL_KIT_GUIDED_KEEP_162.md"
_GUIDED_KEEP_CANDIDATE = "3650d39bcc03ea83a9cf5e76a0f655c6d1a627ab"
_GUIDED_KEEP_INNER = "2f3caa3baccdfa53dc0bf386f3e41b0b63f75265b97e45053dae34daa4ab3309"
_GUIDED_KEEP_INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
_GROUPED_REOPEN_GUIDE = "tools/OFFLINE_INSTALL_KIT_GROUPED_REOPEN_182.md"
_GROUPED_REOPEN_CANDIDATE = "f6351277ddf4ecf84cae634e133d237a1de50cf2"
_GROUPED_REOPEN_TREE = "9d1f795068078db7a09a75ef2064d36b87d9391c"
_GROUPED_REOPEN_INNER = "b8b37aa385d9e72eb6c2cd93da574eee39d87ed1ef86d1e436784f3484aa1ec7"
_GROUPED_REOPEN_INSTALLER = _GUIDED_KEEP_INSTALLER
_CURRENT_GUIDE = "tools/OFFLINE_INSTALL_KIT_CURRENT_191.md"
_CURRENT_CANDIDATE = "98b5e23a2026cab0dd3030f5fcfd6554865e98d8"
_CURRENT_TREE = "8ca0f5a3efeece17e9dad9b6a39730675a3eaccc"
_CURRENT_INNER = "69cac0df070350a90902776a33d246fc941648189632a88ba282d51bac1a5d6c"
_CURRENT_INSTALLER = _GUIDED_KEEP_INSTALLER
INSTALLER_NAME = "bundle_installer.py"
GUIDE_NAME = "INSTALL.md"
PRODUCT_NAME = "distillflow-product.zip"
MANIFEST_NAME = "kit-manifest.json"
SCHEMA = "DF-PERSONAL-CLOUD-INSTALL-KIT/1"
MEMBERS = frozenset({INSTALLER_NAME, GUIDE_NAME, PRODUCT_NAME, MANIFEST_NAME})
_INSTALLER_LIMIT = 256 * 1024
_GUIDE_LIMIT = 64 * 1024


def _assemble(inner, receipt, installer, guide, kit_source_commit):
    """Build four constant root members; no generic path or extraction support."""
    bundle.need(0 < len(inner) <= bundle.MAX_ARCHIVE
                and 0 < len(installer) <= _INSTALLER_LIMIT
                and 0 < len(guide) <= _GUIDE_LIMIT,
                "offline kit member size out of bounds")
    inner_pin = bundle.digest(inner)
    bundle.need(inner_pin == receipt["sha256"], "inner archive differs from product builder")
    bodies = {GUIDE_NAME: guide, INSTALLER_NAME: installer, PRODUCT_NAME: inner}
    manifest = {
        "schema": SCHEMA,
        "candidate_commit": receipt["candidate_commit"],
        "candidate_tree": receipt["candidate_tree"],
        "package_label": receipt["package_label"],
        "inner_sha256": inner_pin,
        "kit_source_commit": kit_source_commit,
        "members": {name: {"bytes": len(body), "sha256": bundle.digest(body)}
                    for name, body in bodies.items()},
    }
    bodies[MANIFEST_NAME] = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    bundle.need(bodies.keys() == MEMBERS, "unexpected offline kit member")
    bundle.validate_names(sorted(bodies))
    output = BytesIO()
    # Same deterministic ZIP metadata as the file-only builder, but not a
    # second install format: a transport wrapper needs no runtime or verifier.
    with ZipFile(output, "w", allowZip64=False) as z:
        for name, body in sorted(bodies.items()):
            member = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            z.writestr(member, body, compress_type=ZIP_STORED)
    return output.getvalue()


def build(repo, output, candidate_commit, *, kit_source_commit=None,
          kit_source_installer_sha256=None, guided_keep_guide=False, grouped_reopen_guide=False, current_personal_kit_guide=False):
    target = Path(os.path.abspath(output))
    bundle.plain_path(target.parent, directory=True)
    bundle.need(not os.path.lexists(target), "output already exists")
    bundle.need(type(candidate_commit) is str and product.OID.fullmatch(candidate_commit),
                "inner product must be a full immutable Git commit")
    bundle.need(sum(map(bool, (guided_keep_guide, grouped_reopen_guide, current_personal_kit_guide))) <= 1, "select at most one fixed guide variant")
    if guided_keep_guide:
        bundle.need(candidate_commit == _GUIDED_KEEP_CANDIDATE
                    and kit_source_installer_sha256 == _GUIDED_KEEP_INSTALLER,
                    "guided keep guide requires the exact approved candidate and installer pin")
    if grouped_reopen_guide:
        bundle.need(candidate_commit == _GROUPED_REOPEN_CANDIDATE
                    and kit_source_installer_sha256 == _GROUPED_REOPEN_INSTALLER,
                    "grouped reopen guide requires the exact 180 candidate and independent installer pin")
    if current_personal_kit_guide:
        bundle.need(candidate_commit == _CURRENT_CANDIDATE
                    and kit_source_installer_sha256 == _CURRENT_INSTALLER
                    and kit_source_commit is not None,
                    "current guide requires the exact latest candidate and independent installer pin")
    guide_source = (_CURRENT_GUIDE if current_personal_kit_guide
                    else _GROUPED_REOPEN_GUIDE if grouped_reopen_guide
                    else _GUIDED_KEEP_GUIDE if guided_keep_guide else GUIDE_SOURCE)
    source_override = kit_source_installer_sha256 is not None
    if source_override:
        bundle.need(type(kit_source_commit) is str and product.OID.fullmatch(kit_source_commit)
                    and type(kit_source_installer_sha256) is str
                    and bundle.HASH.fullmatch(kit_source_installer_sha256),
                    "kit-source installer requires an explicit full source commit and independent SHA-256")
    if kit_source_commit is None:
        kit_source_commit = product.object_id(repo, "HEAD^{commit}")
    bundle.need(type(kit_source_commit) is str and product.OID.fullmatch(kit_source_commit)
                and product.object_id(repo, f"{kit_source_commit}^{{commit}}") == kit_source_commit,
                "kit source must be a full immutable Git commit")
    guide_tree = product.object_id(repo, f"{kit_source_commit}^{{tree}}")

    installer = None
    if source_override:
        sources = product.tree_files(repo, guide_tree, (INSTALLER_SOURCE,))
        bundle.need(sources.keys() == {INSTALLER_SOURCE}, "fixed commit lacks the standalone installer")
        installer = product.read_blob(repo, sources[INSTALLER_SOURCE], _INSTALLER_LIMIT)
        bundle.need(bundle.digest(installer) == kit_source_installer_sha256,
                    "kit-source installer does not match independent SHA-256")

    with tempfile.TemporaryDirectory(prefix="df-offline-kit-") as scratch:
        inner = Path(scratch) / PRODUCT_NAME
        receipt = product.build(repo, inner, candidate_commit)
        inner_raw = bundle.small_file(inner, bundle.MAX_ARCHIVE)
        if guided_keep_guide:
            bundle.need(receipt["sha256"] == _GUIDED_KEEP_INNER and bundle.digest(inner_raw) == _GUIDED_KEEP_INNER,
                        "guided keep guide does not match the fixed inner candidate")

        if grouped_reopen_guide:
            bundle.need(receipt["candidate_tree"] == _GROUPED_REOPEN_TREE
                        and receipt["sha256"] == _GROUPED_REOPEN_INNER
                        and bundle.digest(inner_raw) == _GROUPED_REOPEN_INNER
                        and len(inner_raw) == 1312649 and receipt["file_count"] == 102,
                        "grouped reopen guide does not match the fixed installed candidate")

        if current_personal_kit_guide:
            bundle.need(receipt["candidate_tree"] == _CURRENT_TREE
                        and receipt["sha256"] == _CURRENT_INNER
                        and bundle.digest(inner_raw) == _CURRENT_INNER
                        and len(inner_raw) == 1316012 and receipt["file_count"] == 102
                        and receipt["package_label"] == "distillflow-personal-cloud@0.91.0",
                        "current guide does not match the fixed 187 installed candidate")

        # Preserve the historical byte-for-byte path unless a distinct,
        # caller-pinned installer was explicitly selected above.
        if not source_override:
            product_sources = product.tree_files(repo, receipt["candidate_tree"], (INSTALLER_SOURCE,))
            bundle.need(product_sources.keys() == {INSTALLER_SOURCE},
                        "fixed commit lacks the standalone installer or offline guide")
            installer = product.read_blob(repo, product_sources[INSTALLER_SOURCE], _INSTALLER_LIMIT)
        kit_sources = product.tree_files(repo, guide_tree, (guide_source,))
        bundle.need(kit_sources.keys() == {guide_source},
                    "fixed commit lacks the standalone installer or offline guide")
        guide = product.read_blob(repo, kit_sources[guide_source], _GUIDE_LIMIT)
        kit = _assemble(inner_raw, receipt, installer, guide, kit_source_commit)

    with target.open("xb") as stream:
        stream.write(kit)
    report = {
        "status": "PACKED_OFFLINE_INSTALL_KIT",
        "candidate_commit": receipt["candidate_commit"],
        "candidate_tree": receipt["candidate_tree"],
        "kit_source_commit": kit_source_commit,
        "package_label": receipt["package_label"],
        "outer_sha256": bundle.digest(kit),
        "inner_sha256": receipt["sha256"],
        "installer_sha256": bundle.digest(installer),
        "bytes": len(kit),
    }
    if source_override:
        report["installer_source_commit"] = kit_source_commit
    if guided_keep_guide:
        report["guide_variant"] = "GUIDED_KEEP_159_CANDIDATE"
    if grouped_reopen_guide:
        report["guide_variant"] = "GROUPED_REOPEN_180_CANDIDATE"
    if current_personal_kit_guide:
        report["guide_variant"] = "CURRENT_187_CANDIDATE"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output", type=Path, required=True, help="new kit ZIP path")
    parser.add_argument("--candidate-commit", required=True, help="full approved inner product Git commit")
    parser.add_argument("--kit-source-commit", help="full instructions/tooling commit; defaults to Actions SHA or HEAD")
    parser.add_argument("--kit-source-installer-sha256",
                        help="independent installer digest; requires an explicit full --kit-source-commit")
    guides = parser.add_mutually_exclusive_group()
    guides.add_argument("--guided-keep-guide", action="store_true",
                        help="pair only the independently pinned 159 candidate and installer with its dedicated guide")
    guides.add_argument("--grouped-reopen-guide", action="store_true",
                        help="pair only the independently pinned 180 candidate and installer with its dedicated guide")
    guides.add_argument("--current-personal-kit-guide", action="store_true",
                        help="pair only the independently pinned 187 candidate and installer with its dedicated guide")
    args = parser.parse_args(argv)
    try:
        ref = args.kit_source_commit
        if args.kit_source_installer_sha256 is not None:
            bundle.need(ref is not None, "kit-source installer requires explicit --kit-source-commit")
        if ref is None and os.environ.get("GITHUB_ACTIONS") == "true":
            ref = os.environ.get("GITHUB_SHA", "")
            bundle.need(product.OID.fullmatch(ref), "Actions requires a full kit source commit ID")
        result = build(Path(__file__).resolve().parents[1], args.output, args.candidate_commit,
                       kit_source_commit=ref, kit_source_installer_sha256=args.kit_source_installer_sha256,
                       guided_keep_guide=args.guided_keep_guide, grouped_reopen_guide=args.grouped_reopen_guide,
                       current_personal_kit_guide=args.current_personal_kit_guide)
    except (ValueError, OSError, BadZipFile, RuntimeError) as exc:
        print(json.dumps({"status": "HOLD", "reason": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
