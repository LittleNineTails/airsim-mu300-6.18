#!/bin/sh
# Apply the AirSIM R29 + MU-300 Linux 6.18.60 audio adaptation.
#
# Preconditions (checked below):
#   - kernel 6.18.60 with the early DSP reservation (audio_reserve missing=0)
#   - AirSIM 0.1.0-r29 installed
#   - /mnt/mu300-disk/extra/airsim-audio-618-trial staged by the R28 procedure
#
# What it does:
#   1. replaces /usr/lib/airsim/audio-preflight with the 6.18-aware guard
#   2. recreates the audio extension dir the R29 state machine expects
#   3. runs audio-setup --resume, enables and restarts AirSIM
#
# Re-running is safe: the preflight backup is only made once.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
patch=${PATCH:-$here/audio-preflight.6.18-series}
trial=/mnt/mu300-disk/extra/airsim-audio-618-trial
ext=/mnt/mu300-disk/extra/airsim-audio

die() { echo "apply-r29-6.18: $*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die 'root required'
case "$(uname -r)" in
6.18.60 | 6.18.67) ;;
*) die 'kernel 6.18.60 or 6.18.67 required' ;;
esac
[ -f "$patch" ] || die "missing patch file $patch"
[ "$(cat /usr/lib/airsim/VERSION 2>/dev/null)" = 0.1.0-r29 ] \
	|| [ "$(cat /usr/lib/airsim/VERSION 2>/dev/null)" = 0.1.0-r30 ] \
	|| die 'AirSIM 0.1.0-r29 or 0.1.0-r30 required'
[ -d "$trial/modules/$(uname -r)" ] || die '6.18 audio trial modules are not staged for this kernel'
[ "$(cat /sys/module/audio_reserve/parameters/missing 2>/dev/null)" = 0 ] || die 'DSP memory reservation incomplete'
[ "$(cat /sys/module/audio_reserve/parameters/ranges 2>/dev/null)" = '0xaf700000,0x300000;0xafa00000,0x600000' ] \
	|| die 'DSP memory reservation ranges differ'

# 1. preflight guard
if ! grep -q '6\.18\.' /usr/lib/airsim/audio-preflight; then
	[ -f /usr/lib/airsim/audio-preflight.orig-r29 ] \
		|| cp -p /usr/lib/airsim/audio-preflight /usr/lib/airsim/audio-preflight.orig-r29
	cp -p "$patch" /usr/lib/airsim/audio-preflight
	chmod 755 /usr/lib/airsim/audio-preflight
	echo 'audio-preflight: patched for 6.18.60'
else
	echo 'audio-preflight: already patched'
fi

# 2. the R29 complete-install state machine requires the extension directory
if [ ! -d "$ext" ]; then
	mkdir -p "$ext"
	tar -xzf /usr/lib/airsim/deps/airsim-audio-0.1.0-r16.tar.gz -C "$ext"
	echo "audio extension: staged in $ext"
fi

# 3. prepare, enable, start
/usr/lib/airsim/audio-setup --resume
uci set airsim.main.enabled=1
uci commit airsim
/etc/init.d/airsim restart
sleep 3
/usr/lib/airsim/audio-setup --verify-service
echo 'R29 + 6.18.60 adaptation applied.'
