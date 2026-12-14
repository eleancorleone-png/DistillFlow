set -eu
test "$(uname -s)" = Linux
tmp=$(mktemp -d ./synthetic-XXXXXX)
here=.handoff/model-tools/q04-nc05-held-registration-review-r1
cp .handoff/checkpoints/W07-Q04-ORIGINAL-CNG-AND-CONTROLLER-ABI-20261214/linux-single-thread/windows.h "$tmp/"
: > "$tmp/bcrypt.h"
: > "$tmp/sodium.h"
python3 -B - <<'PY'
from pathlib import Path
from hashlib import sha1
for path,expected in {".handoff/model-tools/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.c":"bea8515c9a1cc6e4ca42744bf36a788993d72f77",".handoff/model-tools/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h":"f227e4b9a897115a9861cc0649e43ff39916e29d",".handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h":"c265463afc5455ac7700edde6f52cbc4d75265f5",".handoff/checkpoints/W07-Q04-ORIGINAL-CNG-AND-CONTROLLER-ABI-20261214/linux-single-thread/windows.h":"c5dab1af64835bbb3de8a770d407a1dc5fd88a21"}.items():
    data=Path(path).read_bytes()
    if sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=expected:
        raise SystemExit('source pin mismatch: '+path)
print('4 of 4 Git source pins verified')
PY
cc -std=c11 -pedantic -UNDEBUG -Wall -Wextra -Werror -DDF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1 -I"$tmp" -I"$here" fixture.c -o "$tmp/held" -lcrypto -l:libsodium.so.23
nm -g --defined-only "$tmp/held" > "$tmp/symbols.txt"
if grep -q 'df_nc05_' "$tmp/symbols.txt"; then exit 1; fi
"$tmp/held"
sha256sum fixture.c fixture_io.h run.sh
