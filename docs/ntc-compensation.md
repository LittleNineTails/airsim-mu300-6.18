# U30 Air FGU NTC 电流/地线补偿

6.18 主线移植的 `sc27xx-fgu` 有一个温度读数问题：充电时读数会低约 2–3 °C，停止/恢复充电时出现阶跃，看起来像“停充后温度瞬间升高”。这不是电池热惯性，也不是热失控，而是电池 NTC 处在带电池电流的回流路径上；6.18 驱动只做了 NTC 电压→温度表查表，漏掉了 5.4 供应商驱动里的电流补偿。

## 当前状态

- **0039** 移植 5.4 厂商的电流/地线补偿；**0040** 追加电池节点 `ir-rc-micro-ohms = 20000`（20 mΩ），合计有效补偿 31 mΩ。0040 的稳态温度差已基本消除。
- **0041 settle-hold** 处理 NTC/电流切换不同步；**0042** 移植厂商 5.4 的 10 点去极值平均，处理剩余 NTC/电流转换抖动；**0043** 在充电器 `online` 变化时启动同一 settle 窗口，覆盖从“在线但停充 N/A”拔掉的低幅 raw 变化。
- 2026-12-19 物理拔插验证（最终内核）：N/A 在线→拔掉 43.7→43.5 °C；1.4–1.7 A Fast→拔掉 43.3→43.2→42.8 °C，均无 45.4/45.9 °C 尖峰。N/A 拔插最初在 average-only 内核上复现过 45.9 °C；说明 0043 的 online 触发必需。
- 完整记录、失败对照和日志见 [ntc-fix-2026-12-19.md](ntc-fix-2026-12-19.md)；12 月 18 日排查历史见 [ntc-handoff-2026-12-18.md](ntc-handoff-2026-12-18.md)。

## 参数来源

U30 Air 的供应商 5.4 驱动 `drivers/power/supply/sc27xx_fuel_gauge.c` 在 `sc27xx_fgu_get_temp()` 里读取电池电流并使用：

- `sprd,calib-resistance-micro-ohms`：coulomb counter 的实际电阻；U30 Air 设备树值为 **4850 µΩ**
- `sprd,comp-resistance-mohm`：coulomb counter 内部 + 主板地线电阻；U30 Air 设备树值为 **11 mΩ**
- `sprd,calib-resistance-spec`（20000 µΩ）不是这段温度补偿公式使用的值
- 0040 额外使用电池节点的 `ir-rc-micro-ohms`（U30 Air 为 **20000 µΩ = 20 mΩ**）

有效补偿电阻按下面的方式计算；厂商公式原样只使用前两个值：

```c
comp_effective_mohm = sprd,comp-resistance-mohm + ir-rc-micro-ohms / 1000;
```

NTC 电压→温度映射来自电池节点的 `voltage-temp-table`（21 对，覆盖 -25 °C 到 75 °C）。厂商 5.4 的 U30 DTS 注释给出 NTC 电路参数：`NTC 100k, Vref 1850mV, R pull-up 110K, R pull-down 1000k`。

补偿按供应商驱动的整数公式执行：

```c
resistance_vol = bat_current_ma * comp_effective_mohm / 10;
calib_resistance_vol = bat_current_ma * (calib_resist / 10) / 1000
                     + resistance_vol;
temp_vol = DIV_ROUND_CLOSEST(
    (vol_ntc_uv / 10 - resistance_vol) * calib_resistance_vol,
    187500 - calib_resistance_vol);
vol_ntc_uv = temp_vol * 10 + vol_ntc_uv - resistance_vol * 10;
```

1.9 A 充电时，11 mΩ + 4.85 mΩ 约有 30 mV 的电流相关压降；按 NTC 表约 14 mV/°C 的斜率，量级接近早期报告的 2–3 °C 阶跃。实测的跳变量仍需要额外约 20 mΩ，0040 因此把 `ir-rc-micro-ohms` 加入。

