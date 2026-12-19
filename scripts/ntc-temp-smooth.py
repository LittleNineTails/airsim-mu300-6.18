#!/usr/bin/env python3
"""Median-smooth the U30 Air FGU temperature after the transition settle hold.

The settle hold removes the charge-transition sample mismatch, but the UMP9620
NTC/current pair still has isolated conversion outliers during discharge and
fast transients.  Keep the last five accepted temperatures and report their
median.  This rejects one or two outlier samples while a real thermal change
still appears after three samples.  It is applied after the 0041 settle hold.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def add_fields(s):
    if "temp_history_valid" in s:
        return s, False
    anchor = "\tint vt_len;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: vt_len field not found exactly once")
    fields = '''\t/* UMP9620: last five reported temperatures (0.1 degC), median rejects conversion outliers */
\tint temp_history[5];
\tbool temp_history_valid;
'''
    return s.replace(anchor, anchor + fields), True


def add_helper(s):
    if "sc27xx_fgu_median_temp" in s:
        return s, False
    anchor = "static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp definition not found exactly once")
    helper = '''#define SC27XX_FGU_TEMP_HISTORY\t5

static int sc27xx_fgu_median_temp(struct sc27xx_fgu_data *data, int temp)
{
\tint history[SC27XX_FGU_TEMP_HISTORY];
\tint i, j, value;

\tif (!data->temp_history_valid) {
\t\tfor (i = 0; i < SC27XX_FGU_TEMP_HISTORY; i++)
\t\t\tdata->temp_history[i] = temp;
\t\tdata->temp_history_valid = true;
\t\treturn temp;
\t}

\tfor (i = 0; i < SC27XX_FGU_TEMP_HISTORY - 1; i++)
\t\tdata->temp_history[i] = data->temp_history[i + 1];
\tdata->temp_history[SC27XX_FGU_TEMP_HISTORY - 1] = temp;

\tfor (i = 0; i < SC27XX_FGU_TEMP_HISTORY; i++)
\t\thistory[i] = data->temp_history[i];

\tfor (i = 1; i < SC27XX_FGU_TEMP_HISTORY; i++) {
\t\tvalue = history[i];
\t\tfor (j = i - 1; j >= 0 && history[j] > value; j--)
\t\t\thistory[j + 1] = history[j];
\t\thistory[j + 1] = value;
\t}

\treturn history[SC27XX_FGU_TEMP_HISTORY / 2];
}

'''
    return s.replace(anchor, helper + anchor, 1), True


def patch_call(s):
    if "sc27xx_fgu_median_temp(data" in s:
        return s, False
    old = '''\tif (data->var == &ump9620_info)
\t\t*temp = sc27xx_fgu_settle_temp(data, *temp, bat_current_ma, raw_uv);
\treturn 0;
}
'''
    new = '''\tif (data->var == &ump9620_info) {
\t\t*temp = sc27xx_fgu_settle_temp(data, *temp, bat_current_ma, raw_uv);
\t\t*temp = sc27xx_fgu_median_temp(data, *temp);
\t}
\treturn 0;
}
'''
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: settle-hold call not found exactly once")
    return s.replace(old, new, 1), True


def main():
    s = FGU.read_text()
    s, fields = add_fields(s)
    s, helper = add_helper(s)
    s, call = patch_call(s)
    if fields or helper or call:
        FGU.write_text(s)
        print("sc27xx-fgu: 5-sample temperature median applied after settle hold")
    else:
        print("sc27xx-fgu: temperature median already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
