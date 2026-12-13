"""Read-only Sigstore Rekor v1 checkpoint screening; not a Q04 gate."""
import base64
import hashlib
import json
import subprocess
from pathlib import Path
ROOT=Path(".")
def sha(x): return hashlib.sha256(x).hexdigest()
def main():
    log=(ROOT/"public-log.json").read_bytes()
    public_root=(ROOT/"official-key.json").read_bytes()
    data=json.loads(log); root=json.loads(public_root)
    key=next(x for x in root["tlogs"] if x["baseUrl"]=="https://rekor.sigstore.dev")
    der=base64.b64decode(key["publicKey"]["rawBytes"],validate=True)
    key_id=base64.b64decode(key["logId"]["keyId"],validate=True)
    assert bytes.fromhex(sha(der)) == key_id
    head=data["signedTreeHead"]
    note, delimiter, sigline = head.partition("\n\n")
    origin, size, b64root = note.split("\n")
    assert delimiter and origin == "rekor.sigstore.dev - "+str(data["treeID"])
    assert int(size)==data["treeSize"] and int(size)>0
    assert base64.b64decode(b64root,validate=True).hex()==data["rootHash"]
    prefix,publisher,signature = sigline.strip().split(" ")
    assert prefix=="—" and publisher=="rekor.sigstore.dev"
    wire=base64.b64decode(signature,validate=True)
    assert wire[:4]==key_id[:4]
    (ROOT/"log-key.der").write_bytes(der)
    (ROOT/"sig.der").write_bytes(wire[4:])
    def verify(msg):
        (ROOT/"verify-msg.bin").write_bytes(msg)
        cmd=["openssl","dgst","-sha256","-keyform","DER","-verify","log-key.der","-signature","sig.der","verify-msg.bin"]
        r=subprocess.run(cmd,capture_output=True)
        return r.returncode==0 and r.stdout.strip()==b"Verified OK"
    msg=(note+"\n").encode()
    assert verify(msg)
    assert not verify(msg.replace((size+"\n").encode(),(str(int(size)+1)+"\n").encode(),1))
    inactive=data.get("inactiveShards",[])
    assert inactive and all(item["treeID"]!=data["treeID"] for item in inactive)
    print(json.dumps({
        "task":"MITA-EXTERNAL-HEAD-REKOR-R1","http_method":"GET",
        "transport":(ROOT/"transport.txt").read_text().strip(),
        "tree_id":data["treeID"],"tree_size":data["treeSize"],
        "merkle_root":data["rootHash"],"response_sha256":sha(log),
        "signed_checkpoint_sha256":sha(msg),"official_root_bytes_sha256":sha(public_root),
        "log_key_spki_sha256":sha(der),"signature_verified":True,
        "mutated_size_with_same_signature_rejected":True,
        "inactive_shards_separated":True,
        "key_source":"pinned blob from sigstore/root-signing; no TUF bootstrap performed",
        "independent_witness_verified":False,"fresh_current_w07_state_verified":False,
        "q04_private_original_custody_verified":False,
        "control_and_recovery_verified":False,"formal_acceptance":False,
    },indent=2,sort_keys=True))
if __name__=="__main__": main()
