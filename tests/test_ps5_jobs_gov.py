"""The console's background workers by the free memory (gpu/vk/jobs_gov.h, vk_jobs.cpp).

Two workers, fixed, left the processor idle while a new area's pipelines were built; four whatever the memory left ran the
title out of memory. The rule is compiled here alone.

python -I -B tests/test_ps5_jobs_gov.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "jobs_gov.h"
using namespace mkwvk::jobs_gov;
constexpr unsigned long long M = 1ull << 20, L = 1024 * M;
static_assert(kMost == 4);
static_assert(next(2, 5000 * M, L) == 4 && next(4, 5000 * M, L) == 4, "memory to spare: four");
static_assert(next(4, 2047 * M, L) == 2 && next(2, 2048 * M, L) == 2, "under two lines: two, and not up again at the line itself");
static_assert(next(2, 2303 * M, L) == 2 && next(2, 2304 * M, L) == 4, "up to four a quarter of a line over");
static_assert(next(4, 1023 * M, L) == 1 && next(2, 1023 * M, L) == 1, "under the reserve: one");
static_assert(next(1, 1279 * M, L) == 1 && next(1, 1280 * M, L) == 2, "from one, two only a quarter of a line over");
static_assert(next(1, 9000 * M, L) == 2, "one step at a time on the way up");
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "gov.cpp"
        src.write_text(FIXTURE, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)], check=True)
    jobs = (ROOT / "gpu" / "vk" / "vk_jobs.cpp").read_text(encoding="utf-8")
    checks = [
        ("running < allowed_now()" in jobs, "the workers do not ask how many may run"),
        ('governed = !getenv("RX_VK_JOB_WORKERS")' in jobs, "RX_VK_JOB_WORKERS no longer fixes the number"),
        ("if (!queue.empty()) work_cv.notify_one();" in jobs, "a worker held back is not woken when a job ends"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's background workers: four with memory to spare, two with less, one under the reserve")


if __name__ == "__main__":
    main()
