系统更新到 **v2026.12.08.1（内核 6.18.67）** 后的适配配方，同时支持 AirSIM R29 / R30。

上一版配方面向 `v2026.11.02.1 / 6.18.60`。系统升级更换了内核，原有音频模块与 DSP 预留全部失效，本版按新内核重建。

## 本次变更

- 构建配方更新到 `v2026.12.08.1` / `6.18.67`：
  - 内核源码 commit `e1e2b7f55edd546b692add0ac88a5f95ee050e0c`
  - 内核包 sha256 `5bb2724a1a872740eefb451000d2989cc53dee8f4633771066a98b99a5f0aeeb`
  - 内核配置 sha256 `10d31850767b06e6fb7d5f115ad780efecfe7ef45eeebceff750d383e4a6a906`
  - `sipc-core.ko` sha256 `0d1f4d4b5662de62b599821dfeabcb294efdbbe240dd710751f22aa5bbaecc93`
- `audio-preflight` 补丁改为 6.18 系列：`6.18.60` 与 `6.18.67` 各自校验配置哈希，并按运行内核检查对应模块目录
- 应用脚本按运行内核选择模块目录，同时接受 R29 / R30
- 新增 6.18.67 DSP 预留内核的安装流程说明（`docs/dsp-kernel-6.18.67.md`）

## 产物

- `u30air-6.18.67-audio-candidate`：`6.18.67-audio-modules.tar.gz`、`KIT`、`SHA256SUMS`
- `u30air-6.18.67-early-dsp-kernel-candidate`：`Image`、`SHA256SUMS`、`reservation-markers.txt`

## 安装

1. 用带预留的内核 Image 合成 bundle，`MU300_KERNEL_BUNDLE=... mu300-update boot`，重启（步骤见 `docs/dsp-kernel-6.18.67.md`）
2. 部署模块并启用 `airsim-618-reserve` 开机服务
3. `sh scripts/apply-r29-6.18.sh`

## 实机验证（2026-12-09）

- 内核 `6.18.67`，`dmesg` 出现 `AirSIM DSP: reserved 9 MiB at 0xaf700000`
- `audio_reserve`：`missing=0`，`ranges=0xaf700000,0x300000;0xafa00000,0x600000`
- `audio-setup --verify-service` 通过，`audio_available: true`
- `/proc/asound/cards` 含 `sprdphone-sc2730`，PCM 含 `FE_ST_VOICE_PCM_P` 与 `FE_ST_DUMP`
- 健康接口 `sim_slots` 返回中国联通，蜂窝已注册
- 双向通话已于 2026-12-16 由用户实拨确认通过（6.18.67 + AirSIM R30）；短信、长时通话等未复测

## 回退

- 内核：`mu300-update rollback-boot`
- 补丁：恢复 `audio-preflight.orig-r30-61867`（脚本首次运行时的备份）
- 服务：`/etc/init.d/airsim-618-reserve disable`

## 注意

`apk upgrade` / 重装 AirSIM 会覆盖 `audio-preflight` 并重置 `enabled`；升级后重跑 `apply-r29-6.18.sh`。系统再次更新内核时，模块、预留内核与配置哈希都需要按新版本重做。
