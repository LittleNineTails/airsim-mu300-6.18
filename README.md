# AirSIM R29/R30 · U30 Air · Linux 6.18 LTS

这份适配把 Unisoc 基带通话音频接入 MU-300 的 OpenWrt LuCI。已在 U30 Air 上完成用户实测：6.18.67 + AirSIM R30 双向通话正常（2026-12-16）。

| 项目 | 已验证组合 |
| --- | --- |
| 设备 | 中兴 U30 Air，aarch64 |
| 系统 | MU-300 v2026.12.08.1，OpenWrt LuCI 25.12.6 |
| 内核 | 6.18.67（早期 6.18.60 方案保留） |
| AirSIM | luci-app-airsim 0.1.0-r30（R29 也有适配脚本） |
| 实机结果 | DSP 早期预留、声卡/PCM、AirSIM 服务、用户确认双向通话（2026-12-16） |

完整部署流程、检查和回退见 [部署手册](docs/deployment.md)。[6.18.67 音频产物](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/49744091623) 包含 25 个音频模块；[早期预留内核产物](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/49738118487) 含带 DSP 预留的 Image。其他硬件、断电冷启动、长通话及短信未验收。

## 电源管理改动（内核适配必须同步）

本仓库的内核构建不只有 AirSIM 语音，还包含 U30 Air 电源管理改动。升级内核或更换 MU-300 发行版时，必须把这些改动与 DSP 预留一起迁移，不能只替换官方内核：

