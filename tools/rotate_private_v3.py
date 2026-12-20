"""Offline build step after independent approval of a new product and adapter."""
import hashlib, re, sys
from pathlib import Path
def check(ok):
    if not ok: raise ValueError("PIN_HOLD")
def rotate(root,stage,product,candidate,product_pin,adapter_pin,core_pin):
    # root = reviewed candidate tools. All pins must come from independent evidence.
    check(stage.is_absolute() and not stage.exists() and re.fullmatch("[0-9a-f]{40}",candidate))
    check(all(re.fullmatch("[0-9a-f]{64}",x) for x in (product_pin,adapter_pin,core_pin)))
    digest=lambda data:hashlib.sha256(data).hexdigest()
    check(digest(product.read_bytes())==product_pin)
    source=(root/"private_entry_v3.py").read_bytes()
    core=(root/"private_protocol_v3.py").read_bytes()
    check(digest(core)==core_pin)
    # Existing freeze checks the fixed host base bytes, label, launcher and precise replacements.
    import runpy
    freeze=runpy.run_path(str(root/"freeze_local_registration_host_140.py"))["freeze"]
    host=(root/"local_mcpb_host_preview_128.py").read_bytes()
    adapter=freeze(host,candidate=candidate,label="distillflow-personal-cloud@0.92.0",
        archive_sha256=product_pin,launcher_sha256="6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e")
    check(digest(adapter)==adapter_pin)
    for name,pin in (("S",candidate),("P",product_pin),("F",adapter_pin),("PROTOCOL",core_pin)):
        pattern=rb'(?m)^'+name.encode()+rb' = "([a-f0-9]+)"$'
        old,=re.findall(pattern,source)
        check(old!=pin.encode())
        source=re.sub(pattern,name.encode()+b' = "'+pin.encode()+b'"',source)
    stage.mkdir()
    for name in ("build_private_read_companion_141.py","freeze_local_registration_host_140.py",
                 "bundle_installer.py","local_mcpb_host_preview_128.py","local_mcp_preview_126_windows.lock",
                 "mcpb_manifest_128.json"):
        with (stage/name).open("xb") as f: f.write((root/name).read_bytes())
    for name,body in (("private_read_companion_141.py",source),("local_preview_mcp_protocol.py",core)):
        with (stage/name).open("xb") as f: f.write(body)
    # Run the unchanged builder in this isolated directory with the locked SDK/schema.
    # A separate reviewer must pin the resulting entry and archive before hosted dispatch.
