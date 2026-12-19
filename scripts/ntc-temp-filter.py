#!/usr/bin/env python3
"""Suppress one/two-sample U30 Air FGU temperature spikes without a slow average.

The UMP9620 NTC voltage and the FGU current do not change in the same sample
around a charge transition.  The compensated temperature is normally right,
but the first sample can be wrong by about 1 C.  Keep the recent five samples
and report their median for the UMP9620; this removes a one- or two-sample
outlier while a real change is reflected after three samples.  The raw values
remain in the driver's normal history; no state is hidden from userspace.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def patch_struct(s):
    if "temp_history" in s:
        return s, False
    anchor = "\tint vt_len;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: vt_len field not found exactly once")
    fields = '''\t/* UMP9620: five recent 0.1 degC samples, a median rejects one/two-sample switching spikes */
\tint temp_history[5];
\tbool temp_history_valid;
'''
    return s.replace(anchor, anchor + fields), True


def patch_filter(s):
    if "sc27xx_fgu_filter_temp" in s:
        return s, False
    anchor = "static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp definition not found exactly once")
    helper = '''#define SC27XX_FGU_TEMP_HISTORY\t5

static int sc27xx_fgu_filter_temp(struct sc27xx_fgu_data *data, int temp)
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
    if "sc27xx_fgu_filter_temp(data" in s:
        return s, False
    anchor = "\t*temp -= 1000;\n\treturn 0;\n}\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp tail not found exactly once")
    replacement = '''\t*temp -= 1000;
\tif (data->var == &ump9620_info)
\t\t*temp = sc27xx_fgu_filter_temp(data, *temp);
\treturn 0;
}
'''
    return s.replace(anchor, replacement, 1), True


def main():
    s = FGU.read_text()
    s, struct_changed = patch_struct(s)
    s, filter_changed = patch_filter(s)
    s, call_changed = patch_call(s)
    if struct_changed or filter_changed or call_changed:
        FGU.write_text(s)
        print("sc27xx-fgu: 5-sample temperature median applied")
    else:
        print("sc27xx-fgu: temperature median already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
