# Mos

One GNOME settings app for smoother scrolling on the ThinkPad. It handles two
different inputs. The touchpad gets gentler movement during a two-finger swipe.
A physical mouse wheel gets a glide that can continue after you stop turning
it. Each has its own distance and scroll-direction controls. Touchpad settings
apply to the whole GNOME session before GNOME sends input to a window.

The app targets Ubuntu 26.04 with GNOME on Wayland. It uses GTK 4 and libadwaita.

## System architecture

```mermaid
flowchart LR
    Touchpad["Built-in touchpad"] --> Libinput["libinput"]
    Libinput --> Filter["Mos touchpad filter inside GNOME Shell"]
    Filter --> Apps["Applications"]
    Wheel["Physical mouse wheel"] --> Service["Smooth Scroll Linux service"]
    Service --> VirtualWheel["Virtual high-resolution wheel"]
    VirtualWheel --> Shell["GNOME Shell"]
    Shell --> Apps
    UI["Mos settings"] -. "User settings" .-> Filter
    UI -. "Administrator approval" .-> Helper["Wheel settings helper"]
    Helper -. "System settings and service control" .-> Service
```

### Touchpad path

GNOME already gets a stream of small movements during two-finger scrolling.
The app's [touchpad filter](touchpad.c) scales the vertical and horizontal
movements separately. With smoothing enabled, it blends consecutive
same-direction samples so abrupt changes in scroll speed are less noticeable.
It preserves direction changes and the stop signal when your fingers lift.
Applications keep control of any glide after the gesture ends.

