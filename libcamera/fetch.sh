#!/bin/bash
set -euo pipefail
export LC_ALL=C
umask 077
cd "$(dirname "$0")"
mkdir -p downloads
cd downloads
exec > >(tee fetch.log) 2>&1
fetch() {
  local dir=$1 tag=$2 primary=$3 fallback=$4
  if ! git -C "$dir" rev-parse --verify "refs/tags/$tag" >/dev/null 2>&1; then
     GIT_TERMINAL_PROMPT=0 git clone --depth 1 --branch "$tag" "$primary" "$dir" ||
       GIT_TERMINAL_PROMPT=0 git clone --depth 1 --branch "$tag" "$fallback" "$dir"
  fi
  git -C "$dir" rev-parse "refs/tags/$tag^{commit}"
}
deps=(g++ make meson ninja-build pkg-config python3-ply libyaml-dev libudev-dev libssl-dev libevent-dev libdrm-dev libegl-dev libgles-dev libepoxy-dev libspa-0.2-dev libpipewire-0.3-dev libyuv-dev libgbm-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev)
apt-get --no-install-recommends --no-remove -s install "${deps[@]}" > plan
mapfile -t packages < <(awk '/^Inst /{print $2}' plan)
if (( ${#packages[@]} )); then apt-get -o Acquire::Retries=2 download "${packages[@]}"; fi
fetch libcamera v0.8.0 https://gitlab.freedesktop.org/camera/libcamera.git https://github.com/libcamera-org/libcamera.git
fetch pipewire 1.6.2 https://gitlab.freedesktop.org/pipewire/pipewire.git https://github.com/PipeWire/pipewire.git
echo "Camera sources ready."
