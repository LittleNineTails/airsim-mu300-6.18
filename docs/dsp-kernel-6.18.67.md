# 6.18.67 DSP 预留内核安装（v2026.12.08.1）

适用：MU-300 / OpenWrt LuCI `v2026.12.08.1`、内核 `6.18.67`、AirSIM `0.1.0-r30`。

6.18.67 的官方内核不带 DSP 预留，`audio_reserve` 无法取得 0xaf700000 的 9 MiB，音频起不来。需要把带早期预留补丁的 Image 装进启动槽。

## 1. 取得带补丁的 Image

> 这个 Image 现在同时带 AirSIM DSP 预留、bq256xx 3 A 充电和 FGU NTC 电流补偿补丁；PD 3 A 的
> `ump9620-tcpc.ko` 仍需从 `u30air-6.18.67-audio-candidate` 安装。后续内核适配必须同步迁移这些改动，
> 见 [charging-3a.md](charging-3a.md) 和 [ntc-compensation.md](ntc-compensation.md)。NTC 切换与拔插尖峰由
> 0041–0043（settle-hold、厂商 10 点平均、online 变化保持）处理，并已做实机拔插验证，见
> [修复记录](ntc-fix-2026-12-19.md)。

Actions 产物 `u30air-6.18.67-early-dsp-kernel-candidate` 里是裸 `Image`（未加 LK 前缀），并附 `SHA256SUMS` 与 `reservation-markers.txt`（两行标记）。

## 2. 合成内核 bundle

`mu300-update boot` 需要官方 bundle 的其余部分（通用 ramdisk、模块、元数据）。只替换其中的 `./Image`：

```sh
# 官方 bundle：mu300-kernel-6.18.tar.gz（v2026.12.08.1）
tar -xzf mu300-kernel-6.18.tar.gz -C kb
# 官方 bundle 的 Image = 0x180000 的 LK stub + 裸 Image；
# 取 stub，接上我们构建的裸 Image
head -c 1572864 kb/Image > kb/Image.new
cat Image >> kb/Image.new
mv kb/Image.new kb/Image
(cd kb && tar -czf ../mu300-kernel-6.18-dsp.tar.gz ./*)
```

校验：替换后 `./Image` 的头部应与官方一致（`text_offset 0x80000`、`image_size 0x1890000`、`flags 0x0a`），文件大小相同。

## 3. 用官方更新器安装

```sh
MU300_KERNEL_BUNDLE=/tmp/mu300-kernel-6.18-dsp.tar.gz mu300-update boot
```

它会校验启动槽、AVB footer、bundle 设备与空间，写入启动镜像并安装模块，最后提示重启。启动槽已武装（5 次失败回退 Android）。

## 4. 重启后验证预留

```sh
uname -r                                   # 6.18.67
dmesg | grep "AirSIM DSP"                  # AirSIM DSP: reserved 9 MiB at 0xaf700000
```

## 5. 部署音频模块与预留服务

打补丁的 PD 模块（`ump9620-tcpc.ko`，PD 3 A 请求）来自 `u30air-6.18.67-audio-candidate`，不是 Image；按
[charging-3a.md](charging-3a.md) 装到 `/lib/modules/6.18.67/` 并重启。未装它时 PD 仍只请求 5 V/2 A。

```sh
# 模块产物：6.18.67-audio-modules.tar.gz -> trial/modules/6.18.67
# 同一产物里还有 ump9620-tcpc.ko（PD 3 A），按 docs/charging-3a.md 安装
tar -xzf 6.18.67-audio-modules.tar.gz -C /tmp/m
mkdir -p /mnt/mu300-disk/extra/airsim-audio-618-trial/modules/6.18.67
cp -a /tmp/m/modules/. /mnt/mu300-disk/extra/airsim-audio-618-trial/modules/6.18.67/
```

开机加载预留模块（S97，早于 AirSIM 的 S98）：

```sh
cat > /etc/init.d/airsim-618-reserve <<'EOF'
#!/bin/sh /etc/rc.common
START=97
STOP=10
start() {
	[ "$(uname -r)" = 6.18.67 ] || return 0
	[ -d /sys/module/audio_reserve ] && return 0
	t=/mnt/mu300-disk/extra/airsim-audio-618-trial
	[ -x "$t/bin/mu300-audio-dsp" ] || return 0
	"$t/bin/mu300-audio-dsp" reserve >/tmp/airsim-618-reserve.log 2>&1
}
boot() { start; }
EOF
chmod 755 /etc/init.d/airsim-618-reserve
/etc/init.d/airsim-618-reserve enable
```

内核已提前保留内存，模块晚加载同样是 `missing=0`。

## 6. 应用 AirSIM 适配

```sh
sh scripts/apply-r29-6.18.sh
```

## 7. 验证与回退

2026-12-16：在 AirSIM R30、内核 6.18.67 上由用户实拨测试确认双向通话正常；`audio_available` 为 `true`。

```sh
/usr/lib/airsim/audio-setup --verify-service
wget -qO- http://127.0.0.1:7581/status | jsonfilter -e @.audio_available
```

回退内核：`mu300-update rollback-boot`；连续 5 次启动失败会自动回 Android，`/mnt/mu300-disk/boot/prev.body` 保留上一份启动镜像。
