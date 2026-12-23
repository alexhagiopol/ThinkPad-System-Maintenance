# ThinkPad IMX471 camera

This account uses libcamera v0.8.0 under ~/.local/opt/thinkpad-libcamera-0.8.0 with the PipeWire 1.6.2 camera plugin rebuilt for that version. Ubuntu updates do not maintain these local binaries. Recheck compatibility after PipeWire upgrades.

The two 60-camera-08.conf files in ~/.config/systemd/user select this camera plugin for PipeWire and WirePlumber. The other plugins come from Ubuntu. Direct libcamera clients still use Ubuntu's libraries. The profile at ~/.config/libcamera/ipa/softisp/imx471.yaml started as a copy of the simple profile.

Close camera clients and calls before changing versions. Audio pauses briefly.

To restore the Ubuntu camera plugin, run

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/switch.sh rollback

To re-enable the local build, run

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/switch.sh enable

Use `rebuild-system.sh` with the build dependencies in the main recovery guide.
It verifies the rebuilt library and plugin before replacing the active installation
and saves the previous build. Close camera clients before running the rebuild.
Switching versions requires no rebuild. If a service restart fails during the
switch, the script restores the previous drop-ins.

### Camera brightness and color

For a brighter image with stronger color in all apps using the PipeWire camera, close camera apps and calls, then run the following in your desktop session. Audio pauses briefly.

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/tuning/select.sh vivid

Compared with `brighter`, `vivid` raises the automatic luminance target from 0.20 to 0.25 and increases chroma by 14% in the color matrix. The highlight limit still applies. Compare skin tones and bright backgrounds under the same lighting. To restore the previous profile, run

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/tuning/select.sh brighter

If faces still look dark, try the indoor profile. It keeps the vivid color settings, raises the luminance target to 0.35, and bases the exposure ceiling on the 85th–93rd percentiles instead of the 95th–98th. Small bright areas such as windows may lose detail. Run the following with calls and camera apps closed. To revert, replace `indoor` with `vivid`.

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/tuning/select.sh indoor

If the indoor profile still looks dark, `lift` scales its color matrix by 1.5 before gamma correction. This boosts dark and midtone detail independently of automatic exposure, but can make noise and clipped highlights more visible. Close camera apps and calls before switching. Replace `lift` with `indoor` to undo the boost.

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/tuning/select.sh lift

For a blue cast and dark corners, `warm` adjusts the red, green and blue output of `lift` and applies radial lens shading correction. The estimated gain rises from 1.0 at the center to 1.70 at the corners before gamma correction. These are trial values for indoor lighting. Check an evenly lit neutral wall for a color cast and bright edges. Close camera apps and calls before switching. Replace `warm` with `lift` to undo both changes.

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/tuning/select.sh warm
