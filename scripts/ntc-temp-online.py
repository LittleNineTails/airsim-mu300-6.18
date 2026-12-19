#!/usr/bin/env python3
"""Extend the U30 NTC settle hold to charger online/offline transitions.

Unplugging from the charging-stopped (N/A) state can change the NTC bias while
the FGU current is still near zero; the raw NTC change can be below the 15 mV
hold threshold, and a new temperature sample slips through.  Watch the UMP9620
charger's online property and start the same settle window on a change.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def add_fields(s):
    if "charger_online" in s:
        return s, False
    anchor = "\tint vt_len;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: vt_len field not found exactly once")
    fields = '''\t/* UMP9620: previous charger VBUS state, to settle around unplug/plug */
\tint charger_online;
\tbool charger_online_valid;
'''
    return s.replace(anchor, anchor + fields), True


def add_helper(s):
    if "sc27xx_fgu_online_changed" in s:
        return s, False
    anchor = "static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp definition not found exactly once")
    helper = '''static bool sc27xx_fgu_online_changed(struct sc27xx_fgu_data *data)
{
\tstruct power_supply *psy;
\tunion power_supply_propval val;
\tint i, ret, online;

\tfor (i = 0; i < ARRAY_SIZE(sc27xx_charger_supply_name); i++) {
\t\tpsy = power_supply_get_by_name(sc27xx_charger_supply_name[i]);
\t\tif (psy)
\t\t\tbreak;
\t}
\tif (!psy)
\t\treturn false;

\tret = power_supply_get_property(psy, POWER_SUPPLY_PROP_ONLINE, &val);
\tpower_supply_put(psy);
\tif (ret)
\t\treturn false;

\tonline = val.intval;
\tif (!data->charger_online_valid) {
\t\tdata->charger_online = online;
\t\tdata->charger_online_valid = true;
\t\treturn false;
\t}
\tif (data->charger_online == online)
\t\treturn false;

\tdata->charger_online = online;
\treturn true;
}

'''
    return s.replace(anchor, helper + anchor, 1), True


def patch_call(s):
    if "sc27xx_fgu_online_changed(data)" in s:
        return s, False
    old = "\tif (data->var == &ump9620_info) {\n\t\t*temp = sc27xx_fgu_settle_temp"
    new = "\tif (data->var == &ump9620_info) {\n\t\tif (sc27xx_fgu_online_changed(data))\n\t\t\tdata->ntc_settle_until = jiffies +\n\t\t\t\tmsecs_to_jiffies(SC27XX_FGU_NTC_SETTLE_MS);\n\t\t*temp = sc27xx_fgu_settle_temp"
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: filter call block not found exactly once")
    return s.replace(old, new, 1), True


def main():
    s = FGU.read_text()
    s, fields = add_fields(s)
    s, helper = add_helper(s)
    s, call = patch_call(s)
    if fields or helper or call:
        FGU.write_text(s)
        print("sc27xx-fgu: charger-online transition hold applied")
    else:
        print("sc27xx-fgu: charger-online hold already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