## 构建接入

AirSIM 的 6.18 内核构建使用 `scripts/ntc-compensation.py`：它在 mu300-linux 补丁集应用后修改 `drivers/power/supply/sc27xx_fuel_gauge.c`：

1. 增加 `comp_resistance` 字段，读取 `sprd,comp-resistance-mohm`；
2. 对 UMP9620 电池节点读取 `ir-rc-micro-ohms`，将其换算为 mΩ 后加到 `comp_resistance`；
3. 在温度查表前执行厂商的电流补偿公式。

`scripts/prepare-kernel-build.py` 会把 `charging-3a.py`、`ntc-compensation.py`、`ntc-temp-hold.py`、`ntc-temp-average.py` 和 `ntc-temp-online.py` 一起注入 `upstream/build.sh`。因为 `CONFIG_FUEL_GAUGE_SC27XX=y`，这些改动都是 built-in，必须重建 Image；只替换 `.ko` 无效。

同样的修复作为 mu300-linux 上游补丁提交：

- `upstream/patches/0039-power-sc27xx-fuel-gauge-U30-Air-NTC-current-compensation.patch`（厂商公式）
- `upstream/patches/0040-power-sc27xx-fuel-gauge-U30-Air-NTC-return-resistance.patch`（`ir-rc` 20 mΩ）
- `upstream/patches/0041-power-sc27xx-fuel-gauge-U30-Air-NTC-transition-settle.patch`（切换 settle-hold）
- `upstream/patches/0042-power-sc27xx-fuel-gauge-U30-Air-NTC-temperature-average.patch`（厂商 10 点去极值平均）
- `upstream/patches/0043-power-sc27xx-fuel-gauge-U30-Air-NTC-online-transition.patch`（charger online 变化保持）

PR：<https://github.com/dikeckaan/mu300-linux/pull/584>。

## 验证方法

新 Image 引导后：

1. 确认 `uname -r` 为 `6.18.67`，`dmesg` 中有 AirSIM DSP 预留；
2. 保持充电器插入，读取 `sc27xx-fgu/temp`、`current_now`、`/sys/bus/iio/devices/iio:device0/in_voltage0_input`（bat-temp 原始电压）；
3. 用 `ubus call mu300battery set '{"limit":38,"resume":35}'` 关充、再 `{"limit":45,"resume":44}` 开充，反复比较 raw 和报告温度；
4. 0040 让 0 A 与约 1.4 A 的稳态查表温度接近一致；0041–0043 负责切换、N/A 拔掉和物理拔插；2026-12-19 已用真实拔插验证。3 A 输入和较长运行仍未覆盖。

如果补偿后仍有小残差，再用外部温度计或充电器 TS 读数校准，不能把残余阶跃直接当作真实电池温度变化。

## 2026-12-18 构建与实机状态

- 0039：Actions [50231904922](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50231904922) 成功；裸 Image SHA-256 `726905e3c1f3f1a2e32e0fb2acbd7606f706d1927f37934d6f320443071c4222`。
- 0040：Actions [50238515073](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50238515073) 成功；裸 Image SHA-256 `65a20ebbd0228a579b775a0adebe9555946fe388906df0d31460cde16eac2e62`。
- 0041：Actions [50431534372](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50431534372) 成功；裸 Image SHA-256 `0e88b377188e2f7f056acd75e1b05d897b56e16dfda4c7a9d4f08a7d3998b470`。
- 0042 average-only：Actions [50435578050](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50435578050) 成功；它暴露出 N/A 拔掉后 45.9 °C，因此加入 0043。
- 最终 0041–0043：Actions [50436866739](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50436866739) 成功；裸 Image SHA-256 `0d867f5b20558dca15b8c0ee0d88184fddfe1f2f27a8498dbd59f1fb1207c425`。当前 boot slot b 已安装最终内核；`audio_reserve missing=0`，PD 3A 模块保留。
