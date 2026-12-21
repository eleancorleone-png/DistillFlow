"""Offline receipt consistency only. No network, credentials or replay."""
import hashlib
import json
from pathlib import Path

lines = Path(__file__).with_name("receipts.log").read_text(encoding="utf-8").splitlines()
writer, reader = [json.loads(line.split(" ", 1)[1]) for line in lines if "Z {" in line]
commit = "278803aef4be77a221f6a80d2f6b910bf84d498f"
seed = ["eleancorleone-png/DistillFlow", "50703194272", commit]
occurrence = hashlib.sha256((json.dumps(seed, separators=(",", ":")) + "\n").encode()).hexdigest()[:32]
expected = dict(occurrence=occurrence, bytes=1829, checksum="MATCH", terminal="CLEAN",
                http=200, retries=0, sse="AES256",
                sha256="687a0b27b069ff89fc651ae974d64100dd9dc8d332fa886d09218d7694fc304c",
                version_hash="46e3ecd0aa0a47a372784ba9f033bedb381eb936749abf710c95dbc0dbc751ae")
for role, row in (("Writer", writer), ("Reader", reader)):
    if row["role"] != role or not expected.items() <= row.items():
        raise ValueError(role)
if writer["request_id"] == reader["request_id"] or writer["etag"] != reader["etag"]:
    raise ValueError("request pairing")
denials = [line.split()[1] for line in lines if "403 AccessDenied" in line]
if denials != ["writer-version-read", "reader-unversioned", "reader-conditional-create"]:
    raise ValueError("session denials")
print("Consistent public receipts for", occurrence)
