"""The console's "When memory runs short" row: the textures first, or frame generation first (gpu/vk/mem_first.h).

Both rules go by a line of free memory. With the textures first (as it was) both use the reserve; with frame generation
first its line is twice the reserve and the textures' half of it, so the frames step down while the textures are whole.

python -I -B tests/test_ps5_mem_first.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "mem_first.h"
#include "tex_press.h"
#include "fg_by.h"
using namespace mkwvk;
constexpr unsigned long long M = 1ull << 20, R = 1024 * M;
constexpr unsigned cap(int first, unsigned long long room) { return tex_press::cap(room, mem_first::tex_line(first, R)); }
constexpr int level(int first, int now, unsigned long long room) { return fg_by::level_next(now, room, mem_first::fg_line(first, R)); }
// as it was: the textures step down from two reserves, frame generation only under one
static_assert(cap(mem_first::kTextures, 1800 * M) == 512 && level(mem_first::kTextures, 0, 1800 * M) == 0);
static_assert(cap(mem_first::kTextures, 1200 * M) == 256 && level(mem_first::kTextures, 0, 1200 * M) == 0);
static_assert(cap(mem_first::kTextures, 900 * M) == 128 && level(mem_first::kTextures, 0, 900 * M) == 1);
static_assert(level(mem_first::kTextures, 1, 400 * M) == 2);
// frame generation first: it steps down under two reserves and goes off under one, the textures whole until one
static_assert(cap(mem_first::kFramegen, 1800 * M) == 0 && level(mem_first::kFramegen, 0, 1800 * M) == 1);
static_assert(cap(mem_first::kFramegen, 1200 * M) == 0 && level(mem_first::kFramegen, 1, 1200 * M) == 1);
static_assert(cap(mem_first::kFramegen, 900 * M) == 512 && level(mem_first::kFramegen, 1, 900 * M) == 2);
static_assert(cap(mem_first::kFramegen, 700 * M) == 256 && cap(mem_first::kFramegen, 400 * M) == 128);
// with memory to spare neither gives way, whichever is first
static_assert(cap(mem_first::kTextures, 5000 * M) == 0 && level(mem_first::kTextures, 0, 5000 * M) == 0);
static_assert(cap(mem_first::kFramegen, 5000 * M) == 0 && level(mem_first::kFramegen, 0, 5000 * M) == 0);
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "first.cpp"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)], check=True)
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    gpu_rows = (ROOT / "gpu" / "vk" / "menu" / "gpu.cpp").read_text(encoding="utf-8")   # (the section's module, upstream v3.1.0)
    tex = (ROOT / "gpu" / "vk" / "vk_texture.cpp").read_text(encoding="utf-8")
    fg = (ROOT / "gpu" / "vk" / "vk_framegen.cpp").read_text(encoding="utf-8")
    i18n = (ROOT / "gpu" / "vk" / "menu_i18n.h").read_text(encoding="utf-8")
    checks = [
        ('.key = "when_memory_runs_short"' in gpu_rows and '.value = &opts.memory_first' in gpu_rows
         and 'tx_memory_first(v)' in gpu_rows, "no row for it on the Graphics tab"),
        ("mem_first::tex_line(opts.memory_first, reserve)" in tex, "the textures' line does not follow the row"),
        ("mem_first::fg_line(opts.memory_first, reserve)" in fg, "frame generation's line does not follow the row"),
        ('{"When memory runs short", "Quando a memória apertar"}' in i18n, "the row has no pt-BR name"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's When memory runs short row: the textures first as it was, or frame generation first")


if __name__ == "__main__":
    main()
