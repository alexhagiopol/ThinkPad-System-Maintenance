source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
d=$root/downloads/pipewire/spa/plugins/libcamera
mkdir -p plugin
cd plugin
opt=(-DCameraLocationFront=LocationFront -DCameraLocationBack=LocationBack -DCameraLocationExternal=LocationExternal -O2 -fPIC -D_GNU_SOURCE -I"$tool/include/spa-0.2" -I"$prefix/include/libcamera" -pthread)
"$CC" "${opt[@]}" -c "$d/libcamera.c"
for f in "$d"/*.cpp; do "$CXX" -include libcamera/base/span.h -std=gnu++20 "${opt[@]}" -c "$f"; done
"$CXX" -o libspa-libcamera.so -shared -pthread -Wl,-z,defs,-z,relro,-z,now -Wl,-rpath,"$prefix/lib" *.o -L"$prefix/lib" -lcamera -lcamera-base
install -Dm755 libspa-libcamera.so "$prefix/spa-0.2/libcamera/libspa-libcamera.so"
