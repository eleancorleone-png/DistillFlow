from io import BytesIO
import json
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import bundle_installer as kit


def zip_members(rows, files=None):
    if files is None:
        files = {name: kit.digest(body) for name, body, _ in rows}
    manifest = {"schema": kit.SCHEMA, "id": "test", "version": "1", "files": files}
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr(kit.MANIFEST, json.dumps(manifest).encode())
        for name, body, mode in rows:
            row = ZipInfo(name)
            row.create_system = 3
            row.external_attr = mode << 16
            z.writestr(row, body)
    return stream.getvalue()


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspace = self.root / "work"
        self.workspace.mkdir()
        self.file_mode = stat.S_IFREG | 0o644
        self.good = zip_members([("scripts/echo.py", b"raise Exception('not run')", self.file_mode)])

    def install(self, raw):
        return kit.install(self.workspace, raw, kit.digest(raw))

    def test_refuses_unmarked_workspace(self):
        with self.assertRaises(FileNotFoundError):
            self.install(self.good)
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_stages_file_without_running_it(self):
        kit.consent_workspace(self.workspace, initialize=True)
        record = self.install(self.good)
        self.assertEqual(record["status"], "FILES_INSTALLED_NOT_EXECUTED")
        self.assertEqual((self.workspace / "test@1" / "scripts/echo.py").read_bytes(),
                         b"raise Exception('not run')")

    def test_existing_install_is_not_overwritten(self):
        kit.consent_workspace(self.workspace, initialize=True)
        self.install(self.good)
        with self.assertRaisesRegex(kit.Held, "already exists"):
            self.install(self.good)

    def test_corrupt_pin_refuses_without_publishing(self):
        kit.consent_workspace(self.workspace, initialize=True)
        with self.assertRaisesRegex(kit.Held, "archive digest"):
            kit.install(self.workspace, self.good, "0" * 64)
        self.assertEqual([p.name for p in self.workspace.iterdir()], [kit.MARKER])

    def test_truncated_zip_refused_even_with_matching_hash(self):
        raw = self.good[:50]
        kit.consent_workspace(self.workspace, initialize=True)
        from zipfile import BadZipFile
        with self.assertRaises(BadZipFile):
            self.install(raw)
        self.assertFalse((self.workspace / "test@1").exists())

    def test_hash_mismatch_does_not_write_any_member(self):
        raw = zip_members([("x.txt", b"content", self.file_mode)], {"x.txt": "0"*64})
        kit.consent_workspace(self.workspace, initialize=True)
        with self.assertRaisesRegex(kit.Held, "member size or digest"):
            self.install(raw)
        self.assertEqual([p.name for p in self.workspace.iterdir()], [kit.MARKER])

    def test_wrong_manifest_file_set(self):
        raw = zip_members([("a.txt", b"a", self.file_mode)], {"b.txt": kit.digest(b"a")})
        with self.assertRaisesRegex(kit.Held, "file set"):
            kit.verify(raw, kit.digest(raw))

    def test_rejects_outside_paths_and_windows_names(self):
        for n in ("../out", "x/../out", "C:/data", "/data", "folder\\bad", "AUX.txt",
                  "file.txt:stream", "folder./file", "NUL/a"):
            with self.subTest(n=n), self.assertRaises(kit.Held):
                kit.validate_names([n])

    def test_case_and_prefix_collisions(self):
        for names in (["README", "readme"], ["Ab/file", "ab/other"], ["a", "a/b"], ["a/b", "a"], ["a", "a"]):
            with self.subTest(names=names), self.assertRaises(kit.Held):
                kit.validate_names(names)

    def test_symlink_member_is_refused(self):
        raw = zip_members([("a", b"outside", stat.S_IFLNK | 0o777)])
        with self.assertRaisesRegex(kit.Held, "nonregular"):
            kit.verify(raw, kit.digest(raw))

    def test_linked_workspace_is_refused(self):
        link = self.root / "link"
        link.symlink_to(self.workspace, target_is_directory=True)
        with self.assertRaises(kit.Held):
            kit.consent_workspace(link, initialize=True)

    def test_bad_download_urls_rejected_before_network(self):
        for url in ("http://github.com/a", "https://github.com.bad/a", "https://name@github.com/a",
                    "https://github.com:444/a", "https://127.0.0.1/a"):
            with self.subTest(url=url), self.assertRaises(kit.Held):
                kit.approved_url(url)

    def test_redirect_policy_rejects_unapproved_host(self):
        from urllib.request import Request
        with self.assertRaises(kit.Held):
            kit.CheckedRedirect().redirect_request(Request("https://github.com/a"), None, 302, "",
                                                    {}, "https://example.invalid/a")

    def test_claimed_install_hook_in_manifest_rejected(self):
        raw = json.dumps({"schema": kit.SCHEMA, "id": "x", "version": "1",
                          "files": {"x.txt": "0"*64}, "hook": "any"}).encode()
        with self.assertRaisesRegex(kit.Held, "unsupported bundle manifest"):
            kit.read_manifest(raw)

    def test_pack_cli_two_unrelated_packages_into_one_workspace(self):
        cli = [sys.executable, str(Path(kit.__file__))]
        def run(*args):
            p = subprocess.run([*cli, *map(str, args)], check=True, capture_output=True, text=True)
            return json.loads(p.stdout)
        run("init-workspace", self.workspace)
        for name, file, body in (("alpha", "app.py", b"print('not executed')"),
                                 ("bravo", "schema.json", b'{"type":"object"}')):
            src = self.root / name
            src.mkdir()
            (src / file).write_bytes(body)
            arc = self.root / (name + ".zip")
            result = run("pack", src, arc, name, "v1")
            self.assertEqual(run("verify", arc, "--sha256", result["sha256"])["status"],
                             "VERIFIED_NOT_INSTALLED")
            run("install", arc, "--sha256", result["sha256"], "--workspace", self.workspace)
            self.assertEqual((self.workspace / (name + "@v1") / file).read_bytes(), body)


if __name__ == "__main__":
    unittest.main()
