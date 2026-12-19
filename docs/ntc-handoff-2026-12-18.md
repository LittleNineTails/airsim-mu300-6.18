# U30 Air FGU NTC 温度跳变：交接材料（2026-12-18）

> **2026-12-19 update**：0040 的稳态阶跃已由另一位 Agent 复核；切换瞬间尖峰由 0041
> `ntc-temp-hold` 解决，见 [ntc-fix-2026-12-19.md](ntc-fix-2026-12-19.md)。本文件保留为 12-18 的排查历史。

## 当前结论（先看这段）

- **问题仍未确认解决。** 6.18.67 的 `sc27xx-fgu` 在充电电流变化时仍有温度阶跃。
- **0039** 已移植 5.4 厂商的 NTC 电流/地线补偿，Image 已构建、安装、启动成功；但用户实机仍看到跳变。实测在**充电器保持在线、只切换充电使能**时，`bat-temp` 原始电压仍变化约 **31–34 mV**，报告温度变化约 **1.5–1.6 °C**。厂商公式在当前 U30 上只抵消约 **9 mV**。
- **0040** 追加电池节点 `ir-rc-micro-ohms = 20000`（20 mΩ）作为补足的回流电阻。Image 已构建成功、安装并重启（当前 boot slot b）；**0040 的温度阶跃尚未验证**。接手后第一步应先测它。
- 在验证前，**不要把当前 FGU 温度当作已经校准**；电池插件的温控阈值（`LIMIT/RESUME`）仍可能建立在有偏温度上。当前设备配置在文末记录。

## 设备与当前安装状态

- 设备：ZTE U30 Air，OpenWrt `v2026.12.08.1`，内核 `6.18.67`。
- 当前 boot slot：`b`；启动后 `uname -r = 6.18.67`。
- 当前安装的是 **0040** Image（2026-12-18 构建）：
  - Actions：<https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50238515073>（成功）
  - 裸 `Image` SHA-256：`65a20ebbd0228a579b775a0adebe9555946fe388906df0d31460cde16eac2e62`
  - 本次安装的 bundle：`mu300-kernel-6.18-ntc-ir.tar.gz`，SHA-256 `d0f613139ac571153f87649cf99f3d1f3750da12e99816f81ac7420faef92604`
  - bundle 内是“官方 bundle 的其余文件 + 新裸 Image + 打 PD 3A 补丁的 `ump9620-tcpc.ko`”。
- 当前 boot_b 中能找到 `ir-rc-micro-ohms` 字符串，确认 0040 Image 已写入。
- 启动检查：`audio_reserve missing=0`，AirSIM `audio_available=true`，AirSIM 服务 running。
- 当前 PD 模块 SHA-256：`327705831deb233ca04cb09622477ef0396048a1e2a8f43b36665f63a2230f9e`（pan 音频产物里的打 PD 3A 补丁版本）。
- 当前设备电池配置（2026-12-18 18:31 Asia/Shanghai 读取）：
  `MASTER=1 SHOW_TEMP=1 THERMAL=1 LIMIT=45 RESUME=44 SMART=0 RELEASE=1 PD=1 INPUT_3A=0`。
  当时充电器离线，FGU temp 447（44.7 °C），current_now -314000（-314 mA），status Discharging；配置可能已被用户改动。

## 关键设备树值

读取路径：
`/sys/firmware/devicetree/base/soc/aon/spi@400000/pmic@0/fgu@800` 和 `/sys/firmware/devicetree/base/battery`。

| 项 | 值 | 说明 |
| --- | --- | --- |
| FGU `sprd,comp-resistance-mohm` | `0x0b = 11` | 板/coulomb counter 地线 |
| FGU `sprd,calib-resistance-micro-ohms` | `0x12f2 = 4850` | 实际 coulomb counter 电阻，4.85 mΩ |
| FGU `sprd,calib-resistance-spec` | `0x4e20 = 20000` | 规格值；厂商温度公式未使用 |
| battery `ir-rc-micro-ohms` | `20000` | 20 mΩ；0040 把它加入 NTC 补偿 |
| battery `factory-internal-resistance-micro-ohms` | `151000` | 151 mΩ；FGU OCV 用 |
| battery `voltage-temp-table` | 21 对，Vref/NTC 说明见下 | 温度表 |
| battery 设计容量 `charge-full-design-microamp-hours` | 4050 mAh | 与 5.4 bougain DTS 一致 |
| charger `compatible` | `ti,bq2560x_chg` | 6.18 用 mainline BQ256xx；没有 `ti,no-thermistor` |

