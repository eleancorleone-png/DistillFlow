"""Assemble the offline 141 payload, only from the already hash-installed Windows SDK."""
import argparse
from email.parser import BytesParser
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from bundle_installer import validate_names
from freeze_local_registration_host_140 import freeze
import private_read_companion_141 as c

LOCK = "f81a5f57f51ded6b311356d19bf23496910fcbbdfa38c90ed3b7b38992bf098d"


def _normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def expected_versions(lock):
    c.need(c.digest(lock) == LOCK)
    result = {}
    for line in lock.decode("ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        matched = re.fullmatch(r"([\w.-]+) @ https://files.pythonhosted.org/(?:[\w./-]+/)?([\w.]+)-([\w.]+)-[\w.-]+\.whl --hash=sha256:[a-f0-9]{64}", line)
        c.need(matched is not None)
        label, wheel, version = matched.groups()
        name = _normalized(label)
        c.need(name == _normalized(wheel) and name not in result)
        result[name] = version
    return result


def _sdk(sdk, versions):
    c.need(sdk.is_absolute() and sdk.resolve(strict=True) == sdk and sdk.is_dir()
           and not getattr(sdk.lstat(), "st_file_attributes", 0) & 0x400)
    assets, found, size = {}, {}, 0
    for directory, children, files in os.walk(sdk, followlinks=False):
        base = Path(directory)
        for child in children:
            p = base / child
            c.need(not p.is_symlink() and not getattr(p.lstat(), "st_file_attributes", 0) & 0x400)
        children[:] = [x for x in children if x.casefold() not in ("__pycache__", "tests", "test", "demos", "demo")
                       and (base != sdk or x not in ("Scripts", "bin"))]
        for name in files:
            path = base / name
            info = c._plain(path)
            if name.casefold().endswith((".exe", ".pyc", ".pyo")) or name in ("direct_url.json", "RECORD", "INSTALLER", "REQUESTED"):
                continue
            key = "sdk/" + path.relative_to(sdk).as_posix()
            c.need(len(assets) < c.COUNT and info.st_size <= c.FILE_LIMIT)
            body = path.read_bytes()
            size += len(body)
            c.need(len(body) == info.st_size and size <= c.LIMIT)
            assets[key] = body
            if name == "METADATA" and base.parent == sdk and base.name.endswith(".dist-info"):
                metadata = BytesParser().parsebytes(body)
                label = _normalized(metadata["Name"])
                c.need(label not in found)
                found[label] = metadata["Version"]
    c.need(found == versions)
    return assets


def build(tooling, sdk, schema):
    stages = _sdk(sdk, expected_versions((tooling / "local_mcp_preview_126_windows.lock").read_bytes()))
    stages.update({
        c.SERVER: freeze((tooling / "local_mcpb_host_preview_128.py").read_bytes(),
                         candidate=c.S, label=c.LABEL, archive_sha256=c.P, launcher_sha256=c.L),
        c.CORE: (tooling / "local_preview_mcp_protocol.py").read_bytes(),
        c.MCPB: (tooling / "mcpb_manifest_128.json").read_bytes(),
        c.MCPB_SCHEMA: schema.read_bytes(),
    })
    validate_names(stages)
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_STORED) as output:
        for name, body in sorted(stages.items()):
            row = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            row.create_system = 3
            row.external_attr = 0o100444 << 16
            output.writestr(row, body)
    raw = buf.getvalue()
    pin = c.digest(raw)
    c.read_assets(raw, pin, validate_names)
    return raw, pin


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--sdk", type=Path, required=True)
    p.add_argument("--schema", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    try:
        raw, pin = build(Path(__file__).resolve().parent, args.sdk, args.schema)
        with args.output.open("xb") as f:
            c.need(f.write(raw) == len(raw))
        print(json.dumps({"status": "COMPANION_ASSETS_BUILT", "product_candidate": c.S,
                          "archive_sha256": pin, "bytes": len(raw)}, sort_keys=True))
        return 0
    except (Exception, KeyboardInterrupt):
        print("COMPANION_ASSET_BUILD_HOLD", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
