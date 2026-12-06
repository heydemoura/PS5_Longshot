"""The console's heap serves its large blocks from arenas of their own, from the start (host/ps5/win32_ps5.c).

An arena gives a segment back only when nothing is left in it: the small blocks that stay held the room of the large
ones freed beside them (the shader modules let go at the start of play, a loaded area's buffers).

python -I -B tests/test_ps5_heap_large.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    host = (ROOT / "host" / "ps5" / "win32_ps5.c").read_text(encoding="utf-8")
    at = host.find("void hos_ps5_cpu_meter(void) {")
    body = host[at:host.find("\n}\n", at)] if at >= 0 else ""
    checks = [
        ("const int large_kb = large ? atoi(large) : 64;" in body, "the large blocks' arenas are not on unless asked"),
        ("ps5_heap_large_from((size_t)large_kb << 10);" in body, "the heap is not told the size"),
        (0 <= body.find("ps5_heap_large_from(") < body.find('getenv("HOS_PS5_CPU")'), "the meter's switch decides it"),
        ("#ifdef PS5_HEAP_LARGE" in body, "an SDK without it does not build"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's heap serves blocks of 64 KiB or more from arenas of their own")


if __name__ == "__main__":
    main()
