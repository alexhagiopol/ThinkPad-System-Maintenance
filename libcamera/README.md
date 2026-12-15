# ThinkPad IMX471 camera

This account uses libcamera v0.8.0 under ~/.local/opt/thinkpad-libcamera-0.8.0 with the PipeWire 1.6.2 camera plugin rebuilt for that version. Ubuntu updates do not maintain these local binaries. Recheck compatibility after PipeWire upgrades.

The two 60-camera-08.conf files in ~/.config/systemd/user select this camera plugin for PipeWire and WirePlumber. The other plugins come from Ubuntu. Direct libcamera clients still use Ubuntu's libraries. The profile at ~/.config/libcamera/ipa/softisp/imx471.yaml started as a copy of the simple profile.

Close camera clients and calls before changing versions. Audio pauses briefly.

To restore the Ubuntu camera plugin, run

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/switch.sh rollback

To re-enable the local build, run

    bash ~/projects/ThinkPad-System-Maintenance/libcamera/switch.sh enable

The rebuild.sh script records the build steps for this machine. Switching versions requires no rebuild.
