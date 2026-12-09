系统更新到 **v2026.12.08.1（内核 6.18.67）** 后的适配配方，同时支持 AirSIM R29 / R30。

上一版配方面向 `v2026.11.02.1 / 6.18.60`。这次系统升级更换了内核，原先的音频模块与 DSP 预留都不再适用，需要按新内核重建。

## 本次变更

- 构建配方更新到 `v2026.12.08.1` / `6.18.67`：
  - 内核源码 commit `e1e2b7f55edd546b692add0ac88a5f95ee050e0c`
  - 内核包 sha256 `5bb2724a1a872740eefb451000d2989cc53dee8f4633771066a98b99a5f0aeeb`
  - 内核配置 sha256 `10d31850767b06e6fb7d5f115ad780efecfe7ef45eeebceff750d383e4a6a906`
  - `sipc-core.ko` sha256 `0d1f4d4b5662de62b599821dfeabcb294efdbbe240dd710751f22aa5bbaecc93`
- `audio-preflight` 补丁改为 6.18 系列：`6.18.60` 与 `6.18.67` 各自校验配置哈希，并按运行内核检查对应模块目录
- 应用脚本按运行内核选择模块目录，同时接受 R29 / R30

## 构建

在 Actions 中依次运行：

- **Build MU-300 6.18 audio modules** → 产物 `u30air-6.18.67-audio-candidate`
- **Build early DSP reservation kernel candidate** → 产物 `u30air-6.18.67-early-dsp-kernel-candidate`

## 安装

```sh
sh scripts/apply-r29-6.18.sh
```

内核 Image 需要按上一版相同的方式包装并刷入 Linux 启动槽，**刷写前务必确认可回退**。

## 验证清单

- `audio_reserve` 缺页为 0，区间为 `0xaf700000,0x300000;0xafa00000,0x600000`
- `audio-setup --verify-service` 通过，`audio_available: true`
- `/proc/asound/cards` 含 `sprdphone-sc2730`
- 实拨确认双向声音
