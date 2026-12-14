set -eu
cc --version | head -1
sha256sum windows.h q04*/*
cc -std=c11 -UNDEBUG -Wall -Wextra -Werror -pedantic -I. -DDF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1 q04-nc05-native-registration-provider-r1/*.c -o synthetic
nm -g --defined-only synthetic |grep df_nc05
./synthetic
echo 'PASS: 7 offline single-thread fixture scenarios incl repeat rejection; no native evidence'
