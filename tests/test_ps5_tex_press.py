"""The console's textures in steps by the memory left (gpu/vk/tex_press.h, vk_texture.cpp).

One step, 128 texels under the reserve, made the picture plainly low only once memory was already short, and little came back.

python -I -B tests/test_ps5_tex_press.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "tex_press.h"
using namespace mkwvk::tex_press;
constexpr unsigned long long M = 1ull << 20, L = 1024 * M;
static_assert(cap(2048 * M, L) == 0 && cap(9000 * M, L) == 0, "two reserves free: its own size");
static_assert(cap(2047 * M, L) == 512 && cap(1536 * M, L) == 512, "one and a half to two: 512");
static_assert(cap(1535 * M, L) == 256 && cap(1024 * M, L) == 256, "one to one and a half: 256");
static_assert(cap(1023 * M, L) == 128 && cap(512 * M, L) == 128, "under the reserve: 128, as before");
static_assert(cap(511 * M, L) == 32 && cap(0, L) == 32, "under half of it: 32, as before");
static_assert(cap_back(1279 * M, L) == 128 && cap_back(1280 * M, L) == 256, "back to 256 a quarter of a reserve past the line");
static_assert(cap_back(2303 * M, L) == 512 && cap_back(2304 * M, L) == 0, "and to its own size a quarter past two");
static_assert(larger(256, 128) && larger(0, 512) && larger(512, 32), "made again when the cap is above the one it was made under");
static_assert(!larger(128, 128) && !larger(128, 256) && !larger(0, 0) && !larger(512, 0), "not at the same cap, a smaller one, or one never held");
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "press.cpp"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)], check=True)
    tex = (ROOT / "gpu" / "vk" / "vk_texture.cpp").read_text(encoding="utf-8")
    checks = [
        ("ps5_gov_on() ? ps5_gov_cap() : tex_press::cap(room, reserve);" in tex, "a new texture's cap is not the steps' or the governor's"),
        ("x.pressed_cap = (uint16_t)cap;" in tex, "a texture made small does not keep the cap it was made under"),
        ("!tex_press::larger(back, tex->pressed_cap)" in tex, "a texture made small is made again at the same cap, over and over"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's textures: 512, 256, 128 and 32 by the memory left, made again a step at a time")


if __name__ == "__main__":
    main()
