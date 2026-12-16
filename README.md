# AirSIM R28/R29 · U30 Air · Linux 6.18 LTS

这份适配把 Unisoc 基带通话音频接入 MU-300 的 OpenWrt LuCI。已在一台中兴 U30 Air 上完成用户实测，双向通话正常。

| 项目 | 已验证组合 |
| --- | --- |
| 设备 | 中兴 U30 Air，aarch64 |
| 系统 | MU-300 v2026.11.02.1，OpenWrt LuCI 25.12.6 |
| 内核 | 6.18.60 |
| AirSIM | luci-app-airsim 0.1.0-r28，已有 5.4 音频扩展及固件 |
| 实机结果 | DSP 响应、基带声卡注册、AirSIM 服务启动、用户确认双向通话 |

完整部署流程、检查和回退见 [部署手册](docs/deployment.md)。[已验证的构建产物](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/46905692638) 名为 `u30air-6.18.60-audio-candidate`，包含 25 个候选模块。其他硬件、内核构建、断电冷启动及长通话未验收。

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

已在实机验证：内核 6.18.67 预留生效（`missing=0`）、`audio_available: true`、声卡与语音 PCM 端点就绪、蜂窝已注册。

## 充电 3A / PD 3A（与 AirSIM 共用内核）

AirSIM 的 6.18.67 内核构建现在同时带上两组充电补丁（不改内核配置、DTS、音频模块或 DSP 预留）：

- `bq256xx_charger.u30air_3a` 默认开启 → 驱动充电电流上限从 1.98 A 放开到 3 A；
- `ump9620-tcpc` 的 PD sink PDO 从 5 V/2 A 改为 5 V/3 A → 支持 5 V/3 A 的 PD 充电器会被请求 3 A。

早期 DSP 预留 Image 包含前者；`u30air-6.18.67-audio-candidate` 额外带打补丁的 `ump9620-tcpc.ko`，需要单独装到
`/lib/modules/6.18.67/`。细节、安装、验证与回退见 [docs/charging-3a.md](docs/charging-3a.md)。

仍只协商 5 V（`cm-charge-voltage-max` 6.5 V），9 V/20 V 或 20 V/7 A 都不会被使用；3 A 充电属于实验特性，需注意温度，
并验证充电时的通话。
