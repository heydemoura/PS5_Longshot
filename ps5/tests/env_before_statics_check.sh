#!/bin/sh
# A switch read at file scope by C++ must already see what a priority constructor set from a file (hos_main.c,
# load_longshot_env_early). Builds the two halves natively and runs them; with -DLATE the loader runs from main, as before.
set -e
d=$(mktemp -d)
cat > "$d/loader.c" <<"C"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
void load(void) {
    FILE *f = fopen(getenv("T_ENV_FILE"), "r");
    char line[128];
    while (f && fgets(line, sizeof line, f)) {
        line[strcspn(line, "\n")] = 0;
        char *eq = strchr(line, 61);
        if (eq) *eq = 0, setenv(line, eq + 1, 1);
    }
    if (f) fclose(f);
}
#ifndef LATE
__attribute__((constructor(101))) static void early(void) { load(); }
#endif
C
cat > "$d/user.cpp" <<"C"
#include <cstdio>
#include <cstdlib>
extern "C" void load(void);
const int kBlock = getenv("RX_T_BLOCK") ? atoi(getenv("RX_T_BLOCK")) : 32;
int main() { load(); printf("%d\n", kBlock); }
C
printf "RX_T_BLOCK=16\n" > "$d/env.txt"
cc -c "$d/loader.c" -o "$d/early.o" && c++ "$d/user.cpp" "$d/early.o" -o "$d/early"
cc -DLATE -c "$d/loader.c" -o "$d/late.o" && c++ "$d/user.cpp" "$d/late.o" -o "$d/late"
e=$(T_ENV_FILE="$d/env.txt" "$d/early"); l=$(T_ENV_FILE="$d/env.txt" "$d/late")
fail=0
[ "$e" = 16 ] && echo "ok   early loader: file-scope switch is 16" || { echo "FAIL early loader: $e"; fail=1; }
[ "$l" = 32 ] && echo "ok   late loader (the old order): file-scope switch stays 32" || { echo "FAIL late loader: $l"; fail=1; }
exit $fail
