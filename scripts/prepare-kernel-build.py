#!/usr/bin/env python3
"""Wire the AirSIM kernel source tweaks into a mu300-linux build checkout."""
from pathlib import Path
import shutil
import sys

repo = Path(sys.argv[1])
upstream = repo / "upstream"
helpers = ["charging-3a.py", "ntc-compensation.py", "ntc-temp-hold.py", "ntc-temp-average.py", "ntc-temp-online.py"]
if not (upstream / "build.sh").is_file():
    sys.exit("not a mu300-linux checkout: %s" % repo)

for helper in helpers:
    shutil.copyfile(Path(__file__).resolve().parent / helper, upstream / helper)

build = upstream / "build.sh"
s = build.read_text()
anchor = "O=/src/out-$KV"
if s.count(anchor) != 1:
    sys.exit("build.sh anchor O=/src/out-$KV not found exactly once")
injections = []
for helper in helpers:
    if helper not in s:
        injections.append("python3 /work/" + helper + "\n")
if injections:
    s = s.replace(anchor, "".join(injections) + anchor)
    build.write_text(s)
    print("wired into upstream/build.sh: " + ", ".join(helpers))
else:
    print("source tweaks already wired")
