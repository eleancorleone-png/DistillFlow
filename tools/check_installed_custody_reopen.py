"""Hosted CI-only native reopen witness; synthetic version and terminal fixture."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_installed_local_result_registration_140 as reg


def run(a):
    reg.mark("HOST_ADMISSION")
    reg.need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
             and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
             and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
             and os.environ.get("GITHUB_ACTIONS") == "true", "HOST")
    reg.current_windows_sid(a.scratch)
    reg.mark("SOURCE_FREE")
    reg.need(reg.checkout_unavailable(a.checkout_probe), "SOURCE_FREE")
    reg.mark("INSTALL_INIT")
    install = a.scratch / "install"
    install.mkdir()
    reg.exact_proc(reg.launch(a.installer,"init-workspace",install,cwd=a.scratch),0)
    reg.mark("INSTALL")
    reg.exact_proc(reg.launch(a.installer,"install",a.bundle,"--sha256",a.sha256,
                              "--workspace",install,cwd=a.scratch),0)
    reg.mark("EXTERNAL_VERIFY")
    checked = reg.exact_proc(reg.launch(a.installer,"verify-installed",a.bundle,"--sha256",a.sha256,
                                       "--workspace",install,cwd=a.scratch),0)
    reg.need(checked["status"] == "INSTALLED_TREE_MATCH", "PACKAGE")
    target = (install / a.package_label).resolve()
    reg.need(json.loads((target / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"]
             == a.candidate_commit, "SOURCE")
    launcher = target / "preview" / "launch.py"
    reg.mark("FIXTURE")
    sid = reg.current_windows_sid(a.scratch)
    caller, inputs, project_dir = (a.scratch / key for key in ("caller", "fixture", "workspace"))
    for folder in (caller, inputs, project_dir):
        folder.mkdir()
    reg.private(project_dir, sid)
    old = reg.put(inputs/"original.txt", reg.ORIGINAL)
    revision = reg.put(inputs/"revision.txt", reg.REVISION)
    policy = reg.canonical(dict(schema="DF-INTEGER-REVIEW/1", target="tally", signature=["n"],
                               cases=[dict(inputs=[3],expected=5),dict(inputs=[-4],expected=-2)])) + b"\n"
    role_files = dict(zip(reg.ROLES, (reg.put(inputs/"integer.txt",reg.MATERIAL_SOURCE),
        reg.put(inputs/"proposal.json", reg.canonical(dict(before="n + 7",after="n + 2"))+b"\n"),
        reg.put(inputs/"policy.json",policy))))
    pins = {role:reg.sha(path.read_bytes()) for role,path in role_files.items()}
    project, binding, stale = reg.seed(launcher,caller,project_dir,old,revision,role_files,pins)
    reg.mark("FINAL_CHECK","REVISION")
    before = reg.capture(project_dir)
    # Use only installed imports after source-free installation and tree verification.
    spec = spec_from_file_location("df_installed_launcher", launcher)
    source = module_from_spec(spec)
    spec.loader.exec_module(source)
    sys.path.insert(0, str(target))
    from distillflow import local_custody_reopen, local_verify_result
    reg.need(all(Path(mod.__file__).resolve().is_relative_to(target)
                 for mod in (local_custody_reopen, local_verify_result)), "INSTALLED_ORIGIN")
    def encoded(obj):
        return reg.canonical(obj) + b"\n"
    version = "synthetic-version-1"
    body = dict(status="LOCAL_PREVIEW_ONLY",current="REVISION",intent=reg.REVISION_INTENT)
    reserve = dict(project_id=project,current="REVISION",binding=binding,occurrence="7"*32,
                   expected_body_sha256=reg.sha(encoded(body)))
    request = encoded(dict(jsonrpc="2.0",id=104,method="tools/call",
                           params={"name":"local_confirmed_intent_preview"}))
    response = encoded(dict(jsonrpc="2.0",id=104,result={"isError":False,
        "content":[{"type":"text","text":reg.canonical(body).decode()}]}))
    prior = encoded(reserve)
    def record(exit_code):
        seal = encoded(dict(occurrence=reserve["occurrence"],terminal="CLEAN",
            reserve_sha256=reg.sha(prior),request_sha256=reg.sha(request),response_sha256=reg.sha(response),
            sender_exit=0,responder_exit=exit_code))
        return encoded([line.decode() for line in (prior,request,response,seal)])
    def check(raw, *, change=None, returned_version=version):
        calls = []
        pin = {key: value for key,value in reserve.items() if key != "expected_body_sha256"}
        pin.update(key="synthetic/ci-example",version=version,version_sha256=sha256(version.encode()).hexdigest(),
                   size=len(raw),sha256=reg.sha(raw))
        bound = dict(reserve)
        if change:
            pin.update(change)
            bound.update(change)
        def get_exact(key, requested):
            calls.append((key,requested))
            reg.need(calls == [("synthetic/ci-example",version)], "EXACTLY_ONE_VERSION")
            return returned_version,raw
        status = local_verify_result.verify_private_custody_on_reopen(
            str(project_dir),installed_root=target,guard=source._first_directory,
            pin=pin,reserve=bound,get_exact_version=get_exact)
        return status,len(calls)
    reg.need(check(record(0)) == ("LOCAL_EXACT_VERSION_MATCH",1), "NATIVE_MATCH")
    reg.need(check(record(0),change={"binding":stale}) == ("UNKNOWN",0), "STALE_BINDING")
    reg.need(check(record(0),returned_version="wrong") == ("UNKNOWN",1), "WRONG_VERSION")
    reg.need(check(record(23)) == ("UNKNOWN",1), "NONZERO_TERMINAL")
    reg.need(reg.capture(project_dir) == before, "NO_PROJECT_WRITE")
    return dict(status="PASS_NATIVE_CUSTODY_REOPEN_FIXTURE_ONLY",ordinary=True,
                installed_guard=True, actual_editor_capture=False, live_s3=False,
                formal_acceptance=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for key in ("installer","bundle","scratch","checkout-probe"):
        parser.add_argument("--"+key,type=Path,required=True)
    for key in ("candidate-commit","sha256","installer-sha256","package-label"):
        parser.add_argument("--"+key,required=True)
    try:
        print(json.dumps(run(parser.parse_args())))
    except (Exception, KeyboardInterrupt) as exc:
        raise SystemExit(reg.fail(exc))
