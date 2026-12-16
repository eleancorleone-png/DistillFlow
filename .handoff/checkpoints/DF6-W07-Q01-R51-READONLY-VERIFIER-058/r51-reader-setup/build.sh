#!/bin/sh
set -eu
"${ZIG:-zig}" rc setup.rc setup.res
"${ZIG:-zig}" cc -target x86_64-windows-gnu -std=c11 -Wall -Wextra -Werror -Os -s setup.c setup.res -o DistillFlow-R51-Review-Setup.exe -lbcrypt -ladvapi32 -lshell32 -lnetapi32 -luser32
