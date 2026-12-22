"""Entry for a *reviewed* experiment-branch caller; not a trigger."""
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve(strict=True).parent
sys.path.insert(0, str(HERE))

import relay
import trial_controller as tx

CODEC_SOURCE = "84546b409bb62dfeacf6783c691311d07be33762"


def run_git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL, timeout=10, env={k:v for k,v in os.environ.items()
        if k.upper() in ("SYSTEMROOT","WINDIR","PATH","HOME","USERPROFILE","TMP","TEMP")}).strip()


def fixed_codec():
    runtime = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    root = Path(os.environ["DF188_CODEC_ROOT"])
    relay.require(root.is_absolute() and root.resolve(strict=True) == root
                  and root.parent == runtime and relay.fmt("df188-codec-[a-f0-9]{32}",root.name))
    relay.require(run_git(root,"rev-parse","HEAD").decode("ascii") == CODEC_SOURCE
                  and not run_git(root,"status","--porcelain","--untracked-files=all"))
    # Caller stages this fixed source in private ACL, under a different root
    # from ordinary-user writable inputs. Strict code outside the extant
    # original-workspace scope is never implicitly trusted here.
    sys.path.insert(1, str(root))
    from distillflow import local_custody_reopen as codec
    relay.require(Path(codec.__file__).resolve(strict=True) ==
                  root / "distillflow" / "local_custody_reopen.py")
    return codec


def main():
    stage="ADMISSION"
    try:
        relay.require(len(sys.argv)==2 and sys.argv[1] in {"Writer","Reader"}
            and os.environ.get("GITHUB_REPOSITORY")==tx.REPOSITORY
            and os.environ.get("GITHUB_REF")==tx.REF
            and os.environ.get("GITHUB_EVENT_NAME")=="push"
            and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
            and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
            and sys.flags.isolated and sys.dont_write_bytecode)
        account,bucket=os.environ.pop("DF188_TARGET").split()
        target=dict(account=account,bucket=bucket,target_pin=os.environ["DF188_TARGET_PIN"])
        run,source=os.environ["GITHUB_RUN_ID"],os.environ["GITHUB_SHA"]
        ready=os.environ["DF188_READER_READY"]
        with (HERE/"reader-recipient.txt").open("rb") as f:
            recipient=f.read(2048).decode("ascii").strip()
        relay.require(relay.fmt("age1pq1[0-9a-z]{1952}", recipient)
                      and ready==tx.expected_ready(recipient,run,source))
        codec=fixed_codec()
        from custody_roles import writer,reader
        age=Path(os.environ["DF188_AGE_BIN"])
        claim=lambda scope,verb:tx.file_claim(os.environ["DF188_GUARD_ROOT"],scope,verb)
        if sys.argv[1]=="Writer":
            stage="WRITER"
            relay.require(os.environ.get("DF188_POST_NATIVE_CLEANUP")=="1"
                          and "DF188_READER_IDENTITY" not in os.environ)
            raw=sys.stdin.buffer.read(32769)
            reserve=tx.native_reserve(raw)
            scope=dict(source=source,run=run,occurrence=reserve["occurrence"],
                       key=f"synthetic/{run}.json",size=len(raw),sha256=relay.digest(raw))
            receipt=tx.write_trial(age=age,recipient=recipient,raw=raw,scope=scope,target=target,
                 ready=ready,verifier=codec._verify,factory=writer,claim=claim)
            with open(os.environ["GITHUB_OUTPUT"],"a",encoding="ascii") as f:
                for k in ("ciphertext","version_digest","scope_commitment"):
                    f.write(f"{k}={receipt[k]}\n")
            print("DF188_CONDITIONAL_PUT_RECEIPT_READY")
        else:
            stage="READER"
            transmitted={name:os.environ.pop("DF188_"+name.upper()) for name
                         in ("ciphertext","version_digest","scope_commitment")}
            identity=os.environ.pop("DF188_READER_IDENTITY")
            relay.require(tx.read_trial(age=age,recipient=recipient,identity=identity,
                transmitted=transmitted,source=source,run=run,target=target,ready=ready,
                verify_retained_version=codec.verify_retained_version,factory=reader,claim=claim) is True)
            print("DF188_READER_EXACT_VERSION_MATCH")
    except Exception as err:
        from s3_guarded_once import Hold
        if isinstance(err,Hold) and str(err) in {"UNKNOWN_AFTER_PUT_NO_RETRY","UNKNOWN_AFTER_GET_NO_RETRY"}:
            print("DF188_"+str(err))
        else:
            print("DF188_HOLD_OR_UNKNOWN_"+stage+"_NO_RETRY")
        return 74
    return 0


if __name__=="__main__":
    sys.exit(main())
