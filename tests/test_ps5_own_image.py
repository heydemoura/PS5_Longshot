"""On the console a large image that is not a sampled texture's has memory of its own from the start (gpu/vk/own_image.h).

The rule is compiled and checked with static_asserts: a render target of the default size and up gets its own while
memory is plenty, a sampled texture only once memory is short, a small image never, and 0 leaves only the short-memory
rule. Then the source: create_image goes by the rule, the default is the header's, and the switch can turn it off.

python -I -B tests/test_ps5_own_image.py [--cxx c++]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = ["--cxx", "{cxx}"]

CHECK = r"""
#include "own_image.h"
using namespace mkwvk::own_image;
constexpr unsigned long long K = 1ull << 10, D = pixels_from(kDefaultKpx);
static_assert(kDefaultKpx == 256 && D == 256 * K);
// memory plenty: a render target of the size and up has its own, a smaller one stays in the blocks
static_assert(wanted(1280 * 720, false, false, D));
static_assert(wanted(256 * K, false, false, D));
static_assert(!wanted(256 * K - 1, false, false, D));
// a sampled texture stays in the blocks while memory is plenty, whatever its size
static_assert(!wanted(4096 * 4096, true, false, D));
// memory short: any image of kShortPixels and up, a texture too; a smaller one still not
static_assert(wanted(4096 * 4096, true, true, D));
static_assert(wanted(kShortPixels, true, true, D));
static_assert(!wanted(kShortPixels - 1, true, true, D) && !wanted(kShortPixels - 1, false, true, D));
// the switch: 0 (or less) leaves the short-memory rule alone, another size is that size
static_assert(pixels_from(0) == 0 && pixels_from(-1) == 0 && pixels_from(1024) == 1024 * K);
static_assert(!wanted(3840 * 2160, false, false, pixels_from(0)));
static_assert(wanted(3840 * 2160, false, true, pixels_from(0)));
static_assert(!wanted(512 * K, false, false, pixels_from(1024)) && wanted(1024 * K, false, false, pixels_from(1024)));
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="c++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="ps5-own-image-") as tmp:
        src = Path(tmp) / "check.cpp"
        src.write_text(CHECK, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)],
                       check=True)
    vma = (ROOT / "gpu" / "vk" / "vk_vma.cpp").read_text(encoding="utf-8")
    make = vma[vma.index("bool create_image(const VkImageCreateInfo& ci"):]
    make = make[:make.index("\n}\n")]
    ps5 = make[make.index("#ifdef __PROSPERO__"):make.index("#endif")]
    switches = (ROOT / "gpu" / "vk" / "switches.def").read_text(encoding="utf-8")
    checks = [
        ("own_image::wanted(pixels, textures, short_now, own_pixels)" in ps5, "create_image does not go by the rule"),
        (': own_image::kDefaultKpx);' in ps5 and 'getenv("RX_VK_OWN_IMAGE_KPX")' in ps5, "the size is not the switch's, the header's by default"),
        ("pixels >= own_image::kShortPixels && hos_ps5_direct_room() < ps5_tex_reserve()" in ps5,
         "memory short is not less free than the textures' reserve, asked only for an image large enough"),
        ("ci.extent.width * ci.extent.height * ci.extent.depth * ci.arrayLayers" in ps5, "the size is not the image's pixels"),
        ("SW(RX_VK_OWN_IMAGE_KPX, kill, int," in switches, "the switch has no row that says how to turn it off"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: on the console a large image that is no sampled texture's has memory of its own from the start")


if __name__ == "__main__":
    main()
