#!/usr/bin/env python3
"""Expose the CS42L45 line-out while its jack is in stereo line-out mode."""

import json
import re
import selectors
import subprocess
import time


CARD = "hw:sofsoundwire"
MODE_CONTROL = "cs42l45 GE 35 Selected Mode"
MODE_EVENT = f",{MODE_CONTROL},0) VALUE".encode()
HEADPHONES = "alsa_output.pci-0000_00_1f.3-platform-sof_sdw.HiFi__Headphones__sink"
CHECK_INTERVAL = 10


def line_out_selected():
    result = subprocess.run(
        ["/usr/bin/amixer", "-D", CARD, "cget", f"iface=MIXER,name='{MODE_CONTROL}'"],
        capture_output=True, text=True, check=True, timeout=5,
    )
    line_out = re.search(r"^  ; Item #(\d+) 'LineOut Stereo'$", result.stdout, re.M)
    selected = re.search(r"^  : values=(\d+)$", result.stdout, re.M)
    if not line_out or not selected:
        raise RuntimeError("Cannot read the CS42L45 selected jack mode")
    return selected[1] == line_out[1]


def start_line_out():
    result = subprocess.run(
        ["/usr/bin/pw-dump", HEADPHONES],
        capture_output=True, text=True, check=True, timeout=5,
    )
    if not json.loads(result.stdout):
        return None  # WirePlumber can publish the ALSA nodes after the service starts.

    # WirePlumber ranks built-in speakers at 712 and Bluetooth sinks at 1010.
    # Explicitly selected outputs take precedence over the session priority.
    return subprocess.Popen([
        "/usr/bin/pw-loopback", "--name", "thinkpad_line_out",
        "--channels", "2", "--channel-map", "[ FL, FR ]",
        "--playback", HEADPHONES,
        "--capture-props", '{ node.name = thinkpad_line_out '
        'node.description = "3.5 mm Line Out" media.class = Audio/Sink '
        'device.icon-name = audio-headphones priority.session = 1000 }',
        "--playback-props", '{ node.passive = true node.dont-fallback = true '
        'node.dont-reconnect = true stream.dont-remix = true }',
    ])


def stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    monitor = subprocess.Popen(
        ["/usr/bin/stdbuf", "-oL", "/usr/sbin/alsactl", "monitor", CARD],
        stdout=subprocess.PIPE, bufsize=0,
    )
    loopback = None
    pending = b""
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(monitor.stdout, selectors.EVENT_READ)
            while True:
                if line_out_selected():
                    if loopback is None or loopback.poll() is not None:
                        loopback = start_line_out()
                else:
                    stop(loopback)
                    loopback = None

                # Also reconcile after a missed event or a PipeWire reconnect.
                deadline = time.monotonic() + CHECK_INTERVAL
                while (remaining := deadline - time.monotonic()) > 0:
                    if not selector.select(remaining):
                        break
                    data = monitor.stdout.read(4096)
                    if not data:
                        raise RuntimeError("ALSA jack monitor exited")
                    *events, pending = (pending + data).split(b"\n")
                    if any(MODE_EVENT in event for event in events):
                        break
    finally:
        stop(loopback)
        stop(monitor)
        monitor.stdout.close()


if __name__ == "__main__":
    main()
