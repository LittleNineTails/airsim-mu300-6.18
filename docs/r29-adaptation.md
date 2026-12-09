# R29 + 6.18.60 音频适配

适用：中兴 U30 Air / MU-300 v2026.11.02.1 / OpenWrt LuCI / Linux 6.18.60 / AirSIM `0.1.0-r29`。

R28 的部署方式（独立模块目录 + `prepare.local` 分流 + 早期 DSP 预留）在 R29 上**不能直接沿用**：R29 引入了新的完整安装保护脚本，会在 `prepare.local` 之前就把 6.18 拦掉。本适配只改 R29 的守护脚本和安装状态，不动音频模块、内核、`prepare.local`。

## R29 相对 R28 的四处变化

1. **新增 `/usr/lib/airsim/audio-preflight`**：完整安装保护，硬性要求内核 `5.4.254-gb50db5b6224c` 且配置哈希为 `1057cb9…`。
   `--prepare-service` 先跑它，失败即整条准备流程中止，服务表现为 `active with no instances`。
2. **`audio-setup` 状态机要求音频扩展目录存在**：`/mnt/mu300-disk/extra/airsim-audio`。R29 升级后该目录可能不存在，`--resume` 直接报 `Audio extension is not staged`。
3. **升级会把 UCI 的 `airsim.main.enabled` 重置为 `0`**：init 脚本读到 `0` 就静默返回，同样表现为 `active with no instances`，且没有任何报错。
4. **`audio-preflight` 的通话状态检查在 CRLF 输出下失效**：AT 返回 `OK\r`，而判断用的是 `^[[:space:]]*OK[[:space:]]*$`，`\r` 不在 busybox awk 的 `[[:space:]]` 里，于是永远判为“未知通话状态”。这一条与内核无关，5.4 固件上同样可能触发，值得反馈上游。

## 适配改动

| 对象 | 改动 |
| --- | --- |
| `/usr/lib/airsim/audio-preflight` | 见 `patches/audio-preflight.r29-6.18`：按内核分支接受 `6.18.60` + 配置哈希 `233c7a6…`，并额外校验 6.18 试验模块目录与 `audio_reserve` 参数；AT 输出先去掉 `\r` 再判断 |
| `/mnt/mu300-disk/extra/airsim-audio` | 从包内 `deps/airsim-audio-0.1.0-r16.tar.gz` 展开，满足状态机 |
| `/etc/config/airsim` | `main.enabled=1` |

`/etc/airsim/prepare.local`、`/mnt/mu300-disk/extra/airsim-audio-618-trial`、内核与模块**均不需要改动**。

## 应用

```sh
# 在仓库目录
scp scripts/apply-r29-6.18.sh patches/audio-preflight.r29-6.18 root@192.168.78.1:/tmp/
ssh root@192.168.78.1
mkdir -p /tmp/r29 && mv /tmp/apply-r29-6.18.sh /tmp/audio-preflight.r29-6.18 /tmp/r29/
sh /tmp/r29/apply-r29-6.18.sh
```

或手动按“适配改动”三行操作后执行：

```sh
/usr/lib/airsim/audio-setup --resume
uci set airsim.main.enabled=1 && uci commit airsim
/etc/init.d/airsim restart
```

## 验收

```sh
/usr/lib/airsim/audio-setup --verify-service        # Installed bridge, Agent and audio dependency checks passed.
wget -qO- http://127.0.0.1:7581/status | jsonfilter -e '@.audio_available'   # true
wget -qO- http://127.0.0.1:8575/api/health | jsonfilter -e '@.sim_slots'     # 含当前 SIM，R29 云端自检所需
```

实测结果：`audio_available=true`、`verify-service` 通过、`/proc/asound/cards` 含 `sprdphone-sc2730`、`/proc/asound/pcm` 含 `FE_ST_VOICE_PCM_P` 与 `FE_ST_DUMP`、Agent `0.4.7-mu300.0.1.0-r29`、健康接口返回 `sim_slots`（中国联通，信号 4 级）。双向通话仍需用户实拨确认。

## 回退

```sh
/etc/init.d/airsim stop
cp -p /usr/lib/airsim/audio-preflight.orig-r29 /usr/lib/airsim/audio-preflight
uci set airsim.main.enabled=0 && uci commit airsim
```

## 后续升级注意

`apk upgrade` / 重装 AirSIM 会覆盖 `audio-preflight`，并把 `enabled` 重置。升级后重新执行本脚本即可；脚本幂等，备份只保留第一份。

实测：升级到 `0.1.0-r30` 后 `audio-preflight` 被覆盖回原版（硬编码 5.4.254）。r30 的 preflight 与 r29 结构一致，同一补丁直接适用；脚本已同时接受 r29 与 r30。
