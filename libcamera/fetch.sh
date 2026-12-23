#!/bin/bash
set -euo pipefail
export LC_ALL=C
umask 077
cd "$(dirname "$0")"
mkdir -p downloads
cd downloads
exec > >(tee fetch.log) 2>&1
deps=(g++ make meson ninja-build pkg-config python3-ply libyaml-dev libudev-dev libssl-dev libevent-dev libdrm-dev libegl-dev libgles-dev libepoxy-dev libspa-0.2-dev libpipewire-0.3-dev libyuv-dev libgbm-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev)
apt-get --no-install-recommends --no-remove -s install "${deps[@]}" > plan
mapfile -t packages < <(awk '/^Inst /{print $2}' plan)
if (( ${#packages[@]} )); then apt-get -o Acquire::Retries=2 download "${packages[@]}"; fi
GIT_TERMINAL_PROMPT=0 git submodule update --init -- libcamera pipewire
git submodule status -- libcamera pipewire
echo "Camera sources ready."
