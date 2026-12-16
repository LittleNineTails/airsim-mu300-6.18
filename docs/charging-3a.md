# 3A charging and PD 3A in the AirSIM kernel build

The AirSIM kernel build now carries two small source patches for the U30 Air charging path. They are applied
inside the kernel tree after the MU-300 patch set by `scripts/charging-3a.py`, wired in by
`scripts/prepare-kernel-build.py`:

- `drivers/power/supply/bq256xx_charger.c`: `u30air_3a` defaults to **on**. The battery node allows 3 A; without it
  the driver caps charging at 1.98 A. This also lets a Type-C 3 A (`Rp`) source be taken as 3 A of input.
- `drivers/usb/typec/tcpm/ump9620-tcpc.c`: `UMP9620_SINK_MAX_MA` is 3000 instead of 2000. A PD charger that offers
  5 V 3 A is asked for 3 A instead of 2 A.

These patches do not change kernel configuration, DTS, the audio codec/DSP modules, the DSP reservation
(`boot/dsp-reserve.dts` / the early-reserve patch in `arch/arm64/mm/init.c`) or SIPC. The audio modules and the
DSP kernel Image are built from the same source as before, only with these two files changed.

## 内核适配同步清单（中文）

后续升级内核 / 发行版时，这个仓库的内核构建必须同时保留以下改动（不能只换官方内核或只更新语音模块）：

1. **DSP 预留**：`arch/arm64/mm/init.c`（`AirSIM DSP: reserved 9 MiB at 0xaf700000`）；由 `dsp-kernel.yml` 注入，不要漏掉。
2. **bq 3 A**：`drivers/power/supply/bq256xx_charger.c` 中 `static bool u30air_3a;` → `= true;`（需要上游 0025 补丁的上下文）。
3. **PD 3 A**：`drivers/usb/typec/tcpm/ump9620-tcpc.c` 中 `#define UMP9620_SINK_MAX_MA` 从 `2000` 改为 `3000`。
4. **构建接入**：继续使用 `scripts/charging-3a.py` 与 `scripts/prepare-kernel-build.py`；升级内核后确认 `0025` 补丁仍存在、两个文件的位置和符号仍能匹配。
5. **产物**：重新编译 Image 和 `ump9620-tcpc.ko`；Image 通过 `dsp-kernel.yml` 产物安装，PD 模块通过 `audio-candidate` 产物安装到 `/lib/modules/<内核版本>/`，然后重启。
6. **验证**：`cat /sys/module/bq256xx_charger/parameters/u30air_3a` 为 `Y`；`dmesg | grep "AirSIM DSP"` 有预留；PD 充电器接入时 `dmesg | grep "USB PD: input current"` 为 3000 mA；AirSIM 的 `audio_available` 为 true。

只替换官方 Image 会同时丢掉 DSP 预留和 bq 3 A；只替换 Image 不装 PD 模块则 PD 仍只有 2 A 请求。Battery 插件仓库的运行时开关（`mu300-battery` 的 PD/3A 输入）只是备份，不能替代这些内核改动。

同样的 bq 3 A / PD 3 A 内核改动（加上独立的电池管理应用）已提交给上游：
[dikeckaan/mu300-linux#584](https://github.com/dikeckaan/mu300-linux/pull/584)（尚未合并）。将来升级内核时，如果上游已包含这两处改动，就不要再用 `scripts/charging-3a.py` 重复打补丁；DSP 预留与 AirSIM 音频模块仍由本仓库构建。

## Artifacts

- `u30air-6.18.67-early-dsp-kernel-candidate` (`dsp-kernel.yml`): the Image now contains the bq256xx 3 A default
  (and the AirSIM DSP early reservation). There is still no PD module in this artifact.
- `u30air-6.18.67-audio-candidate` (`build.yml`): unchanged audio modules and KIT, plus
  `ump9620-tcpc.ko` built with the PD 3 A patch.

## Install and verify

1. Install the early-DSP Image as usual (see `docs/dsp-kernel-6.18.67.md`).
2. Install the audio modules and DSP reserve service as usual.
3. Replace the PD module (keep a backup), then reboot:

   ```sh
   cp /lib/modules/6.18.67/ump9620-tcpc.ko /lib/modules/6.18.67/ump9620-tcpc.ko.bak
   cp ump9620-tcpc.ko /lib/modules/6.18.67/ump9620-tcpc.ko
   ```

4. Verify after boot:

   ```sh
   cat /sys/module/bq256xx_charger/parameters/u30air_3a        # Y
   dmesg | grep "AirSIM DSP"                                    # reservation still present
   mu300-usb pd on
   # with a 5 V/3 A PD charger attached:
   dmesg | grep -i "USB PD: input current"                      # 3000 mA
   mu300-battery status                                         # battery plugin, if installed
   ```

   Without the patched PD module the PD contract still requests 2 A; the battery plugin's **3A 输入** switch sets
   `input_current_limit` to 3 A manually as a fallback.

   Verified on 2026-12-16: new Image + patched PD module booted with `u30air_3a=Y`, DSP reservation present,
   `audio_available: true` and `USB PD: input current 3000 mA`. The battery was at 97 %, so the measured battery
   current was still in CV taper; a full 3 A charge into the battery was not measured.

## Limits and risk

- The PD sink still asks for **5 V only**; 9 V/20 V PDOs are not used. The charger manager's
  `cm-charge-voltage-max` is 6.5 V, so do not raise the voltage.
- The upstream `u30air_3a` change is opt-in because the author read the 3 A registers back but did not measure 3 A
  into the battery. Treat this build as experimental and watch temperature/charging current.
- 3 A charging heats the battery; `mu300-power`'s 45/40 °C guard and the battery plugin's temperature switches still
  apply. Keep the battery cool and test AirSIM voice calls while charging.
- A battery charger/PPS source advertising 20 V or 7 A does not help: the U30 Air side only requests 5 V and the
  battery/charger path allows at most 3 A charge current.

## Rollback

- Kernel Image: `mu300-update rollback-boot` (as in the DSP kernel document).
- PD module: copy `ump9620-tcpc.ko.bak` back and reboot.
- Battery plugin: turn its master switch off; it restores `mu300-power`'s native 45/40 °C control and 2 A input.