厂商 5.4 树中同一 U30/bougain 电池节点有一条关键注释（`arch/arm64/boot/dts/sprd/bougain/zte_charger_bougain.dtsi`）：

> `/* NTC 100k, Vref 1850mV, R pull-up 110K, R pull-down 1000k */`

也就是说 NTC 表是按固定 1.85 V 参考、100 k NTC、110 k 上拉、1000 k 下拉产生的绝对电压表。厂商 5.4 的充电器栈是 `fan54015_charger`，6.18 mainline 是 BQ256xx；这可能相关，但目前**没有证明** BQ TS 引脚是主因：运行时把 BQ `REG0x00` 的 `TS_IGNORE` 置位（0x13 → 0x53）对 `bat-temp` 原始电压没有可测影响（见下文）。

## 代码与上游 PR

- AirSIM 6.18 仓库：
  - `scripts/ntc-compensation.py`：在 mu300 补丁全部打完后修改 `sc27xx_fgu_get_temp`：
    - 增加 `comp_resistance` 字段，读取 `sprd,comp-resistance-mohm`；
    - 读取电池节点 `ir-rc-micro-ohms`，将其 /1000 加到 `comp_resistance`（仅当 `data->var == &ump9620_info && bat`）；
    - 执行厂商的整数公式后再做 `voltage-temp-table` 查表。
  - `scripts/prepare-kernel-build.py` 已经把 `charging-3a.py` 和 `ntc-compensation.py` 一起注入 `upstream/build.sh`。
  - 当前 `main` 已包含 0039、0040 和本交接材料；`u30air-ntc-return` 也已推送。0040 的代码提交是 `692d3aa`。
  - **注意**：AirSIM 主仓库 `kai-wu-cortex/airsim-mu300` 的 `contrib/airsim-mu300-6.18` 尚未同步 0039/0040；本仓库是当前内核适配的 source of truth。若上游需要，另开 AirSIM PR。
  - 构建：`.github/workflows/dsp-kernel.yml` 的 `workflow_dispatch` 或推 `.github/workflows/dsp-kernel.yml` 都能触发。
- mu300-linux：
  - 分支 `battery-app`，PR **<https://github.com/dikeckaan/mu300-linux/pull/584>**（open）。
  - `upstream/patches/0039-power-sc27xx-fuel-gauge-U30-Air-NTC-current-compensation.patch`：厂商公式。
  - `upstream/patches/0040-power-sc27xx-fuel-gauge-U30-Air-NTC-return-resistance.patch`：追加 `ir-rc` 20 mΩ。
  - PR 的 head 当前包含 0039、0040 和电池插件快照；PR 描述已注明 0039 实测仍有阶跃、0040 测试未完成。
- 源码构建中的历史错误：第一次尝试命名局部变量 `current`，与内核宏 `current` 冲突，编译失败；已改成 `bat_current_ma`，修复提交在 AirSIM 和 mu300 分支中。

## 2026-12-18 的测量

### 1. 本次 0039 的充电器在线 -> 充电关 -> 再开测试

测试条件：充电器保持插入。通过 `ubus call mu300battery set '{"limit":38,"resume":35}'` 关闭充电，用 `limit=45,resume=44` 重新开启。读数直接取：

```sh
S=/sys/class/power_supply/sc27xx-fgu
C=/sys/class/power_supply/bq256xx-charger
I=/sys/bus/iio/devices/iio:device0/in_voltage0_input
cat $S/temp /sys/class/power_supply/sc27xx-fgu/current_now $I
```

代表点（0039 Image，构建 50231904922）：

