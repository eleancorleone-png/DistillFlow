"""Extract the one reviewed installer as exact bytes, never via shell stdout."""
import hashlib
from pathlib import Path
import stat
import subprocess
import sys

SOURCE = "9049702ffdd009c91ee09648d2f640dab4a3ce7e"
DIGEST = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
OBJECT = SOURCE + ":tools/bundle_installer.py"


def need(ok, phase):
    if not ok:
        raise RuntimeError(phase)


def emit(path, repo):
    need(path.is_absolute() and path.parent.is_dir() and not path.exists(), "TARGET")
    parent = path.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and not getattr(parent, "st_file_attributes", 0) & 1024, "TARGET_PARENT")
    try:
        result = subprocess.run(["git", "cat-file", "blob", OBJECT], cwd=repo, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=15)
    except subprocess.CalledProcessError as error:
        raise RuntimeError("GIT_BLOB_READ") from error
    need(result.stderr == b"" and 0 < len(result.stdout) <= 262144, "GIT_BLOB_READ")
    need(hashlib.sha256(result.stdout).hexdigest() == DIGEST, "GIT_BLOB_PIN")
    with path.open("xb") as stream:
        need(stream.write(result.stdout) == len(result.stdout), "GIT_BLOB_WRITE")
    need(hashlib.sha256(path.read_bytes()).hexdigest() == DIGEST, "GIT_BLOB_READBACK")


if __name__ == "__main__":
    try:
        need(len(sys.argv) == 2, "INPUT")
        emit(Path(sys.argv[1]), Path(__file__).resolve().parents[1])
    except RuntimeError as error:
        print("DF160_EXTRACT_HOLD:" + str(error), file=sys.stderr)
        sys.exit(2)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        print("DF160_EXTRACT_HOLD:IO_OR_TIMEOUT", file=sys.stderr)
        sys.exit(2)
    print("DF160_EXTRACT_VERIFIED " + DIGEST)
