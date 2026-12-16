# DistillFlow workspace bundle installer 1.0

This is the reusable file-installation portion of R12, not a replacement for the
historical SCM replay. It takes arbitrary package IDs and versions in a single
declared file-only ZIP format, without hard-coded W07 build folders or runtimes.
It verifies an independently obtained archive SHA-256, exact manifest and
member hashes, then publishes a verified fresh directory with a receipt.
Existing versions are never replaced. Nothing in a package runs during install.

Python 3.10+; use a dedicated, private workspace under a standard account.
An existing installer, arbitrary vendor ZIP/MSI/EXE, install hook, registry
change, or privileged operation is not accepted as an install action. To package
a trusted portable tool, use `pack` on an explicit clean input directory. Confirm
the source and license before doing so. Manifest and hashes verify integrity,
not publisher trust. Do not package an active workspace, credentials or private
evidence. On Windows do not run `init-workspace`/installation elevated.

```text
python bundle_installer.py init-workspace <existing-private-directory>
python bundle_installer.py pack <clean-input-directory> <output.zip> <package-id> <version>
python bundle_installer.py verify <output.zip> --sha256 <independent-archive-pin>
python bundle_installer.py install <output.zip> --sha256 <independent-archive-pin> --workspace <directory>
python bundle_installer.py fetch-install <approved-GitHub-HTTPS-URL> --sha256 <independent-archive-pin> --workspace <directory>
```

`fetch-install` permits only supported public GitHub HTTPS hosts (including
approved release asset redirects) and honors existing host HTTPS proxy policy.
For other approved sources, use an authorized downloader separately and pass
the independently verified archive and hash to `install`. Missing hashes, unsafe
member paths, unsupported files and manifest mismatches fail closed. A crash
can leave a staging directory or exclusive lock; inspect it rather than
blindly clearing it. The installer's lock coordinates cooperating processes,
not other applications or actors allowed to write the same workspace.

The release folder includes a file-only copy of the fixed Windows Role Kit
v0.2 for transport. Staging it does not create any Windows accounts. If needed,
the owner separately runs the trusted Role Kit from the local administrator
console and reviews the exact confirmation; never elevate the bundle installer
or execute a copy from a workspace other people can modify.

Historical reference: [R12 fixed archive](https://github.com/eleancorleone-png/DistillFlow/blob/267ec1e6f13cfc9ba0fe5a7c89ba885f91dbcbfc/.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-012/service/run_business_bundle_r12.py).
Run `python -m unittest -v` here for local fixtures. This is not a Windows
deployment or a W07 qualification.
