#!/usr/bin/env python3
"""Compensate the U30 Air battery NTC ground/return drop from the 5.4 vendor driver.

The mainline UMP9620 port reads bat-temp as NTC voltage, but omitted the
vendor current/ground-resistance correction.  The vendor formula alone still
leaves the current-dependent step seen on the U30 Air: the battery node's
ir-rc-micro-ohms (20 mOhm) is an additional return resistance not in the
FGU's sprd,comp-resistance-mohm (11 mOhm).  Apply both the vendor formula and
that extra return resistance before the voltage-temperature table.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def patch_struct(s):
    field = "\tunsigned int comp_resistance;\n"
    if "comp_resistance" in s:
        return s, False
    anchor = "\tint calib_resist;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: calib_resist field not found exactly once")
    return s.replace(anchor, anchor + field), True


def patch_probe(s):
    changed = False
    fgu_anchor = '''\tret = device_property_read_u32(&pdev->dev,
\t\t\t\t       "sprd,calib-resistance-micro-ohms",
\t\t\t\t       &data->calib_resist);
\tif (ret) {
\t\tdev_err(&pdev->dev,
\t\t\t"failed to get fgu calibration resistance\\n");
\t\treturn ret;
\t}
'''
    fgu_add = '''\tret = device_property_read_u32(dev, "sprd,comp-resistance-mohm",
\t\t\t\t       &data->comp_resistance);
\tif (ret)
\t\tdev_warn(dev, "no fgu compensated resistance support\\n");
'''
    if "sprd,comp-resistance-mohm" not in s:
        if s.count(fgu_anchor) != 1:
            sys.exit("sc27xx-fgu: calibration resistance block not found exactly once")
        s = s.replace(fgu_anchor, fgu_anchor + fgu_add)
        changed = True

    battery_anchor = '''\t\t/* UMP9620: the full current for the charger's Full (above) */
\t\tif (data->var == &ump9620_info && bat)
\t\t\tof_property_read_u32(bat, "fullbatt-current", &data->full_current_ua);
'''
    battery_add = '''\t\t/*
\t\t * U30 Air: the NTC return also carries the pack IR; the FGU's
\t\t * sprd,comp-resistance-mohm only names the board/coulomb part.  Add
\t\t * the battery node's ir-rc resistance to the same compensation.
\t\t */
\t\tif (data->var == &ump9620_info && bat) {
\t\t\tu32 ir_rc;

\t\t\tif (!of_property_read_u32(bat, "ir-rc-micro-ohms", &ir_rc))
\t\t\t\tdata->comp_resistance += DIV_ROUND_CLOSEST(ir_rc, 1000);
\t\t}
'''
    if "ir-rc-micro-ohms" not in s:
        if s.count(battery_anchor) != 1:
            sys.exit("sc27xx-fgu: battery full-current block not found exactly once")
        s = s.replace(battery_anchor, battery_anchor + battery_add)
        changed = True
    return s, changed


def patch_temp(s):
    old = '''\t/* the voltage falls as the temperature rises; interpolate between the two pairs around it */
\tuv = mv * 1000;
'''
    new = '''\t/* the voltage falls as the temperature rises; interpolate between the two pairs around it */
\tuv = mv * 1000;
\tif (data->comp_resistance) {
\t\tint bat_current_ma, resistance_vol, calib_resistance_vol, temp_vol;

\t\tret = sc27xx_fgu_get_current(data, &bat_current_ma);
\t\tif (ret)
\t\t\treturn ret;

\t\t/*
\t\t * The NTC is measured against the board ground return.  The 5.4
\t\t * vendor driver removes the current-dependent ground drop before
\t\t * the voltage-temperature table; mainline originally omitted it.
\t\t */
\t\tresistance_vol = bat_current_ma * data->comp_resistance / 10;
\t\tcalib_resistance_vol = bat_current_ma * (data->calib_resist / 10) / 1000
\t\t\t\t       + resistance_vol;
\t\ttemp_vol = DIV_ROUND_CLOSEST(
\t\t\t(uv / 10 - resistance_vol) * calib_resistance_vol,
\t\t\t187500 - calib_resistance_vol);
\t\tuv = temp_vol * 10 + uv - resistance_vol * 10;
\t\tif (uv < 0)
\t\t\tuv = 0;
\t}
'''
    if "resistance_vol = bat_current_ma" in s:
        return s, False
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: NTC start not found exactly once")
    return s.replace(old, new, 1), True


def main():
    s = FGU.read_text()
    s, struct_changed = patch_struct(s)
    s, probe_changed = patch_probe(s)
    s, temp_changed = patch_temp(s)
    if struct_changed or probe_changed or temp_changed:
        FGU.write_text(s)
        print("sc27xx-fgu: NTC current/ground-drop compensation applied")
    else:
        print("sc27xx-fgu: NTC compensation already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
