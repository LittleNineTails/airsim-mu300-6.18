# AirSIM R30 在 U30 Air 上的升级

2026-12-07 在 U30 Air、MU-300 v2026.11.02.1、OpenWrt LuCI、6.18.60 DSP 启动修复环境实测从 R29 升级到 R30。服务正常启动，Agent 可达，音频状态为可用，DSP 缺页为 0，升级前后本地音频准备脚本 SHA-256 一致。2026-12-16 补记：双向通话已在 6.18.67 + R30 上由用户实拨确认通过；短信仍待复测。

## 已有 6.18.60 适配的设备

使用上游 R30 签名 APK。上游一体安装器的音频部分适用于 5.4。这里以 OpenWrt 包管理器升级 AirSIM，保留已有的 6.18.60 DSP 内核、音频模块和本地准备脚本。首次部署音频见本仓库部署手册。

1. 确认设备已运行 6.18.60，DSP 缺页为 0，现有 AirSIM 音频可用。先结束通话、媒体流和短信任务，保留旧版签名 APK 及配置备份。
2. 从上游发布页下载 `luci-app-airsim-0.1.0-r30.apk`，核对文件 SHA-256 为 `0ffbc4b6f6250ea302aa18ceba2f4b5c3b61cbbfbbdc2b978fa426cdf69dd12e`。在设备上使用已有可信公钥运行 `apk verify ./luci-app-airsim-0.1.0-r30.apk`。
3. 停止 AirSIM，运行 `apk --no-network --no-scripts add ./luci-app-airsim-0.1.0-r30.apk`，再启动 AirSIM。已有配置由包管理器保留。核对新版本、Agent、音频状态和 DSP 缺页，再做双向通话测试。

R30 为上游开发预览版。Relay 停止跟随 HTTP 重定向，自建 Relay 应配置最终 HTTPS 地址。

[上游 R30 发布说明](https://github.com/kai-wu-cortex/airsim-mu300/releases/tag/v0.1.0-r30)

