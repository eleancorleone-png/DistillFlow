"""Build a file-only DistillFlow personal cloud bundle from one Git commit."""

import argparse
from hashlib import sha1
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile

import bundle_installer as bundle


PRODUCT_BASE = "532b6ab9e35512279f25d807ca8c55cce16fa4cf"
PRODUCT_TREE = "76749a99cdbf737b6cc240a6dc216041a94146e5"
PACKAGE_ID = "distillflow-personal-cloud"
VERSION = "0.76.0"
PREVIEW = ("preview/launch.py", "preview/QUICKSTART.md")
REQUIRED_MODULES = frozenset({
    "distillflow/__init__.py", "distillflow/edit_cli.py", "distillflow/personal_prepare_cli.py",
    "distillflow/patch_transaction.py", "distillflow/patch_test_policy.py", "distillflow/pure_integer_data.py", "distillflow/selected_integer_review.py", "distillflow/personal_fixture_cli.py",
    "distillflow/workspace_preview.py", "distillflow/workspace_half.py", "distillflow/workspace_shadow.py", "distillflow/task_result_handoff.py", "distillflow/workspace_research.py", "distillflow/fixture_published_context.py",
    "distillflow/fixture_restart_context.py", "distillflow/task_reuse.py",
    "distillflow/handoff_review_cli.py", "distillflow/paused_continuation.py", "distillflow/selected_task_intent.py", "distillflow/task_intent_review.py", "distillflow/fixture_fallback.py", "distillflow/retained_followup.py", "distillflow/selected_preview.py", "distillflow/proposal_scope_review.py", "distillflow/proposal_review_copy.py", "distillflow/edit_intent_preflight.py",
    "distillflow/personal_rt_coverage_cli.py", "distillflow/personal_rt_coverage.py", "distillflow/fixture_shared_memory.py", "distillflow/fixture_shared_memory_restart.py",
    "distillflow/fixture_handoff.py", "distillflow/fixture_evidence_review.py", "distillflow/fixture_occurrence_review.py", "distillflow/research.py", "distillflow/workspace.py",
})
WINDOWS_CI_089_ORIGIN = "distillflow/_ci089_origin.py"
WINDOWS_CI_090_KEEP_IO = "distillflow/_ci090_keep_io.py"
WINDOWS_CI_089_PACKAGE_ID = "distillflow-windows-ci-preflight-089"
PROVENANCE = "SOURCE-PROVENANCE.json"
OID = re.compile(r"[0-9a-f]{40}")
MODULE = re.compile(r"distillflow/(?:[A-Za-z_][A-Za-z0-9_]*/)*[A-Za-z_][A-Za-z0-9_]*\.py")


def git(repo, *args):
    # Neither the caller's location nor Git environment overrides select inputs.
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-replace-objects", "--literal-pathspecs", "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, env=env,
    )
    bundle.need(result.returncode == 0,
                f"git {args[0]} failed; use a checkout with the pinned candidate, product base, and complete ancestry")
    return result.stdout


def object_id(repo, ref):
    raw = git(repo, "rev-parse", "--verify", ref).decode("ascii").strip()
    bundle.need(OID.fullmatch(raw), "expected a Git SHA-1 object ID")
    return raw


def tree_files(repo, commit, paths):
    raw = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *paths)
    files = {}
    if raw:
        bundle.need(raw.endswith(b"\0"), "malformed Git tree")
        for row in raw[:-1].split(b"\0"):
            header, sep, filename = row.partition(b"\t")
            fields = header.decode("ascii").split()
            bundle.need(sep and len(fields) == 3, "malformed Git tree entry")
            mode, kind, oid = fields
            name = filename.decode("ascii")
            bundle.need(mode in ("100644", "100755") and kind == "blob"
                        and OID.fullmatch(oid) and name not in files
                        and bundle.is_safe_path(name),
                        "expected a regular, uniquely named Git blob")
            files[name] = oid
    return files


def read_blob(repo, oid, remaining):
    size = int(git(repo, "cat-file", "-s", oid).strip())
    bundle.need(0 <= size <= min(bundle.MAX_ITEM, remaining), "source byte limit exceeded")
    data = git(repo, "cat-file", "blob", oid)
    # Git IDs are provenance, not an archive trust pin; the installer uses SHA-256.
    prefix = f"blob {size}\0".encode("ascii")
    git_hash = sha1(prefix, usedforsecurity=False)
    git_hash.update(data)
    bundle.need(len(data) == size and git_hash.hexdigest() == oid,
                "Git blob content mismatch")
    bundle.need(not data.startswith(b"version https://git-lfs.github.com/spec/v1\n"),
                "Git LFS pointer is not a source file")
    return data


