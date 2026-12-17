#!/usr/bin/env bash
# CI-only installed consumer witness; not a shipped bootstrap or authenticator.
set -euo pipefail
die() { printf '%s\n' "$1" >&2; exit 3; }
[[ $# -eq 7 || ( $# -eq 8 && ${8:-} == --check-embedded-negatives ) ]] || die FIXTURE_ARGUMENTS
kit=$1; outer=$2; inner=$3; helper=$4; scratch=$5; python=$6; source=$7
embedded_negative_mode=${8:-}
[[ $EUID != 0 && $(uname -s) == Linux ]] || die EXPECTED_LINUX_NONROOT
[[ $kit == /* && -f $kit && ! -L $kit && $scratch == /* && -d $scratch &&
  ! -L $scratch && $python == /* && -x $python ]] || die EXPECTED_PRIVATE_ABSOLUTE_FIXTURES
for pin in "$outer" "$inner" "$helper"; do [[ $pin =~ ^[a-f0-9]{64}$ ]] || die BAD_FIXED_PIN; done
[[ $source =~ ^[a-f0-9]{40}$ ]] || die BAD_FIXED_SOURCE
SHA=$(command -v sha256sum); ZIP=$(command -v unzip); MKDIR=$(command -v mkdir)
CP=$(command -v cp); RM=$(command -v rm); MKTEMP=$(command -v mktemp); ENV_EXE=$(command -v env)
[[ $SHA == /* && $ZIP == /* && $ENV_EXE == /* ]] || die HOST_TOOLS_UNAVAILABLE
base=$("$MKTEMP" -d "$scratch/fixture-outer-install-011.XXXXXXXX") || die PRIVATE_SCRATCH
trap '"$RM" -rf -- "$base"' EXIT
probe=$base
while [[ $probe != / ]]; do
  [[ ! -e $probe/.git && ! -L $probe/.git ]] || die EXPECTED_OUTSIDE_CHECKOUT
  probe=${probe%/*}; [[ -n $probe ]] || probe=/
done
cd "$base"
"$MKDIR" "$base/profile" "$base/temp" "$base/no-search"
unset PYTHONPATH PYTHONHOME
export PATH="$base/no-search"; hash -r
if command -v git >/dev/null 2>&1; then die GIT_MUST_NOT_BE_ON_CONSUMER_PATH; fi

native_sha() {
  local out
  out=$("$SHA" < "$1") || return 3
  printf '%s\n' "${out%% *}"
}

extract_verified() {
  local archive=$1 pin=$2 output=$3 hash list name count=0
  local -A names=()
  hash=$(native_sha "$archive") || return 3
  [[ $hash == "$pin" ]] || return 2
  # Nothing in ZIP (including directory metadata) is parsed above this gate.
  list=$("$ZIP" -Z1 "$archive") || return 3
  while IFS= read -r name; do
    case "$name" in INSTALL.md|bundle_installer.py|distillflow-product.zip|kit-manifest.json) ;;
      *) return 3 ;;
    esac
    [[ -z ${names[$name]:-} ]] || return 3
    names[$name]=1
    count=$((count+1))
  done <<< "$list"
  [[ $count == 4 && ! -e $output ]] || return 3
  "$MKDIR" "$output" || return 3
  "$ZIP" -qq "$archive" -d "$output" || return 3
  for name in "${!names[@]}"; do [[ -f $output/$name && ! -L $output/$name ]] || return 3; done
}

wrong="0${outer:1}"; [[ $wrong != "$outer" ]] || wrong="1${outer:1}"
rc=0; extract_verified "$kit" "$wrong" "$base/wrong-pin-extracted" || rc=$?
[[ $rc == 2 && ! -e $base/wrong-pin-extracted && ! -e $base/workspace ]] ||
  die WRONG_OUTER_PIN_NOT_REJECTED_BEFORE_EXTRACT
"$CP" -- "$kit" "$base/changed.zip"
printf '\0' >> "$base/changed.zip"
rc=0; extract_verified "$base/changed.zip" "$outer" "$base/changed-extracted" || rc=$?
[[ $rc == 2 && ! -e $base/changed-extracted && ! -e $base/workspace ]] ||
  die CHANGED_OUTER_NOT_REJECTED_BEFORE_EXTRACT

image=$base/extracted
extract_verified "$kit" "$outer" "$image" || die EXTERNAL_OUTER_PIN_INCORRECT
verify_embedded_pins() {
  [[ $(native_sha "$image/distillflow-product.zip") == "$1" &&
     $(native_sha "$image/bundle_installer.py") == "$2" ]]
}
if [[ $embedded_negative_mode == --check-embedded-negatives ]]; then
  wrong_inner="0${inner:1}"; [[ $wrong_inner != "$inner" ]] || wrong_inner="1${inner:1}"
  wrong_helper="0${helper:1}"; [[ $wrong_helper != "$helper" ]] || wrong_helper="1${helper:1}"
  if verify_embedded_pins "$wrong_inner" "$helper"; then die WRONG_INNER_PIN_PASSED_NATIVE_GATE; fi
  if verify_embedded_pins "$inner" "$wrong_helper"; then die WRONG_INSTALLER_PIN_PASSED_NATIVE_GATE; fi
  [[ ! -e $base/workspace ]] || die WRONG_EMBEDDED_PIN_CHANGED_WORKSPACE
  printf 'wrong_inner_or_installer_pin_blocked_at_native_gate=true\n'
fi
verify_embedded_pins "$inner" "$helper" || die EMBEDDED_ASSET_PIN_MISMATCH
# First Python execution in this consumer follows independent native SHA checks.
py() {
  "$ENV_EXE" -i HOME="$base/profile" TMPDIR="$base/temp" PATH="$base/no-search" LC_ALL=C     "$python" -I -B -S "$@"
}
label=$(py - "$image" "$source" "$inner" "$helper" <<'PY'
import hashlib, json, pathlib, re, sys
root, source, inner, installer = pathlib.Path(sys.argv[1]), *sys.argv[2:]
m = json.loads((root / "kit-manifest.json").read_bytes())
assert m["schema"] == "DF-PERSONAL-CLOUD-INSTALL-KIT/1" and m["candidate_commit"] == source
assert m["inner_sha256"] == inner
assert set(m["members"]) == {"INSTALL.md", "bundle_installer.py", "distillflow-product.zip"}
for name, pin in m["members"].items():
    raw = (root / name).read_bytes()
    assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"]
assert m["members"]["bundle_installer.py"]["sha256"] == installer
assert m["members"]["distillflow-product.zip"]["sha256"] == inner
assert re.fullmatch(r"distillflow-personal-cloud@[0-9]+\.[0-9]+\.[0-9]+", m["package_label"])
print(m["package_label"])
PY
) || die OUTER_MANIFEST_MISMATCH

installer=$image/bundle_installer.py; product=$image/distillflow-product.zip; workspace=$base/workspace
py "$installer" verify "$product" --sha256 "$inner" > "$base/verify.json" || die SHIPPED_VERIFY_FAILED
"$MKDIR" "$workspace"
py "$installer" init-workspace "$workspace" > "$base/init.json" || die SHIPPED_INIT_FAILED
py "$installer" install "$product" --sha256 "$inner" --workspace "$workspace" > "$base/install.json" ||
  die SHIPPED_INSTALL_FAILED
target=$workspace/$label; [[ -d $target ]] || die INSTALLED_LOCATION_MISSING
py "$target/preview/launch.py" doctor > "$base/doctor.json" || die INSTALLED_DOCTOR_FAILED
printf '%s' 'fixture-do-not-overwrite' > "$target/.fixture-no-replace"
rc=0
py "$installer" install "$product" --sha256 "$inner" --workspace "$workspace" > "$base/reinstall.out"   2> "$base/reinstall.err" || rc=$?
[[ $rc == 2 ]] || die SAME_VERSION_OVERWRITE_NOT_REJECTED
py - "$base" "$target" "$label" "$source" "$outer" "$inner" "$helper" <<'PY'
import json, pathlib, sys
root, target = map(pathlib.Path, sys.argv[1:3])
label, source, outer, inner, helper = sys.argv[3:]
def read(name):
    return json.loads((root / name).read_bytes())
assert read("verify.json")["status"] == "VERIFIED_NOT_INSTALLED"
assert read("init.json")["status"] == "WORKSPACE_READY"
p = read("install.json")
assert p["status"] == "FILES_INSTALLED_NOT_EXECUTED" and p["sha256"] == inner and p["workspace_relative_path"] == label
assert read("doctor.json") == {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}
assert read("reinstall.err")["status"] == "HOLD" and "not overwritten" in read("reinstall.err")["reason"]
assert json.loads((target / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == source
assert (target / ".fixture-no-replace").read_bytes() == b"fixture-do-not-overwrite"
assert json.loads((target / "bundle-manifest.json").read_bytes()) == p
print(json.dumps({"status":"INSTALLED_W14_OFFLINE_INSTALL_KIT_PASS",
                  "platform":"linux","linux_nonroot":True,"candidate_commit":source,
                  "outer_sha256":outer,"inner_sha256":inner,"shipped_installer_sha256":helper,
                  "outer_check":"native_sha256sum_before_archive_open_or_python",
                  "wrong_pin_and_altered_zip_blocked_before_extract":True,
                  "ordinary_no_checkout_or_git_path":True,"shipped_installer_used":True,
                  "local_doctor":"INSTALLED_SOURCE_CONSISTENT","same_version_no_overwrite":True,
                  "formal_acceptance":False,"owner_machine":"not_run"},sort_keys=True))
PY
