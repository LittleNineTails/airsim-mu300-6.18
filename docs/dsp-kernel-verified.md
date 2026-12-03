# 6.18.60 DSP 启动修复

适用：中兴 U30 Air、MU-300 v2026.11.02.1 / OpenWrt LuCI、Linux 6.18.60、AirSIM R28。

- 内核启动早期预留 DSP 所需的 9 MiB，避免原 S08 启动方案因内存页已被占用而拒绝启动 AirSIM。
- 同一台设备连续三次启动验证通过：DSP 缺页为 0，AirSIM 自动启动；用户确认双向通话正常。
- 音频模块未变，继续使用 v0.1.0-6.18.60 发布的匹配模块。Android 槽和充电保护不变。
- 本次提供通用裸内核 Image，而非可直接刷写的 boot_b。必须使用相同版本 MU-300 的 upstream/wrap-image.py 生成 Unisoc LK 所需前缀，再用原 Linux 槽 ramdisk 按 MU-300 镜像布局重新打包。先备份 Linux 启动槽并确认可回退；不要直接把 Image 写入分区。
- 不包含设备备份、DSP 固件或 AirSIM APK。

云构建：https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/47092823621