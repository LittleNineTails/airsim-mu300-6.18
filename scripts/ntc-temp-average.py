#!/usr/bin/env python3
"""Port the vendor 5.4 10-sample trimmed temperature average to the U30 FGU.

The 6.18 UMP9620 port omitted sc27xx_fgu_get_average_temp(): ten samples,
drop the min and max, average the remaining eight.  The settle hold from 0041
handles the charge-transition sample mismatch; this average removes the
remaining NTC/current conversion jitter during steady charge and discharge.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def add_fields(s):
    if "temp_average_valid" in s:
        return s, False
    anchor = "\tint vt_len;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: vt_len field not found exactly once")
    fields = '''\t/* UMP9620: vendor 5.4 ten-sample temperature history, min/max trimmed */
\tint temp_history[10];
\tu8 temp_history_index;
\tbool temp_average_valid;
'''
    return s.replace(anchor, anchor + fields), True


def add_helper(s):
    if "sc27xx_fgu_average_temp" in s:
        return s, False
    anchor = "static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp definition not found exactly once")
    helper = '''#define SC27XX_FGU_TEMP_BUFF_CNT\t10

static int sc27xx_fgu_average_temp(struct sc27xx_fgu_data *data, int temp)
{
\tint sum = 0, min, max;
\tint i;

\tif (!data->temp_average_valid) {
\t\tfor (i = 0; i < SC27XX_FGU_TEMP_BUFF_CNT; i++)
\t\t\tdata->temp_history[i] = temp;
\t\tdata->temp_history_index = 0;
\t\tdata->temp_average_valid = true;
\t\treturn temp;
\t}

\tdata->temp_history[data->temp_history_index] = temp;
\tdata->temp_history_index = (data->temp_history_index + 1) %
\t\tSC27XX_FGU_TEMP_BUFF_CNT;

\tmin = data->temp_history[0];
\tmax = data->temp_history[0];
\tfor (i = 0; i < SC27XX_FGU_TEMP_BUFF_CNT; i++) {
\t\tsum += data->temp_history[i];
\t\tif (data->temp_history[i] < min)
\t\t\tmin = data->temp_history[i];
\t\tif (data->temp_history[i] > max)
\t\t\tmax = data->temp_history[i];
\t}

\treturn (sum - min - max) / (SC27XX_FGU_TEMP_BUFF_CNT - 2);
}

'''
    return s.replace(anchor, helper + anchor, 1), True


def patch_call(s):
    if "sc27xx_fgu_average_temp(data" in s:
        return s, False
    old = '''\tif (data->var == &ump9620_info)
\t\t*temp = sc27xx_fgu_settle_temp(data, *temp, bat_current_ma, raw_uv);
\treturn 0;
}
'''
    new = '''\tif (data->var == &ump9620_info) {
\t\t*temp = sc27xx_fgu_settle_temp(data, *temp, bat_current_ma, raw_uv);
\t\t*temp = sc27xx_fgu_average_temp(data, *temp);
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
        print("sc27xx-fgu: vendor ten-sample trimmed temperature average applied")
    else:
        print("sc27xx-fgu: temperature average already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
