# 部署与回退

从已装有 AirSIM R28 和原 5.4 音频扩展的 U30 Air 开始。保留 USB 串口或已授权的 Linux ADB，以便在无线网络不可用时诊断。R28 的一体安装器只识别原 5.4 音频配置，下面使用独立的 6.18 模块目录接入已有插件。

## 1. 核对内核和产物

在 OpenWrt 设备上执行：

```sh
uname -r
gzip -dc /proc/config.gz | grep -E '^(CONFIG_|# CONFIG_)' | LC_ALL=C sort | sha256sum
```

期望内核为 `6.18.60`，配置哈希为 `233c7a622e7e198bf968c610df69a35ac3da7edd908318f958ac2f341791d4b5`。下载 Actions 产物并解开外层 ZIP，在产物目录运行 `sha256sum -c SHA256SUMS`。通过后将三个文件传到设备的 `/tmp` 并再次校验。

## 2. 安装独立的驱动目录

在设备上以 root 执行。先确认没有进行中的通话，`mu300-at -t 3 AT+CLCC` 应返回 `OK` 且没有 `+CLCC:` 项。

```sh
cd /tmp
sha256sum -c SHA256SUMS || exit 1
trial=/mnt/mu300-disk/extra/airsim-audio-618-trial
legacy=/mnt/mu300-disk/extra/airsim-audio
test ! -e "$trial" || exit 1
mkdir -p "$trial/bin" "$trial/modules"
mkdir -p /tmp/airsim-618-unpack
tar -xzf 6.18.60-audio-modules.tar.gz -C /tmp/airsim-618-unpack
mv /tmp/airsim-618-unpack/modules "$trial/modules/6.18.60"
curl -fsSL https://raw.githubusercontent.com/heyzg/mu300-audio/f90c9767b2c6a565a54cff48a34e3267e1e091d9/device/bin/mu300-audio-dsp \
    -o "$trial/bin/mu300-audio-dsp" || exit 1
chmod 700 "$trial/bin/mu300-audio-dsp"
for tool in pcmhost ctlset mu300-voice mu300-hfp; do
    test -x "$legacy/bin/$tool" || exit 1
    ln -s "$legacy/bin/$tool" "$trial/bin/$tool"
done
"$trial/bin/mu300-audio-dsp" drivers
for blob in agdsp.bin audio_structure dsp_vbc cvs; do
    test -s "/lib/firmware/$blob" || exit 1
done
```

## 3. 在开机早期保留 DSP 内存

将以下脚本保存为 `/etc/init.d/airsim-618-trial`，赋予可执行权限，运行 `/etc/init.d/airsim-618-trial enable`，然后重新进入 OpenWrt。设备若默认进入 Android，使用 MU-300 的 Android 切换入口再次进入 Linux。

```sh
#!/bin/sh /etc/rc.common
START=08
boot() {
    [ "$(uname -r)" = 6.18.60 ] || return 0
    /mnt/mu300-disk/extra/airsim-audio-618-trial/bin/mu300-audio-dsp reserve \
        > /tmp/airsim-618-reserve.log 2>&1
}
start() { :; }
```

查看 `/tmp/airsim-618-reserve.log`，确认 `/sys/module/audio_reserve/parameters/missing` 是 `0`，且同目录的 `ranges` 为 `0xaf700000,0x300000;0xafa00000,0x600000`。设备已运行一段时间时，实测有 752 页无法取得。只要还有缺页或范围不匹配，就停止部署。设备曾留有一份 DMA 缓存维护期间的历史 panic 日志，成功试验中 DSP 已响应且完成了通话。

## 4. 接入已有 AirSIM

备份现有 `/etc/airsim/prepare.local`，从该脚本派生 6.18 版本。保留其中的通话空闲检查、内存保留步骤和启动超时。

```sh
trial=/mnt/mu300-disk/extra/airsim-audio-618-trial
test -x /etc/airsim/prepare.local || exit 1
test ! -e "$trial/prepare.local.5.4" || exit 1
test "$(cat /sys/module/audio_reserve/parameters/missing)" = 0 || exit 1
test "$(cat /sys/module/audio_reserve/parameters/ranges)" = '0xaf700000,0x300000;0xafa00000,0x600000' || exit 1
cp -p /etc/airsim/prepare.local "$trial/prepare.local.5.4"
sed 's|/usr/lib/airsim/bin:|/usr/lib/airsim/bin:/mnt/mu300-disk/extra/airsim-audio-618-trial/bin:|' \
    "$trial/prepare.local.5.4" > "$trial/prepare.local.6.18"
cat >> "$trial/prepare.local.6.18" <<'EOF'
if ! timeout 20 mu300-audio-dsp status | grep -q 'dsp: *running - it answered'; then
    rm -f /run/airsim-dsp-prepared
    echo 'AirSIM: the audio DSP did not answer' >&2
    exit 1
fi
EOF
chmod 755 "$trial/prepare.local.6.18"
cat > /etc/airsim/prepare.local.new <<'EOF'
#!/bin/sh
trial=/mnt/mu300-disk/extra/airsim-audio-618-trial
case "$(uname -r)" in
    6.18.60) exec "$trial/prepare.local.6.18" "$@" ;;
    *) exec "$trial/prepare.local.5.4" "$@" ;;
esac
EOF
chmod 755 /etc/airsim/prepare.local.new
mv /etc/airsim/prepare.local.new /etc/airsim/prepare.local
/etc/init.d/airsim restart
```

检查 `/etc/init.d/airsim status` 返回 `running`，`/proc/asound/cards` 包含 `sprdphone-sc2730`，`/proc/asound/pcm` 包含播放端 `FE_ST_VOICE_PCM_P` 和采集端 `FE_ST_DUMP`。从 AirSIM 客户端拨通测试电话，分别确认两端能听到对方。

## 回退

结束通话后停止 AirSIM，关闭 6.18 的保留服务并恢复原入口。

```sh
/etc/init.d/airsim stop
/etc/init.d/airsim-618-trial disable
cp -p /mnt/mu300-disk/extra/airsim-audio-618-trial/prepare.local.5.4 /etc/airsim/prepare.local
```

已加载的保留模块需要重启才能退出。如需恢复 5.4 音频，使用 MU-300 官方更新器切换到匹配的 5.4 构建，再进入 OpenWrt。回退步骤应在试验目录仍存在时执行。
