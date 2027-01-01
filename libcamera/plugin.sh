#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
d=$root/downloads/pipewire/spa/plugins/libcamera
install_prefix="${DESTDIR:-}$prefix"
mkdir -p plugin
cd plugin
opt=(-DCameraLocationFront=LocationFront -DCameraLocationBack=LocationBack -DCameraLocationExternal=LocationExternal -O2 -fPIC -D_GNU_SOURCE -I"$tool/include/spa-0.2" -I"$install_prefix/include/libcamera" -pthread)
if [[ $tool != /usr ]]; then
    opt+=(-I/usr/include/spa-0.2)
fi
"$CC" "${opt[@]}" -c "$d/libcamera.c"
objects=(libcamera.o)
for f in "$d"/*.cpp; do
    object=$(basename -- "${f%.cpp}").o
    "$CXX" -include libcamera/base/span.h -std=gnu++20 "${opt[@]}" -c "$f" -o "$object"
    objects+=("$object")
done
"$CXX" -o libspa-libcamera.so -shared -pthread -Wl,-z,defs,-z,relro,-z,now \
    -Wl,-rpath,"$prefix/lib" -Wl,-rpath-link,"$install_prefix/lib" "${objects[@]}" \
    -L"$install_prefix/lib" -lcamera -lcamera-base
install -Dm755 libspa-libcamera.so "$install_prefix/spa-0.2/libcamera/libspa-libcamera.so"
