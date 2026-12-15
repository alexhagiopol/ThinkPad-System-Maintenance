#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ -d build ]]; then echo 'Use a clean build directory.'; exit 1; fi
bash fetch.sh
test "$(git -C downloads/libcamera rev-parse HEAD)" = df8e348d64b4932a0676256ed24f0da3ee9438bc
test "$(git -C downloads/pipewire rev-parse HEAD)" = 95da54a482b68475958bbc3fa572a9c20df0df74
mkdir -p tools
for d in downloads/*.deb; do dpkg-deb -x "$d" tools; done
source env.sh
python3 - <<'PY'
import pathlib
root=pathlib.Path("tools/usr").resolve()
for pc in root.rglob('*.pc'):
 if pc.is_symlink():continue
 pc.write_text(pc.read_text().replace("prefix=/usr\n",f"prefix={root}\n"))
for f in (root/'lib/x86_64-linux-gnu').glob('*.so*'):
 if f.is_symlink() and not f.exists():
  path=pathlib.Path('/usr/lib/x86_64-linux-gnu')/f.readlink().name
  if path.exists(): f.unlink(); f.symlink_to(path)
PY
bash setup.sh
ninja -C build -j6
meson install -C build --no-rebuild
bash plugin.sh
build/src/apps/ipa-verify/ipa_verify "$prefix/lib/libcamera/ipa/ipa_softisp.so"
