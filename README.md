# U30 Air AirSIM 6.18 LTS 音频构建

目标是 MU-300 v2026.11.02.1 的 OpenWrt LuCI 和 6.18.60。GitHub Actions 使用原生 ARM64 运行器，重建官方内核，再用社区主线音频移植源码编译候选模块。构建要求官方发布包和设备上的 SIPC 模块哈希一致，且重建的 SIPC 模块逐字节匹配，并核对目标内核配置哈希。

产物是供验证的内核模块。上机前须验证 DSP 内存保留和驱动加载顺序。保留设备现有固件，先确认基带 ALSA 声卡和 DSP 响应，再接入 AirSIM R28 的 PCM 桥，最后测试双向通话。R28 自带的 5.4 安装器无法部署这些模块。

构建依据见 [MU-300 v2026.11.02.1](https://github.com/dikeckaan/mu300-linux/releases/tag/v2026.11.02.1)、[主线语音驱动移植](https://github.com/dikeckaan/mu300-linux/pull/315) 与 [社区构建源码](https://github.com/heyzg/mu300-audio/tree/f90c9767b2c6a565a54cff48a34e3267e1e091d9)。
