"""Generate DistillFlow's public metadata-only GitHub navigation from fetched Git refs."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess

REPO = "eleancorleone-png/DistillFlow"
BASE = "https://github.com/" + REPO
ORIGIN = "refs/remotes/origin/"
SCOPE = "allowlisted_fetched_refs_metadata_only"
LIMIT = 6_000_000
OID = re.compile(rb"[a-f0-9]{40}")
MODES = {
    b"100644 blob": "regular_files", b"100755 blob": "regular_files",
    b"120000 blob": "symlinks", b"040000 tree": "directories", b"160000 commit": "submodules",
}
COUNTS = ("regular_files", "directories", "symlinks", "submodules")
W07 = "personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1/"
BRANCHES = (
    ("main", "默认分支", "先读首页；默认分支不代表全部研发成果。", ()),
    ("w06-r1", "主线冻结基线 W06 R1", "可审查的候选源码与合成测试；不等于完整产品或 Windows 验收。", (
        ("基线说明", "README.md", "7811a18ab519dd9e184389d02204dcf1bde7d61a"),
    )),
    ("dev-handoff", "工程交接与 AEM", "含历史交接记录及 AEM 本地归档；旧状态文件不是当前任务入口。", (
        ("主线审计导航（历史）", ".handoff/MAINLINE-AUDIT-NAVIGATION-20261212.md", "98904def4bc755061973f816e01df171677f9d96"),
        ("AEM R1 说明", ".handoff/model-tools/df-aem-001/r1/README.md", "e4ef1eb2604733bab5e6387bc66654ae48f6d24b"),
        ("AEM R4 测试回执", ".handoff/model-tools/df-aem-001/r1/unattended-archive-r4-result.json", "75c095677226bb338f05e12c8bd1a35aa39e085b"),
    )),
    ("personal/w07-cloud-q01-q04-r1", "W07 个人版", "云端 Windows 受控实验与原机复现包；不代替原机实测或验收。", (
        ("原机复现入口", W07 + "START-HERE.md", "f39147037b862d3fab7ab39e19104e47aee602b3"),
        ("复现包回执", W07 + "package-receipt.json", "862d685e88764f7889100189cbf6bbcea43deae9"),
    )),
    ("personal/w07-cloud-dual-r1", "W07 Q01/Q04 云端候选", "两个持久组件的云端 Windows、失败谱系和原机准入；未集成验收。", (
        ("双线结果与操作卡", "personal/w07-cloud-dual-r1/README.md", "ebe1f8eb6a410ae3f9ef150995f02c8ae2bc5ab1"),
    )),
    ("personal/w07-cloud-dual-r2", "W07 Q01/Q04 只读增量", "独立复核的云端只读对账和观察身份；原机与真实授权仍为 HOLD。", (
        ("新增试验与边界", "personal/w07-cloud-dual-r2/README.md", "70b6b0447ac97c72bb5d2c9cf1484893d74d391d"),
    )),
    ("personal/w07-cloud-mainline-final-r1", "W07 主线云端整合", "云端组件证据与剩余原机门槛；尚未原机验收。", (
        ("主线入口", "personal/w07-cloud-mainline-final-r1/README.md", "4541506a063c86e5692253f15c35b5847dc67553"),
    )),
    ("personal/w07-cloud-vertical-r1", "W07 纵向联调", "Q04 与 Q03 云端夹具和 Q01 缺件核查；不代替原机验收。", (
        ("联调入口", "personal/w07-cloud-vertical-r1/README.md", "127979544e06498581d1e56b1bc9e2271435f38b"),
    )),
    ("personal/w07-cloud-wread-r1", "W07 W 一次读取", "云端组件证据与 Q01/Q03 进展；原机 HOLD。", (
        ("本轮结果", "personal/w07-cloud-wread-r1/README.md", "629189327140d9dbd4cbfdae8904f9915f7bcba8"),
    )),
    ("personal/w07-cloud-wread-r2", "W07 Q04 读后中断", "云端固定夹具只读对账，无原机验收。", (
        ("本轮结果", "personal/w07-cloud-wread-r2/README.md", "1a16e01454a31c66f1f73f4990a8b401069a431c"),
    )),
    ("personal/w07-cloud-wread-r3", "W07 Q04 终态回执", "已提交终态只读回查；云端夹具，不代替原机。", (
        ("本轮结果", "personal/w07-cloud-wread-r3/README.md", "b6e97f023445844ac68eb09da4a636ecfe9b21dd"),
    )),
    ("personal/token-and-migration-r1", "Token 与迁移实验", "固定样本基准与合成导入演练；不外推为生产节省或原机迁移。", (
        ("Token 基准", "personal/token-benchmark-r1/README.md", "bbdf3ddc0304c792093f6212568e9187023c915b"),
        ("迁移演练", "personal/migration-r1/README.md", "f06bdbaed0bd367ea683b158b53115b9c097f245"),
    )),
    ("experiment/chatagent-runtime", "CAR 支线", "架构、研究及受控原型；独立于 DistillFlow V1。", (
        ("CAR 导览", "experiments/chatagent-runtime/README.md", "d8ec73c2c2102ec6989058c879d439ce83424e3f"),
    )),
    ("research/mita-r1", "MITA 历史研究", "独立信任边界研究；非 Q04 正式证据。", (
        ("研究说明", "research/mita/README.md", "d741ba89d9537cac732fbb629fc462e7315153d9"),
    )),
    ("research-papers", "论文草稿", "工作草稿；未据此宣称投稿或录用。", (
        ("草稿与证据索引", "research/DF-RESEARCH-001/README.md", "09b7f3b0212ecb6083e37be03588d6717b40dbba"),
    )),
)
FILES = ("AEM-INDEX.md", "repository-index.json")


def _git(root, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=30, check=False,
        env={**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': ''},
    )
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError("Git metadata read failed or exceeded the input limit.")
    return result.stdout


def _oid(raw):
    if not OID.fullmatch(raw) or raw == b"0"*40:
        raise ValueError("Invalid Git object identity.")
    return raw.decode("ascii")


def _heads(raw):
    refs = {(ORIGIN + branch).encode(): branch for branch, *_ in BRANCHES}
    result = {}
    for line in raw.splitlines():
        name, sep, value = line.partition(b"\0")
        if name not in refs:
            continue
        branch = refs[name]
        if not sep or branch in result:
            raise ValueError("Duplicate or invalid registered ref.")
        result[branch] = _oid(value)
    if set(result) != set(refs.values()):
        raise ValueError("Fetch every registered origin branch before publishing.")
    return result


def _tree(raw, selected):
    if raw and not raw.endswith(b"\0"):
        raise ValueError("Incomplete Git tree listing.")
    known = {p.encode("ascii"): p for p in selected}
    seen = set()
    counts = Counter({key: 0 for key in COUNTS})
    hits = {}
    for row in raw[:-1].split(b"\0") if raw else ():
        meta, sep, path = row.partition(b"\t")
        kind, _, ident = meta.rpartition(b" ")
        if not sep or not path or path in seen or kind not in MODES:
            raise ValueError("Invalid or ambiguous Git tree metadata.")
        seen.add(path)
        value = _oid(ident)
        counts[MODES[kind]] += 1
        if path in known:
            hits[known[path]] = (MODES[kind], value)
    return dict(counts), hits


CHAT_PATHS = (
    ("state", ".handoff/STATE.json", "当前状态 STATE"),
    ("next_task", ".handoff/NEXT_TASK.json", "接续 NEXT_TASK"),
    ("governance", ".handoff/AGENTS.md", "治理 AGENTS"),
    ("history_census", ".handoff/checkpoints/DF-AEM-REPOSITORY-RETRIEVAL-001/README.md", "历史树普查"),
)


def _inventory(heads, read_tree):
    rows = []
    navigation = None
    for branch, title, boundary, selected in BRANCHES:
        sha = _oid(heads[branch].encode("ascii"))
        wanted = [v[1] for v in selected]
        if branch == "dev-handoff":
            wanted.extend(path for _, path, _ in CHAT_PATHS)
        counts, found = _tree(read_tree(sha), wanted)
        if branch == "dev-handoff":
            refs = []
            for key, path, label in CHAT_PATHS:
                hit = found.get(path)
                regular = hit is not None and hit[0] == "regular_files"
                if key == "history_census" and not regular:
                    continue
                refs.append(dict(id=key, path=path, label=label,
                    live_url=BASE + "/blob/dev-handoff/" + path if key != "history_census" else None,
                    snapshot_url=BASE + "/blob/" + sha + "/" + path if regular else None,
                    snapshot_blob=hit[1] if regular else None,
                    snapshot_status=("observed_regular_blob" if regular else
                                     "wrong_object_type" if hit else "absent_at_pin")))
            navigation = dict(live_ref="dev-handoff", snapshot_commit=sha, refs=refs,
                              execution_authority=False, private_originals="authorized_library_only")
        entries = []
        for label, path, prior_oid in selected:
            hit = found.get(path)
            state = ("absent_at_pin" if hit is None else
                     "wrong_object_type" if hit[0] != "regular_files" else
                     "matches_curated_git_blob" if hit[1] == prior_oid else "changed_not_curated")
            entries.append({
                "label": label, "path": path, "expected_curated_blob": prior_oid,
                "observed_object": hit[1] if hit else None, "status": state,
                "url": BASE + "/blob/" + sha + "/" + path if state == "matches_curated_git_blob" else None,
            })
        rows.append({
            "branch": branch, "title": title, "boundary": boundary, "commit": sha,
            "tree_url": BASE + "/tree/" + sha, "object_counts": counts, "curated_paths": entries,
        })
    return {
        "schema": "distillflow.aem.public-repository-index.v1",
        "repository": REPO, "scope": SCOPE, "branches": rows,
        "payload_bytes_read": False, "acceptance_evaluated": False,
        "navigation": navigation,
    }


def _files(report):
    md = [
        "# DistillFlow 仓库导览",
        "",
        "## Chat Instant · 先读当前入口",
        "",
        "先读 dev-handoff 的现行入口；以下固定快照只作复核，不以索引生成时间推定当前状态。",
        "",
        *[f'- [{v["label"]}]({v["live_url"]})' +
          (f' · [索引构建时固定快照]({v["snapshot_url"]})' if v["snapshot_url"] else " · 未验证固定快照")
          for v in report["navigation"]["refs"] if v["live_url"]],
        "",
        "取回顺序：固定当前 dev-handoff 提交 → 在该提交读 STATE.current_task、NEXT_TASK 与 AGENTS "
        "→ 按 STATE 的 checkpoint、receipt、product_commit 及 AGENTS 固定治理原文取证。"
        "若入口不一致或缺失，标记未核实；不要扫全仓或把导航当授权。PRD V1.0 和 013-P1 原件仅从获授权 Library 读取。",
        *[f'- [{v["label"]}]({v["snapshot_url"]})（历史定位，不代表最新状态）'
          for v in report["navigation"]["refs"] if v["id"] == "history_census"],
        "",
        "[项目首页](" + BASE + "#readme) · [手动刷新与运行记录](" + BASE + "/actions/workflows/aem-repository-index.yml)",
        "",
        "DistillFlow 面向个人使用，研究如何减少 AI 项目交接的上下文负担，并保留可追溯的证据。"
        "研发、个人实测和研究草稿分布在不同分支；默认分支不代表完整项目。",
        "",
        "先看主线冻结基线，想复现实验再进入 W07 或 Token/迁移分支。以下是 Git 提交快照，不是验收声明。",
        "",
        "| 想看什么 | 为什么去这里 | 固定入口 |",
        "| --- | --- | --- |",
    ]
    for row in report["branches"]:
        links = [f'[{v["label"]}]({v["url"]})' for v in row["curated_paths"] if v["url"]]
        if not links:
            links.append("[提交树](" + row["tree_url"] + ")")
        if any(v["url"] is None for v in row["curated_paths"]):
            links.append("有入口缺失或尚未复核")
        md.append(f'| {row["title"]} | {row["boundary"]} | {"、".join(links)} |')
    md.extend([
        "", "机器索引：[repository-index.json](repository-index.json)。",
        "AEM 只统计允许列表内已抓取的提交树。仅链接与已登记 Git blob 一致的精选文件；"
        "不读取证据载荷、不汇总私有路径、不读取未登记分支、不判定原机或产品验收。", "",
    ])
    return {
        FILES[0]: "\n".join(md).encode("utf-8"),
        FILES[1]: (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"),
    }


def generate(repo_root):
    """Entry for the trusted publisher. No network, checkout, Git mutation, or content reads."""
    if _git(repo_root, "config", "--local", "--get-all", "remote.origin.url").splitlines() not in (
        [BASE.encode()], [(BASE + ".git").encode()]
    ):
        raise ValueError("Checkout origin must be the fixed DistillFlow GitHub repository.")
    refs = [ORIGIN + b for b, *_ in BRANCHES]
    heads = _heads(_git(repo_root, "for-each-ref", "--format=%(refname)%00%(objectname)", *refs))
    return _files(_inventory(heads, lambda sha: _git(repo_root, "ls-tree", "-r", "-t", "-z", sha)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="existing empty scratch directory")
    args = parser.parse_args(argv)
    try:
        if not args.output_dir.is_dir() or any(args.output_dir.iterdir()):
            raise ValueError("Output requires an existing empty scratch directory.")
        for name, data in generate(args.repo_root).items():
            with (args.output_dir / name).open("xb") as target:
                target.write(data)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"Inventory stopped: {type(exc).__name__}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())