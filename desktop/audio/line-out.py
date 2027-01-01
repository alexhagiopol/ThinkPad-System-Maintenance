#!/usr/bin/env python3
"""Expose the CS42L45 line-out while its jack is in stereo line-out mode."""

import json
import logging
import re
import selectors
import signal
import subprocess
import time


CARD = "hw:sofsoundwire"
MODE_CONTROL = "cs42l45 GE 35 Selected Mode"
MODE_EVENT = f",{MODE_CONTROL},0) VALUE".encode()
ANALOG_PCM = f"{CARD},0"
SINK_NAME = "thinkpad_line_out"
PLAYBACK_NAME = f"output.{SINK_NAME}"
STEREO_CHANNELS = {("FL", "FL"), ("FR", "FR")}
CHECK_INTERVAL = 10
RETRY_INTERVAL = 2
LINK_TIMEOUT = 4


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


def pipewire_graph():
    result = subprocess.run(
        ["/usr/bin/pw-dump", "--no-colors"],
        capture_output=True, text=True, check=True, timeout=5,
    )
    return json.loads(result.stdout)


def objects(graph, kind):
    return (entry for entry in graph if entry["type"] == f"PipeWire:Interface:{kind}")


def analog_target(graph):
    routes = {
        (device["id"], pcm)
        for device in objects(graph, "Device")
        for route in device.get("info", {}).get("params", {}).get("EnumRoute", [])
        if route.get("direction") == "Output" and route.get("available") == "yes"
        for pcm in route.get("devices", [])
    }
    candidates = []
    for node in objects(graph, "Node"):
        info = node.get("info", {})
        props = info.get("props", {})
        if (props.get("media.class") != "Audio/Sink" or props.get("api.alsa.path") != ANALOG_PCM
                or props.get("api.alsa.open.ucm") not in (True, "true")
                or info.get("state") == "error"):
            continue
        if (props.get("device.id"), props.get("card.profile.device")) in routes:
            # The desktop already has a native route for this jack mode.
            return None, True
        if props.get("object.serial") is not None:
            candidates.append(node)
    return (candidates[0] if len(candidates) == 1 else None), False


def stereo_linked(graph, target):
    sink_ids = []
    playback_ids = []
    for node in objects(graph, "Node"):
        name = node.get("info", {}).get("props", {}).get("node.name")
        if name == SINK_NAME:
            sink_ids.append(node["id"])
        elif name == PLAYBACK_NAME:
            playback_ids.append(node["id"])
    if len(sink_ids) != 1 or len(playback_ids) != 1:
        return False
    playback_id = playback_ids[0]
    channels = {
        port["id"]: port.get("info", {}).get("props", {}).get("audio.channel")
        for port in objects(graph, "Port")
    }
    linked = []
    for link in objects(graph, "Link"):
        info = link.get("info", {})
        if info.get("output-node-id") != playback_id:
            continue
        if info.get("input-node-id") != target["id"] or info.get("state") not in ("paused", "active"):
            return False
        linked.append((channels.get(info.get("output-port-id")), channels.get(info.get("input-port-id"))))
    return len(linked) == len(STEREO_CHANNELS) and set(linked) == STEREO_CHANNELS


def start_line_out(serial):
    # WirePlumber ranks built-in speakers at 712 and Bluetooth sinks at 1010.
    # Explicitly selected outputs take precedence over the session priority.
    return subprocess.Popen([
        "/usr/bin/pw-loopback", "--name", SINK_NAME,
        "--channels", "2", "--channel-map", "[ FL, FR ]",
        "--playback", str(serial),
        "--capture-props", f'{{ node.name = {SINK_NAME} '
        'node.description = "3.5 mm Line Out" media.class = Audio/Sink '
        'device.icon-name = audio-headphones priority.session = 1000 }',
        "--playback-props", '{ node.passive = true node.dont-fallback = true '
        'node.dont-reconnect = true node.dont-move = true stream.dont-remix = true }',
    ])


def stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class LineOut:
    def __init__(self):
        self.process = None
        self.serial = None
        self.link_deadline = 0
        self.last_error = None

    def close(self):
        stop(self.process)
        self.process = None
        self.serial = None

    def reconcile(self):
        try:
            delay = self._reconcile()
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as error:
            self.close()
            # Avoid repeating the full error on every retry during an outage.
            failure = (type(error), getattr(error, "cmd", None))
            if self.last_error != failure:
                logging.warning("Line-out unavailable, retrying: %s", error)
            self.last_error = failure
            return RETRY_INTERVAL
        self.last_error = None
        return delay

    def _reconcile(self):
        if not line_out_selected():
            self.close()
            return CHECK_INTERVAL

        graph = pipewire_graph()
        target, native_route = analog_target(graph)
        if target is None:
            self.close()
            return CHECK_INTERVAL if native_route else RETRY_INTERVAL

        serial = target["info"]["props"]["object.serial"]
        if self.process is not None and self.process.poll() is None and self.serial == serial:
            if stereo_linked(graph, target):
                return CHECK_INTERVAL
            if time.monotonic() < self.link_deadline:
                return RETRY_INTERVAL

        self.close()
        self.process = start_line_out(serial)
        self.serial = serial
        self.link_deadline = time.monotonic() + LINK_TIMEOUT
        return RETRY_INTERVAL


def main():
    def handle_sigterm(signum, frame):
        raise SystemExit(0)

    previous_sigterm = signal.signal(signal.SIGTERM, handle_sigterm)
    monitor = subprocess.Popen(
        ["/usr/bin/stdbuf", "-oL", "/usr/sbin/alsactl", "monitor", CARD],
        stdout=subprocess.PIPE, bufsize=0,
    )
    line_out = LineOut()
    pending = b""
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(monitor.stdout, selectors.EVENT_READ)
            while True:
                # Also reconcile after a missed event or a PipeWire reconnect.
                deadline = time.monotonic() + line_out.reconcile()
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
        signal.signal(signal.SIGTERM, previous_sigterm)
        line_out.close()
        stop(monitor)
        monitor.stdout.close()


if __name__ == "__main__":
    main()
