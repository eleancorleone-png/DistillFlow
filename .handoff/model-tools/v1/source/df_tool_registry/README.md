# DistillFlow model tool discovery
```
python -I -B discover_tools.py --registry /absolute/path/to/catalog --capability artifact
python -I -B discover_tools.py --registry /absolute/path/to/catalog --capability progress --include-candidates
```
Each query reads current *.tool.json files and verifies the listed package SHA-256. To register a tool, place its frozen ZIP and one manifest (see catalog examples) into the known private catalog; stage elsewhere and atomically replace the manifest when updating. For removals, remove the manifest. Use one active descriptor per ID: duplicates result in CONFLICT instead of auto-upgrading. No background process is needed. The model sees added or removed entries the next time it queries. This does not automatically discover unregistered tools, sync GitHub, or install anything.

Keep catalog under trusted project custody; a package hash matches the descriptor, not provenance. Do not run against mixed-trust or concurrently modified directories other than atomic manifest publication. A verified package is retrievable, not proof that the tool can run in the current environment; verify runtime and authority separately. The reader does not execute, install or authorize any tools. CLI exit 0 means JSON delivered; inspect status per result. Candidate entries do not represent DistillFlow V1 or completed integrations.
