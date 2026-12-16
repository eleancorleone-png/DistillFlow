#!/bin/sh
set -eu
"${ZIG:-zig}" rc repair.rc repair.res
"${ZIG:-zig}" cc -target x86_64-windows-gnu -std=c11 -Wall -Wextra -Werror -Os -s repair.c repair.res -o DistillFlow-R51-Directory-Repair.exe -lbcrypt -ladvapi32 -lshell32 -lnetapi32
