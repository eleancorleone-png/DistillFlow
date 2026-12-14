#!/bin/sh
set -eu
cd "$(dirname "$0")"
cc -pthread -std=c11 -pedantic -Werror -Wall -Wextra -Itestonly -Ipinned server_lifecycle.c testonly/check.c -o testonly/check
for i in $(seq 0 20); do ./testonly/check "$i"; done
echo 21/21-synthetic-serial-fresh-process-including-foreign-TLS
sha256sum server_lifecycle.c pinned/* testonly/check.c testonly/windows.h
