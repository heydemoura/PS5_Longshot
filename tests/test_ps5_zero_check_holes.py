"""The console's zero check of a texture's storage does not read the units that hold no memory (gpu/vk/vk_texture.cpp
upload_all_zero, guest_holes.h unit_seek).

The guest window's memory is given 64 KiB at a time, at a unit's first touch. The check that asks whether a big storage
is all zero read every byte of it, and so made the game's memory of storage nothing had written: 288 MB for the sun's
shadow map at every load.

python -I -B tests/test_ps5_zero_check_holes.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "guest_holes.h"
using namespace guest_holes;
constexpr uint64_t U = 0x10000;
// (units 2, 3 and 6 of the window hold memory; the range starts 0x1234 into unit 1 and is 6 units long: it ends in unit 7)
constexpr bool backed(uint64_t at) { const uint64_t u = at / U; return u == 2 || u == 3 || u == 6; }
constexpr uint64_t B = U + 0x1234, L = 6 * U;
constexpr int64_t seek(uint64_t pos, bool data) { return unit_seek(backed, B, L, U, pos, data); }
static_assert(seek(0, true) == (int64_t)(2 * U - B), "the first data is where unit 2 starts, not where the range does");
static_assert(seek(2 * U - B, false) == (int64_t)(4 * U - B), "units 2 and 3 are one run");
static_assert(seek(4 * U - B, true) == (int64_t)(6 * U - B), "the hole of units 4 and 5 is stepped over");
static_assert(seek(6 * U - B, false) == (int64_t)(7 * U - B), "unit 6 ends where unit 7, a hole, starts");
static_assert(seek(7 * U - B, true) == kNoData, "no data in what is left");
static_assert(seek(0, false) == 0, "the range starts in a hole");
constexpr bool all(uint64_t) { return true; }
constexpr bool none(uint64_t) { return false; }
static_assert(unit_seek(all, B, L, U, 0, true) == 0 && unit_seek(all, B, L, U, 0, false) == (int64_t)L, "all of it data: one extent");
static_assert(unit_seek(none, B, L, U, 0, true) == kNoData, "none of it data: nothing to read");
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "holes.cpp"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)], check=True)
    tex = (ROOT / "gpu" / "vk" / "vk_texture.cpp").read_text(encoding="utf-8")
    at = tex.index("bool upload_all_zero(")
    body = tex[at:tex.index("\nbool upload_inner(", at)]
    host = (ROOT / "host" / "ps5" / "win32_ps5.c").read_text(encoding="utf-8")
    checks = [
        ("#elif defined(__PROSPERO__)" in body and "guest_holes::unit_seek(backed, a, total, 0x10000, pos, data)" in body,
         "the console's check reads every unit of the storage"),
        ("hos_ps5_in_window((uintptr_t)a, (uintptr_t)(a + total))" in body, "a storage outside the window would read as holes"),
        ("if (!holes_used) scan.assign(1, {0, total});" in body, "a check that cannot know reads nothing"),
        ("int hos_ps5_in_window(uintptr_t lo, uintptr_t hi)" in host, "the host does not say what lies in the window"),
        ("#define UNIT 0x10000ULL" in host, "the window's unit is not the 64 KiB the check steps by"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's zero check reads only the units of a storage that hold memory")


if __name__ == "__main__":
    main()
