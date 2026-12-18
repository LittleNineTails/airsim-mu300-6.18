# U30 Air FGU NTC 电流/地线补偿

6.18 主线移植的 `sc27xx-fgu` 有一个温度读数问题：充电时读数会低约 2–3 °C，停止/恢复充电时出现阶跃，看起来像“停充后温度瞬间升高”。这不是电池热惯性，也不是热失控，而是电池 NTC 处在带电池电流的地线回流上，6.18 驱动只做了 NTC 电压→温度表查表，漏掉了 5.4 供应商驱动里的电流/地线补偿。

## 参数来源

U30 Air 的供应商 5.4 驱动 `drivers/power/supply/sc27xx_fuel_gauge.c` 在 `sc27xx_fgu_get_temp()` 里读取电池电流并使用两个设备树参数修正 NTC 电压：

- `sprd,calib-resistance-micro-ohms`：coulomb counter 的实际电阻；U30 Air 设备树值为 **4850 µΩ**
- `sprd,comp-resistance-mohm`：coulomb counter 内部 + 主板地线电阻；U30 Air 设备树值为 **11 mΩ**
- `sprd,calib-resistance-spec`（20000 µΩ）不是这段温度补偿公式使用的值

NTC 电压→温度映射来自电池节点的 `voltage-temp-table`（21 对，覆盖 -25 °C 到 75 °C）。

补偿按供应商驱动的整数公式执行：

```c
resistance_vol = bat_current_ma * comp_resistance / 10;
calib_resistance_vol = bat_current_ma * (calib_resist / 10) / 1000
                     + resistance_vol;
temp_vol = DIV_ROUND_CLOSEST(
    (vol_ntc_uv / 10 - resistance_vol) * calib_resistance_vol,
    187500 - calib_resistance_vol);
vol_ntc_uv = temp_vol * 10 + vol_ntc_uv - resistance_vol * 10;
```

1.9 A 充电时，11 mΩ + 4.85 mΩ 约有 30 mV 的电流相关压降；按 NTC 表约 14 mV/°C 的斜率，量级正是实测的 2–3 °C 阶跃。

## 构建接入

AirSIM 的 6.18 内核构建使用 `scripts/ntc-compensation.py`：它在 mu300-linux 补丁集应用后修改 `drivers/power/supply/sc27xx_fuel_gauge.c`，增加 `comp_resistance` 字段、读取 `sprd,comp-resistance-mohm`，并在温度查表前执行上述补偿。

`scripts/prepare-kernel-build.py` 会把 `charging-3a.py` 和 `ntc-compensation.py` 一起注入 `upstream/build.sh`。因为 `CONFIG_FUEL_GAUGE_SC27XX=y`，该改动是 built-in，必须重建 Image；只替换 `.ko` 无效。

同样的修复作为 mu300-linux 上游补丁提交，补丁文件是 `upstream/patches/0039-power-sc27xx-fuel-gauge-U30-Air-NTC-current-compensation.patch`，PR 为 [dikeckaan/mu300-linux#584](https://github.com/dikeckaan/mu300-linux/pull/584)。

## 验证

新 Image 引导后：

1. 确认 `uname -r` 为 `6.18.67`，`dmesg` 中有 AirSIM DSP 预留；
2. 读取 `/sys/class/power_supply/sc27xx-fgu/temp` 和 `current_now`，在温度稳定时暂停/恢复充电；
3. 没有补偿时，1.9 A 附近停充/恢复会出现约 2–3 °C 阶跃；补偿后阶跃应显著缩小，慢速热变化仍保留；
4. 同时核对 `/sys/firmware/devicetree/base/soc/aon/spi@400000/pmic@0/fgu@800/sprd,comp-resistance-mohm` 为 `0x0b`、`sprd,calib-resistance-micro-ohms` 为 `0x12f2`。

如果补偿后仍有小残差，再用外部温度计或充电器 TS 读数校准，不能把残余阶跃直接当作真实电池温度变化。

## 2026-12-18 构建与实机状态

- Actions 运行 [50231904922](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50231904922) 构建成功；裸 `Image` 的 SHA-256 为 `726905e3c1f3f1a2e32e0fb2acbd7606f706d1927f37934d6f320443071c4222`。
- 已按 `docs/dsp-kernel-6.18.67.md` 合成 bundle 并经 `mu300-update boot` 安装，设备成功启动到 `6.18.67`。安装后 `mu300-update boot` 会重装 bundle 里的模块；官方 bundle 的 `ump9620-tcpc.ko` 没有 PD 3A 补丁，所以本地 bundle 同时用音频候选里的 patched module 替换了它，避免 PD 3A 回退。
- 启动后 `audio_reserve` 为 `missing=0`，`ranges=0xaf700000,0x300000;0xafa00000,0x600000`，AirSIM `audio_available: true`，AirSIM 服务运行。
- 安装后设备当时在放电（charger offline），充放电切换的 NTC 阶跃还需要插上充电器做最终对比；在接充电器前不把“阶跃已消失”当作已验证结论。
- 放电负载对照（不替代充/停充验证）：空载约 -0.4 A 时 bat-temp 原始电压约 505 mV、报告 44.0 °C；四核忙循环约 -1.2 A 时原始电压约 490 mV、报告 44.5 °C。原始 NTC 电压下降按表约对应 +1 °C，报告只升约 0.5 °C，电流变化带来的约 -0.4 °C 修正方向相符，说明补偿路径确实在运行。
