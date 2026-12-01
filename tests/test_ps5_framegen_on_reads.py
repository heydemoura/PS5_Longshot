"""framegen_on only reads: the console's memory step and the release of frame generation's images are a step of their own,
once a game's present.

The display thread asks framegen_on too (present_image's frame slots). With the release inside it, turning the Frame
generation row to Off in play made the display thread wait for its own sets to be free, the presenting thread waited
beside it, and the picture stopped for good (PS5 Pro, 2026-12-01: both threads sampled in framegen_on's
condition_variable::wait). Source check, no game and no compiler.

python -I -B tests/test_ps5_framegen_on_reads.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    framegen = (ROOT / "gpu" / "vk" / "vk_framegen.cpp").read_text(encoding="utf-8")
    replay = (ROOT / "gpu" / "vk" / "vk_replay.cpp").read_text(encoding="utf-8")
    header = (ROOT / "gpu" / "vk" / "vk_framegen.h").read_text(encoding="utf-8")
    on = framegen[framegen.index("bool framegen_on() {"):framegen.index("void framegen_memory_tick() {")]
    tick = framegen[framegen.index("void framegen_memory_tick() {"):]
    tick = tick[:tick.index("\n}\n")]
    checks = [
        ("release_when_off" not in on and "memory_level_tick" not in on and ".wait(" not in on,
         "framegen_on waits or releases: the display thread, which asks it, would wait for itself"),
        ("memory_level_tick();" in tick and "release_when_off();" in tick, "the memory step or the release is gone"),
        ("void framegen_memory_tick();" in header, "vk_framegen.h does not declare framegen_memory_tick"),
        (replay.count("framegen_memory_tick();") == 1, "framegen_memory_tick is not called exactly once"),
        (replay.index("framegen_memory_tick();") < replay.index("const bool fg_after = !preview && framegen_on()"),
         "the step is not before the present asks framegen_on"),
        (replay.index("void do_present(") < replay.index("framegen_memory_tick();"), "the step is not in the game's present"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: framegen_on only reads; the memory step and the release are once a game's present")


if __name__ == "__main__":
    main()
