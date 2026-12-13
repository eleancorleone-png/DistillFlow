"""In-memory parser controls only. No executable objects or providers are written."""
from pathlib import Path
import runpy
import struct

p = runpy.run_path(str(Path(__file__).with_name("release_inventory.py")))


def deny(fn, name):
    try:
        fn()
    except ValueError as e:
        assert str(e) == name, (str(e), name)
    else:
        raise AssertionError(name)


def projected_symbol(sec=b".text", section=1, aux=0, name=b"df_q04_compile_witness",
                     typ=0x20, klass=2, attrs=0x60000020, machine=0x8664):
    # Synthetic symbol table with a non-provider name and inert dummy section byte.
    a = struct.pack("<HHIIIHH", machine, 1, 0, 61, 1, 0, 0)
    b = struct.pack("<8sIIIIIIHHI", sec, 0, 0, 1, 60, 0, 0, 0, 0, attrs)
    c = struct.pack("<8sIhHBB", b"\0"*4+b"\x04\0\0\0", 0, section, typ, klass, aux)
    return a + b + b"\0" + c + struct.pack("<I", len(name)+5) + name + b"\0"


assert p["coff"](projected_symbol()) == ({"df_q04_compile_witness"}, set())
assert p["coff"](projected_symbol(section=0, typ=0)) == (set(), {"df_q04_compile_witness"})
assert p["coff"](projected_symbol(name=b"unrelated_compiler_marker")) == (set(), set())
deny(lambda: p["coff"](projected_symbol(sec=b".drectve")), "EMBEDDED_LINK_DIRECTIVE")
deny(lambda: p["coff"](projected_symbol(klass=105)), "WEAK_ALIAS_NOT_ALLOWED")
deny(lambda: p["coff"](projected_symbol(name=b"__imp_df_q04_compile_witness")), "INVALID_PROTECTED_SYMBOL_OWNER")
deny(lambda: p["coff"](projected_symbol(attrs=0x60001020)), "NONSTRONG_PROTECTED_FUNCTION")
deny(lambda: p["coff"](projected_symbol(aux=1)), "BAD_COFF_AUX_COUNT")
deny(lambda: p["coff"](projected_symbol(machine=0x14c)), "NONSTANDARD_AMD64_COFF")
deny(lambda: p["json_raw"](b'{"a":1,"a":2}'), "DUPLICATE_JSON_KEY")
assert p["verdict"](Path("invalid-local-gate-probe"), "bad-pin")["reason"] == "MISSING_EXTERNAL_MANIFEST_PIN"
assert all(not p["verdict"](Path("invalid-local-gate-probe"), "bad-pin")[field]
           for field in ("dispatch", "structural_inventory", "provider_authority", "actual_link",
                         "personal_acceptance", "formal_acceptance"))
deny(lambda: p["coff"](projected_symbol(name=b"private_fixture_marker")), "FIXTURE_SYMBOL_NOT_ALLOWED")
deny(lambda: p["coff"](projected_symbol(name=b"__imp_ReadFile", section=0, typ=0),
                       forbid_w_direct_io=True), "DIRECT_W_IO_IMPORT_NOT_ALLOWED")
assert p["coff"](projected_symbol(name=b"__imp_ReadFile", section=0, typ=0)) == (set(), set())
assert set(p["PLAN"]) == {"k-preclaim-joined.obj", "w-effect-r2.obj", "pr44.obj", "real-k-authority.obj",
                         "real-w-lease.obj", "real-pr44-transport.obj"}
assert "df_q04_read33_consume_and_read_r2" in p["PLAN"]["w-effect-r2.obj"][1]
print("Q04_RELEASE_INVENTORY checks=17 synthetic_metadata_only=true fixture_provider_created=false windows_link=false")
