#!/usr/bin/env python3
"""The driver's buffers made of pieces are said in the title's log: the driver's own words go to a stderr the console
does not keep. The counts are a weak symbol, so a title linked with a driver without them still links and says nothing."""
import pathlib, re, sys

src = (pathlib.Path(__file__).resolve().parent.parent / "host/ps5/win32_ps5.c").read_text()
fails = []
if not re.search(r"extern uint64_t radv_ps5_pieces_stat\[5\] __attribute__\(\(weak\)\);\s+if \(radv_ps5_pieces_stat\) \{", src):
    fails.append("the counts are not a weak symbol read only where the driver has them")
if "driver buffers made of pieces: %llu so far" not in src:
    fails.append("the line is not said")
if not re.search(r"if \(made \+ refused != told\) \{\s+told = made \+ refused;", src):
    fails.append("the line is not said only when a count moved")
for f in fails:
    print("FAIL:", f)
print("ok" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
