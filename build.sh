#!/usr/bin/env bash
set -euo pipefail

release=v2026.11.02.1
kernel=6.18.60
series=6.18
kernel_commit=041819a4c75e9244fa42e1e405212f8d61e5fed5
audio_commit=f90c9767b2c6a565a54cff48a34e3267e1e091d9
bundle_hash=64893b185c5717b3c40699ab4863fb1f291a0e03eb869d50fdcf05a78014e130
config_hash=233c7a622e7e198bf968c610df69a35ac3da7edd908318f958ac2f341791d4b5
sipc_hash=4971e1b48f4190205829cea6827f50567d2b339b977bcb755a2d52575b669a04

root=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
volume=$(docker volume create)
cleanup() {
    docker volume rm "$volume" >/dev/null
}
trap cleanup EXIT

checkout() {
    local repo=$1 commit=$2 directory=$3
    git init -q "$directory"
    git -C "$directory" fetch --depth=1 "https://github.com/$repo.git" "$commit"
    git -C "$directory" checkout --detach FETCH_HEAD
    test "$(git -C "$directory" rev-parse HEAD)" = "$commit"
}

checkout dikeckaan/mu300-linux "$kernel_commit" "$work/linux"
checkout heyzg/mu300-audio "$audio_commit" "$work/audio"
bundle="$work/kernel.tar.gz"
curl --fail --location --retry 3 \
    "https://github.com/dikeckaan/mu300-linux/releases/download/$release/mu300-kernel-$series.tar.gz" \
    --output "$bundle"
echo "$bundle_hash  $bundle" | sha256sum --check
tar -tf "$bundle" > "$work/bundle-files"
reference=$(grep -E '(^|/)sipc-core[.]ko$' "$work/bundle-files")
tar -xOf "$bundle" "$reference" > "$work/sipc-core.ko"
echo "$sipc_hash  $work/sipc-core.ko" | sha256sum --check

docker build -t mu300-mainline-build "$work/linux/upstream"
docker run --rm -e KV="$kernel" -v "$volume:/src" \
    -v "$work/linux/upstream:/work" mu300-mainline-build bash /work/build.sh
docker run --rm -e KV="$kernel" -v "$volume:/src" \
    -v "$work/linux/upstream:/work" mu300-mainline-build bash /work/build-modules.sh

mkdir -p "$work/kit"
docker run --rm -v "$volume:/src" -v "$work/linux:/m:ro" \
    -v "$work/audio:/audio:ro" -v "$work/kit:/out" \
    -v "$work/sipc-core.ko:/reference/sipc-core.ko:ro" \
    -e RELEASE_SIPC_CORE=/reference/sipc-core.ko mu300-mainline-build \
    bash /audio/kernel/kits/make-kit-mainline.sh "$kernel" "$series" "$release"

kit="$work/kit/kit-$series.tar.xz"
tar -xOf "$kit" "kit-$series/KIT" > "$work/KIT"
grep -Fx "KREL=$kernel" "$work/KIT"
grep -Fx "CONFIG=$config_hash" "$work/KIT"
kit_hash=$(sha256sum "$kit" | cut -d' ' -f1)
printf '%s %s %s %s %s\n' "$series" "$kernel" "$config_hash" "$kit_hash" "$release" \
    > "$work/audio/kernel/kits/kits.lock"

mkdir -p "$root/dist"
KIT_DIR="$work/kit" bash "$work/audio/kernel/build.sh" "$series" "$work/modules"
grep -Fx "CONFIG=$config_hash" "$work/modules/KERNEL"
tar -czf "$root/dist/6.18.60-audio-modules.tar.gz" -C "$work" modules
cp "$work/KIT" "$root/dist/KIT"
(
    cd "$root/dist"
    sha256sum 6.18.60-audio-modules.tar.gz KIT > SHA256SUMS
)
