"""The console's memory floor and the renderer's budget, read from the source (game-free).

The floor (host/ps5/win32_ps5.c): a thread watches the free direct memory in all and under HOS_PS5_MEM_FLOOR_MB (192
MiB, 0 turns it off) tells the player and closes the title with exit code 3, before the console runs out. It starts
after longshot_env.txt is read (host/hos_main.c), which may set the floor. The renderer's budget (gpu/vk/vk_vma.cpp)
counts the free direct memory in all, not the largest free piece.

python -I -B tests/test_ps5_memory_floor.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def block(text, signature):
    start = text.index(signature)
    brace = text.index("{", start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def main():
    host = (ROOT / "host/ps5/win32_ps5.c").read_text(encoding="utf-8")
    main_c = (ROOT / "host/hos_main.c").read_text(encoding="utf-8")
    vma = (ROOT / "gpu/vk/vk_vma.cpp").read_text(encoding="utf-8")
    failures = []

    def need(ok, what):
        if not ok:
            failures.append(what)

    floor = block(host, "static uint64_t floor_bytes(void)")
    need('getenv("HOS_PS5_MEM_FLOOR_MB")' in floor and ": 192) << 20" in floor, "the floor is HOS_PS5_MEM_FLOOR_MB, 192 MiB unset")
    watch = block(host, "static void *memory_floor_watch(void *unused)")
    need("direct_room_now(" in watch, "the watch reads the free direct memory in all")
    need(re.search(r"if \(room < floor\) \{", watch) is not None, "the watch acts under the floor")
    acts = watch[watch.index("if (room < floor) {"):]
    need(acts.index("notify_player(") < acts.index("hos_ps5_exit(3)"), "the player is told before the title closes")
    need("hos_ps5_klog_now(" in acts and acts.index("hos_ps5_klog_now(") < acts.index("hos_ps5_exit(3)"),
         "the reason goes straight to klog before the exit (standard error's pipe is outrun by it)")
    start = block(host, "void hos_ps5_memory_floor_start(void)")
    need("if (!floor_bytes())" in start and start.index("if (!floor_bytes())") < start.index("memory_floor_watch"),
         "a floor of 0 starts no watch")
    need(main_c.index("load_longshot_env();") < main_c.index("hos_ps5_memory_floor_start();"),
         "the floor starts after longshot_env.txt is read")
    budget = block(vma, "static uint64_t ps5_render_budget(uint64_t own)")
    need("hos_ps5_direct_room()" in budget and "hos_ps5_direct_free" not in vma, "the budget counts the free memory in all")
    need("hos_ps5_direct_free" not in host, "the largest-piece reading has no caller left and is gone")
    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: the memory floor closes the title under its floor, and the budget counts the free memory in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
