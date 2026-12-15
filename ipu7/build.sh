#!/bin/bash
# Build in temporary storage with Ubuntu packages. No root or system changes.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
umask 077
cd -- "$(dirname -- "$0")"
[[ ! -e signed/ipu7.der || ${1:-} == --check ]] || { echo "Already signed. Run repair.sh instead of rebuilding."; exit 0; }
out=$PWD
k=7.0.0-48-generic
hdr=/lib/modules/$k/build
base=/lib/modules/$k/kernel/drivers/staging/media/ipu7/intel-ipu7-isys.ko.zst
[[ $EUID != 0 && $(uname -r) == "$k" && $(cat /sys/class/dmi/id/product_name) == 21V8* ]]
[[ $(modinfo -F srcversion "$base") == BBA403B7CAFDF4F80D95AC3 && $(modinfo -n intel_ipu7_isys) == "$base" ]]
[[ $(dpkg-query -W -f='${Version}' linux-headers-"$k") == 7.0.0-48.48 ]]
grep -qw ipu7_dma_sync_sgtable "$hdr/Module.symvers"
[[ $(dpkg-query -W -f='${Version}' cpp-15-x86-64-linux-gnu) == 15.2.0-16ubuntu1 ]]
echo 'Matched Ubuntu 7.0.0-48.48, IPU7 module and build headers.'
tmp=$(mktemp -d /tmp/ipu7-build.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
cat > checksums <<'SUMS'
f830e195fd80fb933edba1ab185e476811a961bbefee87489b2d4a67921bab22  linux-source-7.0.0_7.0.0-48.48_all.deb
df0e5375c9e981b18e396c2e9ec1e359f226576a9b94a311bf07603f3ca6023a  gcc-15-x86-64-linux-gnu_15.2.0-16ubuntu1_amd64.deb
32fa5bde1891f46fd4f422e466c863fb78e834b634e1aa08211c8eea68870af5  libgcc-15-dev_15.2.0-16ubuntu1_amd64.deb
a86f39d57a32b7c919c0ad721fc2f17ab533a42fda348c8d81a4eea1577a014f  make_4.4.1-3_amd64.deb
SUMS
pkgs=(linux-source-7.0.0=7.0.0-48.48 gcc-15-x86-64-linux-gnu=15.2.0-16ubuntu1 libgcc-15-dev=15.2.0-16ubuntu1 make=4.4.1-3)
if [[ ${1:-} == --check ]]; then
    apt-get --print-uris download "${pkgs[@]}"
    exit
fi
apt-get -o Acquire::Retries=1 download "${pkgs[@]}"
sha256sum -c checksums
for pkg in *.deb; do dpkg-deb -x "$pkg" tool; done
mkdir src
python3 -I - <<'PY'
import tarfile,pathlib
paths=[p for p in pathlib.Path('tool/usr/src').rglob('linux-source-7.0.0.tar.*') if p.is_file()]
if not paths: raise SystemExit('Ubuntu source tarball missing')
with tarfile.open(paths[0],'r|*') as tar:
    for ent in tar:
        path=pathlib.PurePosixPath(ent.name)
        if not ent.isfile(): continue
        parent=path.parent.as_posix()
        if parent.endswith("drivers/staging/media/ipu7/abi"):
            dest=pathlib.Path("src/abi")
            dest.mkdir(exist_ok=True)
        elif parent.endswith("drivers/staging/media/ipu7"): dest=pathlib.Path("src")
        else: continue
        if path.suffix in ('.c','.h') or path.name=='Makefile':
            (dest/path.name).write_bytes(tar.extractfile(ent).read())
PY
q=src/ipu7-isys-queue.c
cp "$q" original.c
python3 -I "$out/sync.py" "$q"
diff -u original.c "$q" > "$out/sync.diff" || [[ $? == 1 ]]
# Build only the capture module. Leave the base IPU and PSYS drivers alone.
sed -n '/^intel-ipu7-isys-objs/,$p' src/Makefile > src/Kbuild
grep -q 'intel-ipu7-isys.o$' src/Kbuild
export PATH="$tmp/tool/usr/bin:$PATH"
export COMPILER_PATH=/usr/libexec/gcc/x86_64-linux-gnu/15
cc=$tmp/tool/usr/bin/x86_64-linux-gnu-gcc-15
make -C "$hdr" M="$tmp/src" CC="$cc" HOSTCC="$cc" -j2 modules
ko=src/intel-ipu7-isys.ko
[[ $(modinfo -F vermagic "$ko") == "$(modinfo -F vermagic "$base")" ]]
[[ $(modinfo -F name "$ko") == intel_ipu7_isys ]]
[[ $(modinfo -F alias "$ko") == "$(modinfo -F alias "$base")" ]]
nm -u "$ko" |grep -w ipu7_dma_sync_sgtable
modprobe --show-modversions "$ko" > versions
python3 -I - "$hdr/Module.symvers" <<'PY'
import sys
read=lambda f:{a[1]:int(a[0],16) for a in map(str.split,open(f)) if len(a)>1}
exports,imports=read(sys.argv[1]),read('versions')
if 'ipu7_dma_sync_sgtable' not in imports or any(exports.get(k)!=v for k,v in imports.items()):
    raise SystemExit('Module symbol version check failed')
print('Verified',len(imports),'symbol versions')
PY
install -m 600 "$ko" "$out/intel-ipu7-isys.ko"
cd "$out"
sha256sum intel-ipu7-isys.ko > build.sha256
echo 'Build checked. Stock module unchanged.'