The filter loads into GNOME Shell through a systemd drop-in scoped to your
user account. Enabling it needs a new GNOME session. Once it is loaded, changing
the sliders does not require another login. This approach uses the native
scroll events GNOME already receives. It takes inspiration from [Wayland
Scroll Factor's libinput integration](https://github.com/daniel-g-carrasco/wayland-scroll-factor/blob/main/src/wsf_preload.c).
The app ships its own filter and does not require Wayland Scroll Factor.

The filter does not check which app is focused. GNOME sends the adjusted
events through its normal input routing for Wayland and XWayland windows.
Apps can still choose their own scroll distance, animation, or snapping
after they receive an event. A global factor changes the input for all
apps without requiring them to display the same number of pixels per swipe.

### Mouse-wheel path

[Smooth Scroll Linux](https://github.com/Wayne6530/smooth-scroll-linux) is the
wheel engine. It takes the discrete wheel steps from a physical mouse and
feeds a series of smaller scroll events into GNOME through a virtual input
device. Those events can keep moving the page for a short time after the last
wheel step. Some apps still render the movement in steps, depending on how
they handle high-resolution wheel events.

The ThinkPad exposes a **Mouse** input entry that belongs to the built-in
touchpad hardware. The wheel engine also sees the red TrackPoint as a pointer.
The [wheel settings helper](wheel-settings.py) adds both to the wheel service's
device exclusions. The built-in touchpad still gets smoothing through the
touchpad path above. The TrackPoint keeps GNOME's standard behavior, including
middle-button scrolling.

### Settings and privileges

| Component | Where it runs | What it controls |
| --- | --- | --- |
| [Settings app](app.py) | Your desktop account | Shows the controls, saves touchpad preferences, and changes the two native GNOME scroll-direction settings |
| [Touchpad filter](touchpad.c) | Your GNOME Shell process | Reads only two-finger scroll events on the hook it wraps and adjusts their distance and smoothing |
| [Wheel settings helper](wheel-settings.py) | Administrator, after approval | Validates the requested wheel settings, updates the system TOML, and starts or stops the wheel service |
| Smooth Scroll Linux | System service | Reads mouse input and sends high-resolution wheel events. It also reads modifier-key events for its scroll shortcuts |

The settings app itself runs as your regular user. Wheel preferences use
administrator approval because they control a system service. The helper
preserves other settings and existing per-window profiles in the TOML. When
applying this app's wheel settings, it turns off the upstream free-spin,
drag-view, auto-scroll, and direct-mode shortcuts in the global profile. If
the service fails to start, the helper restores the previous config.

The defaults below use standard XDG paths.

| Purpose | Location |
| --- | --- |
| Source and recovery instructions | This directory in ThinkPad System Maintenance |
| Touchpad preferences | `~/.config/mos-for-ubuntu/touchpad.conf` |
| GNOME session loading | `~/.config/systemd/user/org.gnome.Shell@.service.d/60-mos-for-ubuntu.conf` |
| Compiled touchpad library | `~/.local/share/mos-for-ubuntu/libmos-touchpad.so` |
| Wheel settings | `/etc/smooth-scroll/smooth-scroll.toml` |
| Installed administrator helper | `/usr/local/libexec/mos-for-ubuntu-wheel` |

## User interface design

The window follows GNOME Settings conventions. Touchpad and mouse-wheel
controls sit in separate sections so you can tell which device you are
adjusting. The **Scroll direction** section puts the two device switches side
by side in the same window. **First-time setup** appears only when the app
detects a missing backend.

| Section and control | What you see and what changes |
| --- | --- |
| **Touchpad → Enable / Disable** | The status shows whether the filter is configured. Start a new GNOME session after enabling or removing it. |
| **Vertical distance / Horizontal distance** | Vertical distance ranges from **1% to 150%**. Horizontal distance ranges from **20% to 150%**. The starting settings are **70% vertical** and **100% horizontal**. |
| **Smoothing** | Increase it to soften changes in speed during a swipe. Start at **30%**. At **0%**, the filter applies only the distance sliders. |
| **Reset** | Restores **100%** distance on each axis and **0%** smoothing. |
| **Mouse wheel → Distance per notch** | Sets the distance of one wheel step. **100%** represents one standard high-resolution wheel step. |
| **Glide braking** | Lower values let wheel movement taper off over a longer time. |
| **Apply and enable / Turn off** | Apply saves the wheel settings and checks that the service stays running before enabling it at boot. Turn off stops the service and disables it at boot. Both request administrator approval. |
| **Update helper** | Appears if the installed administrator helper differs from the source. It updates that copy without downloading the wheel package or changing the touchpad. |
| **Scroll direction** | **Natural scrolling for touchpad** and **Natural scrolling for mouse** set the directions independently using GNOME's own settings. |

Touchpad sliders apply while the filter is loaded. When an older filter still
runs after an update, values below 20% use 20% in that session. Mos keeps the
requested value and applies it after you log out and back in. The app reports
whether GNOME loaded the current filter. A malformed settings file keeps the
last valid values in that GNOME session. Moving the mouse-wheel
sliders previews the new values in the settings window. The live wheel changes
when you click **Apply and enable**. The app currently provides global controls
for each input type. It does not provide an editor for per-app profiles.

## Install and review on this ThinkPad

Open **Mos** from GNOME's app launcher. For a fresh installation, use
**Open setup** in the app or run the following from this directory.

```bash
bash install-backends.sh
```

The setup script builds the touchpad library and registers the launcher. It
also verifies the upstream Ubuntu 26.04 amd64 package against its published
SHA-256 before installation. The package starts its service once during
installation. The setup script stops it afterward so you can review the
wheel settings before enabling it.
[Ubuntu package release](https://github.com/Wayne6530/smooth-scroll-linux/releases/tag/v1.11.0)

After setup, open Mos, enable the touchpad filter, and sign out and back in.
To enable the wheel service, connect a mouse and choose **Apply and enable**.
The touchpad and a physical mouse wheel have both been tested on this ThinkPad.

## Verify global touchpad scrolling

Run `bash diagnose-scroll.sh` from your GNOME session to check whether the
current filter is loaded. Log out and back in after rebuilding the library
so GNOME loads the new version.

```bash
bash diagnose-scroll.sh --sample
```

Within 20 seconds, switch to any app and swipe vertically with two fingers.
The command reports one input sample and the adjusted output **inside GNOME**,
before the app sees it. With vertical distance at 40% and smoothing at 0%,
an input of 10 should produce an output of 4. A repeat with another window
uses the same filter. This check records a single sample only when requested
and cleans up the temporary diagnostic files when it finishes.

The local `scroll-test.html` page optionally measures browser input and page
movement. Browser measurements help explain rendering differences after the
global filter has been verified.

## Maintenance and recovery

Run `bash tests/touchpad-settings.sh` with the libinput development headers
installed to check the settings format, older filter fallback, live
reloading, and simulated scroll events.

Build just the touchpad library with `bash build-touchpad.sh`. Regenerate the
launcher with `bash install-launcher.sh` if you move the repository. Refresh the
installed wheel helper from this directory when its source changes, or use
**Update helper** in Mos and then reopen the app.

```bash
bash install-backends.sh --wheel-helper-only
```

Run the wheel regression tests with
`/usr/bin/python3 tests/wheel-settings.py`. They exercise the real helper
entry point with simulated service operations. To check the physical mouse
selected by the running service, inspect the most recent
`journalctl -b -u smooth-scroll.service` messages.

Use **Disable** in the Touchpad section and log out and back in to unload
the filter. If the desktop is unavailable, remove this app's drop-in from
a text console and reload the user service configuration before signing in.

```bash
rm -f ~/.config/systemd/user/org.gnome.Shell@.service.d/60-mos-for-ubuntu.conf
systemctl --user daemon-reload
```

Use the app's **Turn off** button or run
`sudo systemctl disable --now smooth-scroll.service` to stop wheel smoothing.
To remove the wheel backend, uninstall the `smooth-scroll` package and remove
`/usr/local/libexec/mos-for-ubuntu-wheel`.