def build(repo, output, candidate_commit=None, *, windows_ci_089_pilot=False):
    output = Path(os.path.abspath(output))
    bundle.plain_path(output.parent, directory=True)
    bundle.need(not os.path.lexists(output), "output already exists")

    bundle.need(object_id(repo, f"{PRODUCT_BASE}^{{commit}}") == PRODUCT_BASE
                and object_id(repo, f"{PRODUCT_BASE}^{{tree}}") == PRODUCT_TREE,
                "pinned product base or tree mismatch")
    if candidate_commit is None:
        candidate_commit = object_id(repo, "HEAD^{commit}")
    bundle.need(OID.fullmatch(candidate_commit), "candidate must be a full Git SHA-1 commit ID")
    bundle.need(object_id(repo, f"{candidate_commit}^{{commit}}") == candidate_commit,
                "candidate object is not a commit")
    git(repo, "merge-base", "--is-ancestor", PRODUCT_BASE, candidate_commit)
    candidate_tree = object_id(repo, f"{candidate_commit}^{{tree}}")
    # Enumerate and read only immutable Git objects, not working-tree files.
    product = tree_files(repo, candidate_tree, ("distillflow",))
    if windows_ci_089_pilot:
        bundle.need(sys.platform == "win32" and WINDOWS_CI_089_ORIGIN in product,
                    "Windows CI 089 pilot requires its committed origin module")
    else:
        product.pop(WINDOWS_CI_089_ORIGIN, None)
        product.pop(WINDOWS_CI_090_KEEP_IO, None)
    package_id = WINDOWS_CI_089_PACKAGE_ID if windows_ci_089_pilot else PACKAGE_ID
    preview = tree_files(repo, candidate_tree, PREVIEW)
    bundle.need(REQUIRED_MODULES <= product.keys()
                and all(MODULE.fullmatch(name) for name in product),
                "candidate lacks a required module or violates the Python source allowlist")
    bundle.need(set(preview) == set(PREVIEW), "missing committed preview source files")
    files = product | preview
    bundle.need(len(files) + 1 <= bundle.MAX_FILES, "too many source files")
    bundle.validate_names([*files, PROVENANCE])

    record = {
        "schema": "DF-PERSONAL-CLOUD-SOURCE/2",
        "product_base": PRODUCT_BASE,
        "product_base_tree": PRODUCT_TREE,
        "candidate_commit": candidate_commit,
        "candidate_tree": candidate_tree,
        "blobs": files,
    }
    provenance = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("ascii")
    bundle.need(len(provenance) <= bundle.MAX_MANIFEST, "provenance byte limit exceeded")
    remaining = bundle.MAX_TOTAL - len(provenance)
    with tempfile.TemporaryDirectory(prefix="df-cloud-bundle-") as scratch:
        root = Path(scratch)
        source = root / "source"
        source.mkdir()
        for name, oid in sorted(files.items()):
            data = read_blob(repo, oid, remaining)
            destination = source / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            remaining -= len(data)
        (source / PROVENANCE).write_bytes(provenance)
        verified = root / "verified.zip"
        packed = bundle.pack(source, verified, package_id, VERSION)
        raw = bundle.small_file(verified, bundle.MAX_ARCHIVE)
        pin = packed["sha256"]
        manifest, members = bundle.verify(raw, pin)
        bundle.need(manifest["id"] == package_id and manifest["version"] == VERSION
                    and set(members) == set(files) | {PROVENANCE}
                    and members[PROVENANCE] == provenance,
                    "verified archive provenance or package label mismatch")
        # Publish only verified bytes. Exclusive creation also covers a racing writer.
        with output.open("xb") as stream:
            stream.write(raw)
    return {
        "status": packed["status"],
        "package_id": package_id,
        "version": VERSION,
        "package_label": f"{package_id}@{VERSION}",
        "size_bytes": len(raw),
        "sha256": pin,
        "file_count": packed["file_count"],
        "candidate_commit": candidate_commit,
        "candidate_tree": candidate_tree,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output", type=Path, required=True,
                        help="new archive path; relative paths use the caller's directory")
    parser.add_argument("--candidate-commit",
                        help="full Git commit ID; otherwise use GITHUB_SHA in Actions or snapshot local HEAD")
    parser.add_argument("--windows-ci-089-pilot", action="store_true",
                        help="build only the isolated Windows Actions 089 witness package; not authority")
    args = parser.parse_args(argv)
    try:
        candidate_commit = args.candidate_commit
        if candidate_commit is None and os.environ.get("GITHUB_ACTIONS") == "true":
            candidate_commit = os.environ.get("GITHUB_SHA", "")
            bundle.need(OID.fullmatch(candidate_commit), "Actions requires a full candidate commit ID")
        result = build(Path(__file__).resolve().parents[1], args.output, candidate_commit,
                       windows_ci_089_pilot=args.windows_ci_089_pilot)
    except (ValueError, OSError, BadZipFile, RuntimeError) as exc:
        print(json.dumps({"status": "HOLD", "reason": str(exc)}, sort_keys=True),
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
