#!/usr/bin/env python3
"""Add bounded FGU NTC transition tracing to an already compensated source tree."""
from pathlib import Path

path = Path('drivers/power/supply/sc27xx_fuel_gauge.c')
source = path.read_text()
anchor = '''\t\tret = sc27xx_fgu_get_current(data, &bat_current_ma);
\t\tif (ret)
\t\t\treturn ret;
'''
assert source.count(anchor) == 1, 'expected one compensated FGU current read'
assert 'resistance_vol = bat_current_ma * data->comp_resistance / 10;' in source
assert 'ntc_transition_trace' not in source
declaration = '''/* Diagnostic only. Off unless explicitly enabled by root. */
static bool ntc_transition_trace;
module_param_named(ntc_transition_trace, ntc_transition_trace, bool, 0600);
'''
# A module_param declaration must be at file scope, before the temperature
# function. Keep the knob disabled by default and expose it only to root.
function = 'static int sc27xx_fgu_get_temp(struct sc27xx_fgu_data *data, int *temp)\n{'
assert source.count(function) == 1
source = source.replace(function, declaration + '\n' + function, 1)
old = '''		uv = temp_vol * 10 + uv - resistance_vol * 10;
		if (uv < 0)
			uv = 0;
'''
new = '''		uv = temp_vol * 10 + uv - resistance_vol * 10;
		if (uv < 0)
			uv = 0;
		if (ntc_transition_trace) {
			static int previous_ma;
			static unsigned long last_log;
			int instant_ma, instant_ret;

			/* One line per current transition, at most once per second.
			 * The ADC and current are still sequential reads; this log lets
			 * us see their exact values within this temperature calculation. */
			if (abs(bat_current_ma - previous_ma) >= 300 &&
			    time_after(jiffies, last_log + HZ)) {
				instant_ret = sc27xx_fgu_get_cur_now(data, &instant_ma);
				dev_info(data->dev,
					 "ntc_transition raw_mv=%d avg_ma=%d now_ma=%d now_err=%d comp_uv=%d resistance_mohm=%u\\n",
					 mv, bat_current_ma, instant_ret ? 0 : instant_ma,
					 instant_ret, uv, data->comp_resistance);
				last_log = jiffies;
			}
			previous_ma = bat_current_ma;
		}
'''
assert source.count(old) == 1, 'expected one compensated NTC voltage block'
source = source.replace(old, new, 1)
path.write_text(source)
print('FGU NTC transition trace inserted (disabled by default)')
