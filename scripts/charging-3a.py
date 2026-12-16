#!/usr/bin/env python3
"""Kernel source tweaks for U30 Air 3 A charging, applied inside the kernel tree after the MU300 patch set.

- bq256xx_charger: u30air_3a defaults to on (the battery node allows 3 A; the stock default is 1.98 A).
- ump9620-tcpc: the PD sink PDO asks for 5 V 3 A instead of 5 V 2 A (the charger still only requests 5 V).
"""
from pathlib import Path
import re
import sys

BQ = Path("drivers/power/supply/bq256xx_charger.c")
PD = Path("drivers/usb/typec/tcpm/ump9620-tcpc.c")


def patch_bq():
    s = BQ.read_text()
    if "static bool u30air_3a = true;" in s:
        print("bq256xx: u30air_3a already defaults to on")
        return
    old = "static bool u30air_3a;"
    if s.count(old) != 1:
        sys.exit("bq256xx: u30air_3a declaration not found exactly once")
    BQ.write_text(s.replace(old, "static bool u30air_3a = true;"))
    print("bq256xx: u30air_3a now defaults to on")


def patch_pd():
    s = PD.read_text()
    if re.search(r"(?m)^#define UMP9620_SINK_MAX_MA\s+3000\b", s):
        print("ump9620-tcpc: PD sink current already 3000 mA")
        return
    s, n = re.subn(r"(?m)^#define UMP9620_SINK_MAX_MA\s+2000\b",
                   "#define UMP9620_SINK_MAX_MA\t\t3000", s, count=1)
    if n != 1:
        sys.exit("ump9620-tcpc: UMP9620_SINK_MAX_MA declaration not found once")
    PD.write_text(s)
    print("ump9620-tcpc: PD sink current 3000 mA")


patch_bq()
patch_pd()
