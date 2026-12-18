# U30 Air FGU NTC 电流/地线补偿

6.18 主线移植的 `sc27xx-fgu` 有一个温度读数问题：充电时读数会低约 2–3 °C，停止/恢复充电时出现阶跃，看起来像“停充后温度瞬间升高”。这不是电池热惯性，也不是热失控，而是电池 NTC 处在带电池电流的回流路径上；6.18 驱动只做了 NTC 电压→温度表查表，漏掉了 5.4 供应商驱动里的电流补偿。

## 当前状态

- **0039** 移植了 5.4 厂商的 `sc27xx_fgu_get_temp()` 电流/地线补偿，构建、安装、启动成功；但 2026-12-18 实机对比充电器保持在线、仅切换充电时，仍有约 1.5 °C 的阶跃。厂商公式在 1.37 A 只抵消约 9 mV，实测需要约 34 mV。
- **0040** 追加电池节点的 `ir-rc-micro-ohms = 20000`（20 mΩ）到同一个补偿里。0040 Image 已构建、安装并重启，但 **温度阶跃尚未验证**；验证结果出来前不要把当前 FGU 温度当作已校准。
- 详细测试数据、原始日志、当前设备状态和接手步骤见 [ntc-handoff-2026-12-18.md](ntc-handoff-2026-12-18.md)。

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

`scripts/prepare-kernel-build.py` 会把 `charging-3a.py` 和 `ntc-compensation.py` 一起注入 `upstream/build.sh`。因为 `CONFIG_FUEL_GAUGE_SC27XX=y`，该改动是 built-in，必须重建 Image；只替换 `.ko` 无效。

同样的修复作为 mu300-linux 上游补丁提交：

- `upstream/patches/0039-power-sc27xx-fuel-gauge-U30-Air-NTC-current-compensation.patch`（厂商公式）
- `upstream/patches/0040-power-sc27xx-fuel-gauge-U30-Air-NTC-return-resistance.patch`（`ir-rc` 20 mΩ）

PR：<https://github.com/dikeckaan/mu300-linux/pull/584>。

## 验证方法

新 Image 引导后：

1. 确认 `uname -r` 为 `6.18.67`，`dmesg` 中有 AirSIM DSP 预留；
2. 保持充电器插入，读取 `sc27xx-fgu/temp`、`current_now`、`/sys/bus/iio/devices/iio:device0/in_voltage0_input`（bat-temp 原始电压）；
3. 用 `ubus call mu300battery set '{"limit":38,"resume":35}'` 关充、再 `{"limit":45,"resume":44}` 开充，反复比较 raw 和报告温度；
4. 0040 的目标是让 0 A 与 ~1.4 A 时查表温度在补偿后接近一致；若仍有阶跃，记录 raw/current/vbat 并按交接材料里的下一步排查。

如果补偿后仍有小残差，再用外部温度计或充电器 TS 读数校准，不能把残余阶跃直接当作真实电池温度变化。

## 2026-12-18 构建与实机状态

- 0039：Actions [50231904922](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50231904922) 成功；裸 Image SHA-256 `726905e3c1f3f1a2e32e0fb2acbd7606f706d1927f37934d6f320443071c4222`。
- 0040：Actions [50238515073](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50238515073) 成功；裸 Image SHA-256 `65a20ebbd0228a579b775a0adebe9555946fe388906df0d31460cde16eac2e62`。
- 当前 boot slot b 已安装 0040；启动后 `audio_reserve missing=0`，AirSIM `audio_available: true`，PD 3A 模块保留。
- 0040 的温度阶跃验证尚未完成；详见 [交接材料](ntc-handoff-2026-12-18.md)。