- **bq256xx 充电电流**：`drivers/power/supply/bq256xx_charger.c` 中 `u30air_3a` 默认从 off 改为 on，充电上限从 1.98 A 放开到 3 A；依赖上游 `0025-power-bq256xx-U30-Air-3A-off-unless-asked-for.patch`。
- **PD 3 A**：`drivers/usb/typec/tcpm/ump9620-tcpc.c` 的 `UMP9620_SINK_MAX_MA` 从 2000 改为 3000，使支持 5 V/3 A 的 PD 充电器被请求 3 A。
- **构建接入**：`scripts/charging-3a.py`、`scripts/ntc-compensation.py`、`scripts/ntc-temp-hold.py`、`scripts/ntc-temp-average.py` 和 `scripts/ntc-temp-online.py` 在内核打完 MU-300 补丁后应用充电、NTC 稳态补偿、切换 settle-hold、10 点去极值平均和充电器 online 变化保持；`scripts/prepare-kernel-build.py` 把它们注入 `upstream/build.sh`。`build.sh` 与 `.github/workflows/dsp-kernel.yml` 已接入。
- **产物**：早期 DSP Image（`u30air-6.18.67-early-dsp-kernel-candidate`）包含 bq 3 A、DSP 预留和 FGU NTC 补偿；打补丁的 `ump9620-tcpc.ko` 在音频产物（`u30air-6.18.67-audio-candidate`）中，必须单独装到 `/lib/modules/<内核版本>/`。只替换 Image 不会升级 PD 模块。
- **同步清单**：保留 `arch/arm64/mm/init.c` 的 DSP 预留；重新应用 bq / PD 与 FGU NTC 源改动；重新编译 Image 和 `ump9620-tcpc.ko`；安装模块并重启；验证 `u30air_3a=Y`、PD 日志、DSP 预留和 AirSIM 音频。
- **FGU NTC 温度补偿（2026-12-19 已修复并完成实机拔插验证）**：6.18 主线 `sc27xx-fgu` 移植漏掉了 5.4 厂商驱动的电池电流/地线补偿和温度平均。0039 移植厂商电流公式（`sprd,comp-resistance-mohm=11`、`sprd,calib-resistance-micro-ohms=4850`），0040 追加电池节点 `ir-rc-micro-ohms=20000`（20 mΩ）解决稳态差；0041 在 NTC/电流变化后保留最后有效温度 2.5 秒；0042 移植厂商 10 点去极值平均；0043 在充电器 online 变化时也启动 settle 窗口。物理测试：N/A 拔掉 43.7→43.5 °C，1.4–1.7 A Fast 拔掉 43.3→43.2→42.8 °C，均无 45.4/45.9 °C 尖峰。详见 [修复记录](docs/ntc-fix-2026-12-19.md) 和 [docs/ntc-compensation.md](docs/ntc-compensation.md)；历史排查见 [交接材料](docs/ntc-handoff-2026-12-18.md)。
- 仍只协商 5 V（设备 `cm-charge-voltage-max` 为 6.5 V），9 V/20 V PDO 不会使用；3 A 充电属于实验特性。安装、验证、回退见 [docs/charging-3a.md](docs/charging-3a.md)。
- 运行时控制（PD 开关、3A 输入备份、温度阈值/解除限制）在电池插件仓库 [mu300-battery-luci](https://github.com/LittleNineTails/mu300-battery-luci)；其 README 也标注了同样的内核依赖。

2026-12-16 实机验证：安装新 Image 和打补丁的 PD 模块后，`u30air_3a=Y`、`AirSIM DSP: reserved 9 MiB`、`audio_available: true`、`USB PD: input current 3000 mA`；当时电量 97%，电池电流受 CV 阶段限制，尚未测量到满 3 A 入电池。

同一组 bq 3 A / PD 3 A 与 FGU NTC 内核改动连同电池插件已作为上游提案提交：
[dikeckaan/mu300-linux#584](https://github.com/dikeckaan/mu300-linux/pull/584)（尚未合并，0039–0043 为 NTC 补偿、 settle-hold、10 点平均和 online 变化补丁）。如果上游合并，未来适配 AirSIM 内核时应先检查上游是否已包含这些改动，避免重复打补丁；DSP 预留仍只在本仓库的 AirSIM Image 构建中。

AirSIM 官方目前仍只验证 U30 Air 的 `5.4.254-gb50db5b6224c`，并把 6.18/7.3 标为未验证。本仓库的 6.18.67 音频/DSP 适配（含构建配方、早期预留 Image 和 R29/R30 preflight 补丁）已作为实验性配方提交：
[kai-wu-cortex/airsim-mu300#8](https://github.com/kai-wu-cortex/airsim-mu300/pull/8)（已合并，develop `f8caa8a`）。后续部署应优先按上游的音频包/内核安装入口执行。

## 构建

在 GitHub Actions 手动运行 **Build MU-300 6.18 audio modules**，或将改动推送到仓库触发。工作流使用原生 ARM64 Ubuntu 运行器和 Docker。它固定源码提交，校验官方发行包及 SIPC 模块的 SHA-256，将重建的 SIPC 模块与官方文件逐字节比对，并检查内核配置哈希。成功后上传模块包、`KIT` 和 `SHA256SUMS`。

本仓库保存构建配方和部署说明。模块沿用上游源码的许可证，DSP 固件由设备上已有的 AirSIM 安装提供。 [MU-300 发行版](https://github.com/dikeckaan/mu300-linux/releases/tag/v2026.11.02.1) · [主线音频移植](https://github.com/dikeckaan/mu300-linux/pull/315) · [固定的音频源码](https://github.com/heyzg/mu300-audio/tree/f90c9767b2c6a565a54cff48a34e3267e1e091d9) · [AirSIM R28](https://github.com/kai-wu-cortex/airsim-mu300/releases/tag/v0.1.0-r28)

## 6.18.60 启动修复

[v0.1.1-6.18.60](https://github.com/LittleNineTails/airsim-mu300-6.18/releases/tag/v0.1.1-6.18.60)：已通过三次启动和双向通话验证。详见 [实机验证与部署限制](docs/dsp-kernel-verified.md)。

## AirSIM R29 适配

R29 新增的完整安装保护脚本会硬性要求 5.4.254 内核，直接装到 6.18.60 上会导致 AirSIM 服务起不来（`active with no instances`），音频链路本身并没有变化。

适配只替换 R29 的守护脚本、补回扩展目录并重新启用服务，**不改音频模块、内核和 `prepare.local`**：

```sh
sh scripts/apply-r29-6.18.sh
```

原理、四处 R29 变化、验收与回退见 [docs/r29-adaptation.md](docs/r29-adaptation.md)，补丁文件为 [patches/audio-preflight.r29-6.18](patches/audio-preflight.r29-6.18)。

## 6.18.67 / v2026.12.08.1 适配

系统升级到 `v2026.12.08.1` 后内核变为 `6.18.67`，原有音频模块与 DSP 预留失效。构建配方已按新内核更新（内核 commit、bundle / config / sipc 哈希），补丁改为 6.18 系列，同时支持 R29 与 R30：

```sh
sh scripts/apply-r29-6.18.sh
```

构建产物为 `u30air-6.18.67-audio-candidate` 与 `u30air-6.18.67-early-dsp-kernel-candidate`。内核需要带 DSP 预留的 Image，安装步骤见 [docs/dsp-kernel-6.18.67.md](docs/dsp-kernel-6.18.67.md)；版本说明见 [docs/release-v0.1.3-6.18.67.md](docs/release-v0.1.3-6.18.67.md)。

已在实机验证：内核 6.18.67 预留生效（`missing=0`）、`audio_available: true`、声卡与语音 PCM 端点就绪、蜂窝已注册；2026-12-16 在 AirSIM R30 下由用户实拨确认双向通话正常。

## 充电 3A / PD 3A（与 AirSIM 共用内核）

AirSIM 的 6.18.67 内核构建现在同时带上两组充电补丁（不改内核配置、DTS、音频模块或 DSP 预留）：

- `bq256xx_charger.u30air_3a` 默认开启 → 驱动充电电流上限从 1.98 A 放开到 3 A；
- `ump9620-tcpc` 的 PD sink PDO 从 5 V/2 A 改为 5 V/3 A → 支持 5 V/3 A 的 PD 充电器会被请求 3 A。

早期 DSP 预留 Image 包含前者；`u30air-6.18.67-audio-candidate` 额外带打补丁的 `ump9620-tcpc.ko`，需要单独装到
`/lib/modules/6.18.67/`。细节、安装、验证与回退见 [docs/charging-3a.md](docs/charging-3a.md)。

仍只协商 5 V（`cm-charge-voltage-max` 6.5 V），9 V/20 V 或 20 V/7 A 都不会被使用；3 A 充电属于实验特性，需注意温度，
并验证充电时的通话。
