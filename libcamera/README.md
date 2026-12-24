# ThinkPad IMX471 camera

PipeWire 1.6.2 and WirePlumber load the local camera plugin through their `60-camera-08.conf` service drop-ins. The plugin uses libcamera 0.8.0 under `~/.local/opt/thinkpad-libcamera-0.8.0`. Ubuntu updates do not maintain these local binaries. Check `pipewire --version` after upgrades. Direct libcamera clients still use Ubuntu’s libraries.

## Active profile

The [warm-highlights profile](tuning/warm-highlights.yaml) is installed at `~/.config/libcamera/ipa/softisp/imx471.yaml`. It retains the color balance and lens shading correction of `warm`. Lower gain and tighter exposure limits help preserve highlight detail. Compare your face and a bright textured surface in the same frame.

| Setting | `warm` | `warm-highlights` |
|---|---:|---:|
| Brightness multiplier before gamma correction | 1.5 | 1.2 |
| Relative luminance target | 0.35 | 0.25 |
| Percentiles used for the upper exposure constraint | 85–93 | 97–99.8 |
| Upper luminance target | 0.93 | 0.80 |
| Estimated corner gain | 1.70 | 1.70 |

**Close camera apps, finish calls and pause playback first.** Both the profile selector and the plugin switch restart PipeWire and WirePlumber. This can stop playback until you resume it manually. Append `--stage` to either command to defer activation until the next login.

From the project root, select the current profile with

```bash
bash libcamera/tuning/select.sh warm-highlights
```

If faces look too dark, use `bash libcamera/tuning/select.sh warm`. The [tuning directory](tuning/) also contains `original`, `highlights`, `balanced`, `brighter`, `vivid`, `indoor` and `lift`. The selector preserves unrecognized local edits. For a fresh install, follow the [recovery steps](../README.md#6-restore-camera-processing-and-tuning).

## Camera plugin

To use Ubuntu’s stock plugin, run

```bash
bash libcamera/switch.sh rollback
```

To re-enable the local plugin, run

```bash
bash libcamera/switch.sh enable
```

Switching plugins needs no rebuild. If a restart fails, the switch restores the previous service drop-ins. When rebuilding, `rebuild-system.sh` verifies the staged library and plugin and saves the previous installation.

The kernel capture fix is independent of the plugin. If motion leaves fragments of earlier frames on both pipelines, check the [IPU7 driver](../ipu7/README.txt).
