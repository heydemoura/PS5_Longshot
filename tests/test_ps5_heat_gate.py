"""A buffer bind adds to a pool's heat only while the buffer pools' VRAM mirrors are on.

The pool's heat (Pool::heat, vk_memory.cpp) is read only by mirrors_by_heat, which runs only with the mirrors on (the memory
epoch returns before it when mirror_on() is off). On the PS5 the pools have no mirrors (unified memory), so the heat add was
a locked instruction a bind for nothing — the cache line touched and contended across the game's threads for a number no one
reads. gpu_buffer_bind now asks mirror_on() first. A source check: no game, no compiler.

python -I -B tests/test_ps5_heat_gate.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = (ROOT / "gpu" / "vk" / "vk_memory.cpp").read_text(encoding="utf-8")
    # (every heat add in gpu_buffer_bind is behind a mirror_on() test)
    start = source.index("BufferRef gpu_buffer_bind(")
    end = source.index("\n}\n", start)
    bind = source[start:end]
    adds = [i for i in range(len(bind)) if bind.startswith("__atomic_fetch_add(&p->heat", i)]
    if len(adds) != 2:
        raise SystemExit("gpu_buffer_bind: expected two heat adds, found %d" % len(adds))
    for at in adds:
        before = bind[max(0, at - 120):at]
        if "mirrored" not in before and "mirror_on()" not in before:
            raise SystemExit("a heat add in gpu_buffer_bind is not gated on the mirrors being on: ...%r" % before[-80:])
    # (heat is still read only where the mirrors are on: the epoch returns before mirrors_by_heat)
    if "if (!mirror_on()) return;" not in source:
        raise SystemExit("the memory epoch no longer returns before mirrors_by_heat when the mirrors are off")
    print("PASS: a buffer bind's heat add is gated on the buffer pools' VRAM mirrors being on")


if __name__ == "__main__":
    main()
