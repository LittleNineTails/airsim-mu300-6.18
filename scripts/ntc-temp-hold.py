#!/usr/bin/env python3
"""Kernel-level settle hold for U30 Air FGU temperature transitions.

The FGU battery current and NTC ADC do not settle in the same sample when
charging is switched.  The current-dependent compensation is right in steady
state (0039 + 0040), but 1-2 s of mismatched samples produce visible spikes.
Hold the last valid temperature for a short settle window whenever the raw
NTC voltage or the current changes significantly, then accept the new value.
A real thermal change is delayed by at most a few seconds; single-sample
spikes never reach sysfs/consumers.
"""
from pathlib import Path
import sys

FGU = Path("drivers/power/supply/sc27xx_fuel_gauge.c")


def add_include(s):
    if "#include <linux/jiffies.h>" in s:
        return s, False
    anchor = "#include <linux/interrupt.h>\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: interrupt include not found exactly once")
    return s.replace(anchor, anchor + "#include <linux/jiffies.h>\n", 1), True


def add_fields(s):
    if "ntc_last_current_ma" in s:
        return s, False
    anchor = "\tint vt_len;\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: vt_len field not found exactly once")
    fields = '''\t/* UMP9620: hold the last valid temperature while NTC/current settle after a switch */
\tint ntc_last_temp;
\tint ntc_last_current_ma;
\tint ntc_last_raw_uv;
\tunsigned long ntc_settle_until;
\tbool ntc_temp_valid;
'''
    return s.replace(anchor, anchor + fields), True


def add_helper(s):
    if "sc27xx_fgu_settle_temp" in s:
        return s, False
    anchor = "static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{\n"
    if s.count(anchor) != 1:
        sys.exit("sc27xx-fgu: get_temp definition not found exactly once")
    helper = '''#define SC27XX_FGU_NTC_SETTLE_MS\t\t2500
#define SC27XX_FGU_NTC_CURRENT_STEP_MA\t300
#define SC27XX_FGU_NTC_RAW_STEP_UV\t15000

static int sc27xx_fgu_settle_temp(struct sc27xx_fgu_data *data, int temp,
\t\t\t\t  int current_ma, int raw_uv)
{
\tint current_delta, raw_delta;

\tif (!data->ntc_temp_valid) {
\t\tdata->ntc_last_temp = temp;
\t\tdata->ntc_last_current_ma = current_ma;
\t\tdata->ntc_last_raw_uv = raw_uv;
\t\tdata->ntc_temp_valid = true;
\t\treturn temp;
\t}

\tcurrent_delta = current_ma - data->ntc_last_current_ma;
\tif (current_delta < 0)
\t\tcurrent_delta = -current_delta;
\traw_delta = raw_uv - data->ntc_last_raw_uv;
\tif (raw_delta < 0)
\t\traw_delta = -raw_delta;

\tif (current_delta > SC27XX_FGU_NTC_CURRENT_STEP_MA ||
\t    raw_delta > SC27XX_FGU_NTC_RAW_STEP_UV) {
\t\tdata->ntc_last_current_ma = current_ma;
\t\tdata->ntc_last_raw_uv = raw_uv;
\t\tdata->ntc_settle_until = jiffies +
\t\t\tmsecs_to_jiffies(SC27XX_FGU_NTC_SETTLE_MS);
\t\treturn data->ntc_last_temp;
\t}

\tif (time_before(jiffies, data->ntc_settle_until))
\t\treturn data->ntc_last_temp;

\tdata->ntc_last_current_ma = current_ma;
\tdata->ntc_last_raw_uv = raw_uv;
\tdata->ntc_last_temp = temp;
\treturn temp;
}

'''
    return s.replace(anchor, helper + anchor, 1), True


def patch_get_temp_state(s):
    if "int bat_current_ma = 0;" in s:
        return s, False
    old = "\tint ret, mv, uv, i;\n"
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: get_temp local declarations not found exactly once")
    s = s.replace(old, "\tint ret, mv, uv, i;\n\tint bat_current_ma = 0;\n\tint raw_uv = 0;\n", 1)
    old = "\t/* the voltage falls as the temperature rises; interpolate between the two pairs around it */\n\tuv = mv * 1000;\n"
    new = "\t/* the voltage falls as the temperature rises; interpolate between the two pairs around it */\n\tuv = mv * 1000;\n\traw_uv = uv;\n"
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: get_temp voltage start not found exactly once")
    s = s.replace(old, new, 1)
    old = "\t\tint bat_current_ma, resistance_vol, calib_resistance_vol, temp_vol;\n"
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: compensated locals not found exactly once")
    s = s.replace(old, "\t\tint resistance_vol, calib_resistance_vol, temp_vol;\n", 1)
    return s, True


def patch_call(s):
    if "sc27xx_fgu_settle_temp(data" in s:
        return s, False
    old = "\t*temp -= 1000;\n\treturn 0;\n}\n"
    new = '''\t*temp -= 1000;
\tif (data->var == &ump9620_info)
\t\t*temp = sc27xx_fgu_settle_temp(data, *temp, bat_current_ma, raw_uv);
\treturn 0;
}
'''
    if s.count(old) != 1:
        sys.exit("sc27xx-fgu: get_temp tail not found exactly once")
    return s.replace(old, new, 1), True


def main():
    s = FGU.read_text()
    s, inc = add_include(s)
    s, fields = add_fields(s)
    s, helper = add_helper(s)
    s, state = patch_get_temp_state(s)
    s, call = patch_call(s)
    if inc or fields or helper or state or call:
        FGU.write_text(s)
        print("sc27xx-fgu: NTC settle hold applied")
    else:
        print("sc27xx-fgu: NTC settle hold already applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
