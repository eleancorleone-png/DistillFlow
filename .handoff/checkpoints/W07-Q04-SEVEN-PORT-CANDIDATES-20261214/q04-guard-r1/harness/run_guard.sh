#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
cc -std=c11 -Wall -Wextra -Werror -pedantic -DNC05_OFFLINE_TEST -I. -I../q04-tail-r1 -I../q04-tail-r1/harness -Iharness nc05_guard_r1.c harness/test_guard.c -pthread -l:libsqlite3.so.0 -o "$dir/test_guard"
for i in $(seq 0 19); do "$dir/test_guard" "$i"; done
echo '20/20 isolated owner guard cases; all real callbacks absent'
