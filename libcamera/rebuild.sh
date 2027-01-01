#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ $EUID != 0 ]] || { echo 'Run the camera build as your desktop user.' >&2; exit 1; }
if [[ -e build || -e plugin ]]; then
    printf 'Move the previous build and plugin directories aside before rebuilding.\n' >&2
    exit 1
fi
bash fetch.sh
test "$(git -C downloads/libcamera rev-parse HEAD)" = df8e348d64b4932a0676256ed24f0da3ee9438bc
test "$(git -C downloads/pipewire rev-parse HEAD)" = 95da54a482b68475958bbc3fa572a9c20df0df74
mkdir -p tools
shopt -s nullglob
for d in downloads/*.deb; do dpkg-deb -x "$d" tools; done
shopt -u nullglob
source env.sh
if [[ ! -x $CC || ! -x $CXX ]]; then
    printf 'The extracted toolchain is incomplete. With the build dependencies installed, run bash rebuild-system.sh.\n' >&2
    exit 1
fi
python3 - <<'PY'
import pathlib
root=pathlib.Path("tools/usr").resolve()
if root.is_dir():
 for pc in root.rglob('*.pc'):
  if pc.is_symlink():continue
  pc.write_text(pc.read_text().replace("prefix=/usr\n",f"prefix={root}\n"))
 for f in (root/'lib/x86_64-linux-gnu').glob('*.so*'):
  if f.is_symlink() and not f.exists():
   path=pathlib.Path('/usr/lib/x86_64-linux-gnu')/f.readlink().name
   if path.exists(): f.unlink(); f.symlink_to(path)
PY
test "$(pkg-config --modversion libpipewire-0.3)" = 1.6.2
bash setup.sh
ninja -C build -j6
bash install-build.sh
