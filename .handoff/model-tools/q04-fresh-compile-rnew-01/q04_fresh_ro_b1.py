"""Q04-FRESH-RO-B1. Compare byte inventory only; never authorizes or dispatches.
Pins are external inputs from a separate authenticated channel, never from
the archive being tested. No such channel is established by this module.
The pin index binds 13 R3 fields + manifest + host_boot + role enrollment.
"""
from hashlib import sha256
from re import fullmatch

SLOTS = ("registrar.enroll", "I.grant", "K.ready", "W.arm", "I.consume",
         "E.effect", "E.terminal", "K.seal", "W.observe", "W.cleanup", "authority.tip")


def check(binding, pins, originals):
    """pins[slot]=(binding, sha256, size); originals[slot]=immutable bytes.
    Never accepts jurisdiction, timing, signature or event order from a digest.
    """
    def stop(code, slot=None):
        return dict(status="HOLD", reason=code, slot=slot, qualified=False,
                    dispatch=False, retry=False, provenance="unverified")
    def digest(s):
        return type(s) is str and fullmatch("[a-f0-9]{64}", s) and s != "0"*64
    if not digest(binding) or type(pins) is not dict or type(originals) is not dict:
        return stop("need_independent_pins_and_bytes")
    for data in (pins, originals):
        if any(type(k) is not str or k not in SLOTS for k in data):
            return stop("unexpected_slot")
    seen = set()
    for slot in SLOTS:
        row = pins.get(slot)
        if type(row) is not tuple or len(row) != 3:
            return stop("pin_absent_or_malformed", slot)
        b, h, n = row
        if not digest(b) or b != binding or not digest(h) or type(n) is not int or n <= 0:
            return stop("binding_or_pin", slot)
        if h in seen:
            return stop("reused_receipt", slot)
        seen.add(h)
        raw = originals.get(slot)
        if type(raw) is not bytes or len(raw) != n or sha256(raw).hexdigest() != h:
            return stop("original_unavailable_or_mismatch", slot)
    return stop("bytes_match_only")

# Synthetic inventory, no external trust or native claims.
def selftest():
    b = "1"*64
    raw = {k:("synthetic:"+k).encode() for k in SLOTS}
    pins = {k:(b,sha256(v).hexdigest(),len(v)) for k,v in raw.items()}
    def expect(why, p=pins, r=raw):
        v = check(b,p,r)
        assert v["reason"]==why and v["status"]=="HOLD" and not any(v[k] for k in ("qualified","dispatch","retry"))
    expect("bytes_match_only")
    expect("need_independent_pins_and_bytes",None)
    expect("unexpected_slot",r=dict(raw,other=b"x"))
    for k in SLOTS:
        expect("pin_absent_or_malformed",{s:v for s,v in pins.items() if s!=k})
        expect("binding_or_pin",{**pins,k:("2"*64,*pins[k][1:])})
        expect("binding_or_pin",{**pins,k:(b,pins[k][1],True)})
        expect("original_unavailable_or_mismatch",r={s:v for s,v in raw.items() if s!=k})
        expect("original_unavailable_or_mismatch",r={**raw,k:b"X"+raw[k][1:]})
        expect("original_unavailable_or_mismatch",r={**raw,k:"verified"})
    expect("reused_receipt",{**pins,SLOTS[1]:pins[SLOTS[0]]},{**raw,SLOTS[1]:raw[SLOTS[0]]})
    print("synthetic byte inventory checks:",4+6*len(SLOTS))
if __name__=="__main__":
    selftest()