| charger | charge_type | current | temp | raw bat-temp | vbat |
| --- | --- | --- | --- | --- | --- |
| online | N/A（limit 38） | ~0 | 42.8–43.0 °C | 526–529 mV | 3.968 V |
| online | Fast（limit 45） | 1.511 A | 41.3–42.0 °C | 558–560 mV | 4.149 V |
| online | N/A（limit 38，再次关） | 0 | 42.8–42.9 °C | 527–529 mV | — |

另一组点：充电 1.369 A / 41.9 °C / raw 552 mV / vbat 4.149 V；关闭后 0 A / 43.5 °C / raw 518 mV / vbat 3.968 V；再次充电 1.375 A / 42.1 °C / raw 548 mV。

**要点：** 电流从 0 到 ~1.37–1.51 A 时，raw NTC 变化约 31–34 mV；原始表按 NTC 斜率约对应 2 °C，经过 0039 补偿后报告温度仍有约 **1.5 °C** 阶跃。按厂商公式（11 mΩ + 4.85 mΩ）计算，在 1.37 A 只抵消约 **9 mV**。所以 0039 不是“没有生效”，而是**补偿量不足**。

为什么这组测试重要：它保持充电器在线，排除了“插入/拔掉充电器”本身造成的状态改变；转换只改变充电电流。它仍显示跳变，因此问题至少与**充电电流回路**有关。

### 2. 拔充电器瞬间（0039）

原始逐秒日志在：

- [docs/data/ntc-0039-fast-charge-unplug.log](data/ntc-0039-fast-charge-unplug.log)
- [docs/data/ntc-0039-online-charge-off-unplug.log](data/ntc-0039-online-charge-off-unplug.log)

关键点：Fast 充电 1.5 A 附近时 temp ≈ 40.7 °C、raw ≈ 573 mV；拔掉后 1 秒内 current ≈ -0.6 A、temp ≈ 43.8 °C、raw ≈ 533 mV。这是传感器/回路读数阶跃，不是电池在 1 秒内真实升温 3 °C。

### 3. BQ TS_IGNORE 试验

充电器在线、充电中读取 BQ256xx `REG0x00` 为 `0x13`。通过 `/dev/i2c-6` 地址 `0x6b` 把 bit 6 置位为 `0x53`，再读 raw，未看到 `bat-temp` 变化（约 512–516 mV）；清回 `0x13` 仍约 514 mV。**因此目前没有证据表明 BQ TS 偏置能解释这 31–34 mV。**

### 4. 0039 的放电负载对照（辅助）

未接充电器时，四核忙循环增加放电电流：约 -0.4 A 时 raw ≈ 505 mV、报告 44.0 °C；约 -1.2 A 时 raw ≈ 490 mV、报告 44.5 °C。raw 变化按表约对应 +1 °C，报告只升约 0.5 °C，方向上与“补偿在运行”一致；但这个实验有真实温升，不能替代充/停充验证。

### 5. 早期未补偿数据（作为背景）

早期 6.18.67 无 NTC 电流补偿时：

- 充电约 1.9 A / 46.4 °C，停止充电后约 -1 mA / 48.0 °C（停止瞬间 +1.6 °C）；
- 恢复前 0 A / 44.3 °C，充电器接入后 0 A / 42.0 °C，电流回来后 2.009 A / 41.7 °C。

这组来自更早的会话记录，没有对应原始逐点文件；它支持“电流/充电状态改变时 NTC 读数会瞬间偏移”的判断，但不能单独作为定量依据。

## 0040 改动

0040 在 `sc27xx_fgu` 的电池节点解析中读取：

```c
if (data->var == &ump9620_info && bat) {
    u32 ir_rc;

    if (!of_property_read_u32(bat, "ir-rc-micro-ohms", &ir_rc))
        data->comp_resistance += DIV_ROUND_CLOSEST(ir_rc, 1000);
}
```

于是公式里的 `comp_resistance` 从 11 mΩ 变成 11 + 20 = 31 mΩ。按同一公式估算，在 1.37 A 时补偿从约 9 mV 提高到约 29 mV，在 1.51 A 时约 32 mV，接近实测需要的 31–34 mV；但由于 1.37 A 点的估算仍差约 5 mV，并且真实温升/噪声存在，**必须实测确认**。

