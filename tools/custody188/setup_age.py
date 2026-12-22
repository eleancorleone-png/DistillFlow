"""Fetch the reviewed upstream age CLI, digest-pin and unpack only the two commands."""
import hashlib
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

release = "v1.4.0"
assets = {
    "nt": ("windows-amd64.zip", 20272849,
           "127128b0b996b289f83515cf623665c720260cbfbb3546fbf5954e5f50b7b45f"),
    "posix": ("linux-amd64.tar.gz", 19429511,
              "63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd"),
}


def main(destination):
    platform, size, digest = assets[os.name]
    name = f"age-{release}-{platform}"
    url = f"https://github.com/FiloSottile/age/releases/download/{release}/{name}"
    root = Path(destination)
    root.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        download = Path(temp) / "archive"
        with urllib.request.urlopen(url, timeout=45) as src:
            raw = src.read(size + 1)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise SystemExit("AGE_ASSET_DIGEST_MISMATCH")
        download.write_bytes(raw)
        suffix = ".exe" if os.name == "nt" else ""
        commands = ["age" + suffix, "age-keygen" + suffix]
        if suffix:
            with zipfile.ZipFile(download) as archive:
                for command in commands:
                    items = [x for x in archive.infolist()
                             if re.fullmatch(r"age/" + re.escape(command), x.filename)]
                    if len(items) != 1 or items[0].file_size > 20_000_000:
                        raise SystemExit("AGE_ARCHIVE_SHAPE_MISMATCH")
                    (root / command).write_bytes(archive.read(items[0]))
        else:
            with tarfile.open(download, "r:gz") as archive:
                for command in commands:
                    items = [x for x in archive.getmembers() if x.name == "age/" + command]
                    if len(items) != 1 or not items[0].isfile() or items[0].size > 20_000_000:
                        raise SystemExit("AGE_ARCHIVE_SHAPE_MISMATCH")
                    with archive.extractfile(items[0]) as stream:
                        (root / command).write_bytes(stream.read())
                    (root / command).chmod(0o700)


if __name__ == "__main__":
    main(sys.argv[1])
