#!/bin/sh
set -eu
ZIG="${ZIG:-zig}"
export ZIG_GLOBAL_CACHE_DIR="${ZIG_GLOBAL_CACHE_DIR:-$PWD/.zig-global}"
export ZIG_LOCAL_CACHE_DIR="${ZIG_LOCAL_CACHE_DIR:-$PWD/.zig-local}"
"$ZIG" rc verifier.rc verifier.res
build() {
 "$ZIG" cc -target x86_64-windows-gnu -std=c11 -Wall -Wextra -Werror -Os -s "-DPROFILE_R51=$1" verify.c verifier.res -o "$2" -lbcrypt -ladvapi32 -lshell32 -luser32
}
build 0 DistillFlow-Q01-Review.exe
build 1 DistillFlow-R51-Review.exe
