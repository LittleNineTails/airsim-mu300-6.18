#!/usr/bin/env python3
"""Wire scripts/charging-3a.py into a mu300-linux checkout used by the AirSIM kernel builds."""
from pathlib import Path
import shutil
import sys

repo = Path(sys.argv[1])
upstream = repo / "upstream"
src = Path(__file__).resolve().parent / "charging-3a.py"
if not (upstream / "build.sh").is_file():
    sys.exit("not a mu300-linux checkout: %s" % repo)

shutil.copyfile(src, upstream / "charging-3a.py")
build = upstream / "build.sh"
s = build.read_text()
if "charging-3a.py" in s:
    print("charging-3a.py already wired")
    sys.exit(0)
anchor = "O=/src/out-$KV"
if s.count(anchor) != 1:
    sys.exit("build.sh anchor O=/src/out-$KV not found exactly once")
build.write_text(s.replace(anchor, "python3 /work/charging-3a.py\n" + anchor))
print("charging-3a.py wired into upstream/build.sh")
