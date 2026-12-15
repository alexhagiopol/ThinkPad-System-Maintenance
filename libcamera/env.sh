set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root=$PWD
prefix="$HOME/.local/opt/thinkpad-libcamera-0.8.0"
tool="$root/tools/usr"
arch=x86_64-linux-gnu
export PATH="$tool/bin:/usr/bin:/bin"
export PYTHONPATH="$tool/lib/python3/dist-packages"
export LD_LIBRARY_PATH="$tool/lib/$arch"
export COMPILER_PATH="$tool/libexec/gcc/$arch/15:/usr/libexec/gcc/$arch/15"
export LIBRARY_PATH="$tool/lib/gcc/$arch/15:$tool/lib/$arch"
export PKG_CONFIG_PATH="$tool/lib/$arch/pkgconfig:$tool/share/pkgconfig"
export CC="$tool/bin/gcc"
export CXX="$tool/bin/g++"
export CPLUS_INCLUDE_PATH="$tool/include/c++/15:$tool/include/$arch/c++/15:$tool/include/c++/15/backward"
export C_INCLUDE_PATH="$tool/include:$tool/include/$arch"
export CPLUS_INCLUDE_PATH="$CPLUS_INCLUDE_PATH:$C_INCLUDE_PATH"
