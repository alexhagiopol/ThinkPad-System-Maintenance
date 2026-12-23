#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
test "$EUID" -ne 0 || { echo 'Run this from your desktop terminal without sudo.' >&2; exit 1; }
. /etc/os-release
test "$ID:$VERSION_ID:$(dpkg --print-architecture)" = ubuntu:26.04:amd64 || {
    echo 'The bundled package selection is for Ubuntu 26.04 amd64.' >&2
    exit 1
}
install_wheel_helper() {
    sudo install -D -m 0755 -o root -g root -- wheel-settings.py /usr/local/libexec/mos-for-ubuntu-wheel
}

case ${1:-} in
    --wheel-helper-only)
        test "$#" -eq 1
        dpkg-query -W -f='${db:Status-Status}\n' smooth-scroll 2>/dev/null | grep -qx installed || {
            echo 'Run the full setup first to install Smooth Scroll Linux.' >&2
            exit 1
        }
        install_wheel_helper
        echo 'Wheel helper updated. Reopen Mos to apply your wheel settings.'
        exit
        ;;
    '') test "$#" -eq 0 ;;
    *) echo 'Usage: bash install-backends.sh [--wheel-helper-only]' >&2; exit 2 ;;
esac

if ! command -v cc >/dev/null; then sudo apt install gcc; fi
bash build-touchpad.sh
bash install-launcher.sh
sudo -v
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
if ! dpkg-query -W -f='${db:Status-Status}\n' smooth-scroll 2>/dev/null | grep -qx installed; then
    work=$(mktemp -d /tmp/mos-for-ubuntu.XXXXXX)
    trap 'rm -rf -- "$work"' EXIT
    package=smooth-scroll-1.11.0-ubuntu26.04_amd64.deb
    curl --fail --location --proto '=https' --proto-redir '=https' --retry 2 --output "$work/$package" \
        "https://github.com/Wayne6530/smooth-scroll-linux/releases/download/v1.11.0/$package"
    (
        cd "$work"
        printf '%s  %s\n' 9a99eb699e0df8eeb72baa8dfadc3d72e20f36420274163176f150c1442d97b2 "$package" | sha256sum --check
    )
    test "$(dpkg-deb -f "$work/$package" Package)" = smooth-scroll
    test "$(dpkg-deb -f "$work/$package" Architecture)" = amd64
    # Keep apt's download user able to read the verified package.
    chmod 0755 "$work"
    chmod 0644 "$work/$package"
    sudo apt install "$work/$package"
    sudo systemctl disable --now smooth-scroll.service
fi
install_wheel_helper
echo 'Open Mos from the app launcher.'
