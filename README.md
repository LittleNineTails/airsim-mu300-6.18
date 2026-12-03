# AirSIM R28 · U30 Air · Linux 6.18 LTS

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
