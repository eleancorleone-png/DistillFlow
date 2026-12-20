#!/bin/bash
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test "${RUNNER_ENVIRONMENT:-}" = github-hosted
test "${GITHUB_REPOSITORY:-}" = eleancorleone-png/DistillFlow
test "${GITHUB_REF:-}" = refs/heads/work/w11-ubuntu-ordinary-occurrence-142
test "$(uname -s)" = Linux
[[ $# = 1 && -f $1 && ! -L $1 ]]
core=$(realpath -- "$1")
base=$(cd -- "$(dirname -- "$0")" && pwd)
printf '%s  %s\n' ce1379a3092fdd45ce18a1da3d335a4fe53f3a9105f3c76742e604df88f8251c "$core" | sha256sum -c --status
phase=ADMISSION
root=
finish() {
  local rc=$?
  trap - EXIT
  if [[ -n $root ]]; then
    if [[ $root =~ ^/tmp/dfw11\.[[:alnum:]]{8}$ ]] &&
       sudo -n rm -rf -- "$root" && [[ ! -e $root && ! -L $root ]]; then
      echo DF142_CLEANUP=PASS
    else
      echo DF142_CLEANUP=HOLD >&2
      rc=2
    fi
  fi
  if (( rc == 0 )) && [[ $phase = COMPLETE ]]; then
    echo 'DF142_PRIMARY {"status":"PASS_SYNTHETIC_LINUX_SAME_ADMIN_DOMAIN_ONLY","raw_ingress":true,"ordinary_role_count":3,"producer_write_handle_denied":true,"reader_after_process_exit":true,"provider_response":false,"independent_administrator":false,"formal_acceptance":false}'
  else
    echo "DF142_HOLD:$phase" >&2
    rc=2
  fi
  exit "$rc"
}
trap finish EXIT

test -x /usr/bin/setpriv && test -x /usr/bin/python3
p=$(id -u nobody); o=$(id -u daemon); r=$(id -u bin)
pg=$(id -g nobody); og=$(id -g daemon); rg=$(id -g bin)
[[ $p -gt 0 && $o -gt 0 && $r -gt 0 && $p != "$o" && $p != "$r" && $o != "$r" ]]
[[ $pg -gt 0 && $og -gt 0 && $rg -gt 0 && $pg != "$og" && $pg != "$rg" && $og != "$rg" ]]
phase=DISPOSABLE_SETUP
root=$(sudo -n mktemp -d /tmp/dfw11.XXXXXXXX)
sudo -n chmod 755 "$root"
sudo -n install -m 0444 "$base/occurrence.py" "$root/occurrence.py"
sudo -n install -m 0444 "$core" "$root/pinned_133.py"
sudo -n install -d -o "$o" -g "$pg" -m 2750 "$root/wire"
sudo -n install -d -o "$o" -g "$rg" -m 2750 "$root/seal"
read -r selector binding occurrence < <(/usr/bin/python3 -I -B -S -c 'import secrets; print(secrets.token_hex(16),secrets.token_hex(32),secrets.token_hex(16))')
role() {
  local uid=$1 gid=$2 mode=$3
  sudo -n /usr/bin/setpriv --reuid "$uid" --regid "$gid" --clear-groups --no-new-privs     /usr/bin/python3 -I -B -S "$root/occurrence.py" "$mode" "$root/pinned_133.py" "$root"     "$uid" "$gid" "$p" "$o" "$r" "$selector" "$binding" "$occurrence"
}
phase=UNKNOWN_INGRESS_OR_TERMINAL
role "$o" "$og" observe & obs=$!
for ((i=0;i<100;i++)); do
  sudo -n test -f "$root/wire/ready" && break
  sleep .05
done
if ! sudo -n test -f "$root/wire/ready" || ! role "$p" "$pg" produce; then
  wait "$obs" || true
  exit 2
fi
phase=UNKNOWN_CAPTURE_OR_TERMINAL
wait "$obs"
phase=PRODUCER_DENIAL
role "$p" "$pg" deny
phase=READER_RECHECK
test "$(role "$r" "$rg" read)" = PASS_SYNTHETIC_LINUX_SAME_ADMIN_DOMAIN_ONLY
phase=COMPLETE
