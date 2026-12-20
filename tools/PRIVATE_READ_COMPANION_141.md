# 141 offline private reader companion (candidate)

The two deliverables are the separately pinned `private_read_companion_141.py`
entry and `df141-assets.zip`. Use them only with the fixed, independently
verified personal-cloud 0.92.0 candidate from 140. The recipient must obtain
both companion pins, and the product's existing pack/verifier pins, from an
independently reviewed record. Do not obtain trust pins from a supplied
archive or by accepting an SDK already on PATH. No part of the product entry
installs Python, downloads dependencies, edits global host configuration, or
opens an SDK session while preparing files. The compile environment is
Windows x64 CPython 3.11; only the pinned SDK inputs are staged at build time.

## Prepare a confirmed result

From ordinary Windows and the existing offline installation, use
`register-and-prepare` with an already-retained current result and a private,
empty, eligible new sibling directory. This is the ordinary installed 140
registration, not a shortcut for it. The companion prechecks the verified
installed tree and fixed assets, then starts the real interactive confirmation.
Select the project, directory and current version only. The product uses the
original registration privately, without asking you to copy a selector or
digest. A good result returns `PRIVATE_READ_COMPANION_PREPARED`.

```powershell
py -3 -I -B -S "$Companion" register-and-prepare --installer "$TrustedInstaller" --product-archive "$FixedProductZip" --product-workspace "$InstalledProductParent" --assets "$CompanionAssets" --assets-sha256 "$TrustedCompanionAssetsPin" --selection "$EmptyPrivateSibling" --project-directory "$SelectedProject" --project-id "$ProjectId" --current ORIGINAL --confirm-prepare
```

Do not retry automatically if receipt or write state is unknown, do not replace
an existing registration or companion asset, and do not repair the folder's ACL
for this operation. An earlier verified product registration can also be
prepared via `prepare` when a trusted caller already holds its independent
private pin programmatically; the tool does not obtain that pin by trusting an
existing selection file alone.

## Consume separately

A trusted local caller with the selected occurrence's private pin can invoke
`serve` with the same externally verified asset/product inputs. It reverifies
the exact whole private payload, existing registration and its owner/DACL before
starting the unchanged 140 stdio adapter. It does not write any project, asset,
or config, and provides no arbitrary shell command. The independent operation
does **not** grant permission because a digest matches. A detached caller
still needs a trusted programmatic pin/locator handoff; configuring a real
host, persisting machine-wide pins, or making ordinary Chat connect is not
part of 141. Do not paste the descriptor or its values into a chat or log.