`ir-rc-micro-ohms` 在厂商 5.4 电池节点中是 20 mΩ；它可能代表 pack/回路电阻。这个解释目前是假设，不是已经由硬件原理图证实的结论。

## 接手后要做什么

1. **先验证 0040**，不要重跑构建前就断言已修复：
   - 充电器保持插入；
   - 先 `limit=38,resume=35` 关充，读 `temp/current/raw/vbat`；
   - `limit=45,resume=44` 开充，读同样的值；
   - 反复 2–3 次，确认 raw/报告温度差是否显著缩小；
   - 可用 `echo 500000 > /sys/class/power_supply/bq256xx-charger/input_current_limit` 观察较小电流；注意插件可能恢复 2 A，采样要快。
- 如果仍然跳变，不要继续盲调系数；建议：
  2. 在 `sc27xx_fgu_get_temp` 临时加 `dev_info`，同时打印 `bat_current_ma`、`vol_adc_mv`、补偿后 `vol_ntc_uv`、查表温度；确认实际进入公式的电流值和补偿量；
  3. 检查 `comp_resistance` 是否确实为 31 mΩ；确认 `ir-rc-micro-ohms` 解析成功；
  4. 再查 BQ TS/充电器配置：runtime `TS_IGNORE` 无效并不代表 probe 配置或 TS 偏置无效；对比 5.4 的 `fan54015_charger` 与 6.18 BQ256xx；
  5. 若需要，测试把 BQ TS 在 probe 时彻底关闭/保留，或用电池电压/其他传感器做交叉校验。**改动 TS 前要考虑温度保护安全。**
- 验证成功后：
  - 将 AirSIM `u30air-ntc-return` 合入 `main`，补 `docs/ntc-compensation.md` 结论；
  - 更新电池插件仓库 README 的“已验证”表述；
  - 更新 `dikeckaan/mu300-linux#584` 的 0039/0040 描述和验证结果；
  - 保持 PD patched 模块；官方 bundle 的 `ump9620-tcpc.ko` 会覆盖 PD 3A 补丁。

## 重新构建与安装

构建：

```sh
cd ~/airsim-mu300-6.18
# 以当前分支和固定 kernel commit 的 build.sh 构建；推荐走 Actions：
# https://github.com/LittleNineTails/airsim-mu300-6.18/actions/workflows/dsp-kernel.yml
# 产物：u30air-6.18.67-early-dsp-kernel-candidate（Image + SHA256SUMS + reservation-markers）
```

安装 bundle 时必须保留 PD 补丁模块：

```sh
# 官方 bundle：mu300-kernel-6.18.tar.gz（v2026.12.08.1）
head -c 1572864 official/Image > Image.new
cat candidate/Image >> Image.new
mv Image.new official/Image
cp audio-candidate/ump9620-tcpc.ko official/modules/ump9620-tcpc.ko
(cd official && tar -czf ../mu300-kernel-6.18-ntc-ir.tar.gz ./*)
# 设备上
MU300_KERNEL_BUNDLE=/mnt/mu300-disk/mu300-kernel-6.18-ntc-ir.tar.gz mu300-update boot
reboot
```

`mu300-update boot` 按版本标记判断“already up to date”时可能不会重写相同 release tag 的 Image；若需要强制重写当前 slot，先查 `mu300-update` 的匹配逻辑和已有 boot image 字节，避免误以为新 Image 已安装。当前 0040 已经通过 `boot_b` 中的 `ir-rc-micro-ohms` 字符串确认写入。

## 相关文件

- 原始 NTC 测量日志：`docs/data/ntc-0039-fast-charge-unplug.log`、`docs/data/ntc-0039-online-charge-off-unplug.log`
- 原理/公式：`docs/ntc-compensation.md`
- 构建配方：`scripts/ntc-compensation.py`、`scripts/prepare-kernel-build.py`
- 上游补丁：`dikeckaan/mu300-linux#584` 的 `0039`、`0040`
- 电池插件：<https://github.com/LittleNineTails/mu300-battery-luci>
- 当前 Actions 构建：<https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50238515073>
