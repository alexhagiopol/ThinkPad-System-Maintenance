#!/usr/bin/env bash
# Exercise the real filter against versioned, simulated libinput events.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
test_dir=$(mktemp -d)
trap 'rm -rf -- "$test_dir"' EXIT
export XDG_DATA_HOME="$test_dir/data" XDG_CONFIG_HOME="$test_dir/config"
export XDG_RUNTIME_DIR="$test_dir/runtime"
mkdir -p "$XDG_RUNTIME_DIR"
bash build-touchpad.sh

/usr/bin/python3 -I - <<'PY'
import runpy
m = runpy.run_path("app.py", run_name="mos_regression")
for vertical in (1, 10, 19, 20, 40, 150):
    setting = m["touchpad_text"](True, vertical, 100, 10)
    legacy = tuple(map(int, setting.split()[:4]))
    assert legacy == (1, max(20, vertical), 100, 10)
    assert m["parse_touchpad"](setting) == (True, vertical, 100, 10)
assert m["parse_touchpad"]("1 10 100 10\n") == (True, 10, 100, 10)
for text in ("", "1 20", "2 20 100 0", "1 20 100 0 0", "1 20 100 0 21",
             "1 151 100 0", "1 20 19 0", "1 20 100 66", "1 20 100 0\x00",
             "1 20 100 0\n10\n", "1 20 100 0\u00a010", "1 20 100 0 10 1"):
    try:
        m["parse_touchpad"](text)
    except ValueError:
        continue
    raise AssertionError(text)
m["atomic_text"](m["TOUCHPAD"], m["touchpad_text"](True, 10, 100, 10))
assert m["read_touchpad"]() == (True, 10, 100, 10)
print("Config compatibility and UI round trip passed.")
PY

cat > "$test_dir/fixture.h" <<'C'
#include <libinput.h>
#include <stdint.h>
struct libinput_event_pointer { uint64_t time; double delta; enum libinput_event_type type; };
C
cat > "$test_dir/input.c" <<'C'
#include "fixture.h"

double libinput_event_pointer_get_scroll_value(struct libinput_event_pointer *event, enum libinput_pointer_axis axis)
{
    (void) axis;
    return event->delta;
}

struct libinput_event *libinput_event_pointer_get_base_event(struct libinput_event_pointer *event)
{
    return (void *) event;
}

struct libinput_device *libinput_event_get_device(struct libinput_event *event)
{
    (void) event;
    return (void *) 1;
}

enum libinput_event_type libinput_event_get_type(struct libinput_event *event)
{
    return ((struct libinput_event_pointer *) event)->type;
}

uint64_t libinput_event_pointer_get_time_usec(struct libinput_event_pointer *event)
{
    return event->time;
}
C
cat > "$test_dir/probe.c" <<'C'
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "fixture.h"

static void update(const char *path, const char *text)
{
    FILE *file = fopen(path, "w");
    assert(file && fputs(text, file) >= 0 && fclose(file) == 0);
}

static void expect(struct libinput_event_pointer *event, enum libinput_pointer_axis axis, double expected)
{
    assert(fabs(libinput_event_pointer_get_scroll_value(event, axis) - expected) < 0.000001);
}

int main(int argc, char *argv[])
{
    assert(argc == 2);
    const char *config = argv[1];
    enum libinput_pointer_axis v = LIBINPUT_POINTER_AXIS_SCROLL_VERTICAL;
    enum libinput_pointer_axis h = LIBINPUT_POINTER_AXIS_SCROLL_HORIZONTAL;
    struct libinput_event_pointer event = {1000000, 10, LIBINPUT_EVENT_POINTER_SCROLL_FINGER};

    /* Upgrades can be used by an old and a new filter in different sessions. */
    FILE *file = fopen(config, "r");
    unsigned enabled, fallback, horizontal, smoothing;
    assert(file && fscanf(file, "%u %u %u %u", &enabled, &fallback, &horizontal, &smoothing) == 4);
    assert(fclose(file) == 0 && enabled == 1 && fallback == 20 && horizontal == 100 && smoothing == 10);
    expect(&event, v, 1);
    expect(&event, h, 10);

    event.delta = 20;
    event.time += 10000;
    expect(&event, v, 1.9);
    expect(&event, v, 1.9);
    event.delta = 0;
    event.time += 10000;
    expect(&event, v, 0);
    event.delta = -20;
    event.time += 10000;
    expect(&event, v, -2);

    event.delta = 10;
    event.time += 300000;
    update(config, "1 20 100");
    expect(&event, v, 1);
    event.time += 300000;
    update(config, "1 20 100 10 21\n");
    expect(&event, v, 1);
    event.time += 300000;
    update(config, "1 20 100 10\n10\n");
    expect(&event, v, 1);
    event.time += 300000;
    assert(unlink(config) == 0);
    expect(&event, v, 1);

    event.time += 300000;
    update(config, "1 20 100 0 1\n");
    expect(&event, v, 0.1);
    event.time += 300000;
    update(config, "1 40 100 0\n");
    expect(&event, v, 4);
    event.type = LIBINPUT_EVENT_POINTER_SCROLL_WHEEL;
    expect(&event, v, 10);
    event.type = LIBINPUT_EVENT_POINTER_SCROLL_CONTINUOUS;
    expect(&event, v, 10);
    event.type = LIBINPUT_EVENT_POINTER_SCROLL_FINGER;
    event.time += 300000;
    update(config, "0 20 100 0 10\n");
    expect(&event, v, 10);
}
C
printf 'LIBINPUT_1.19 { global: libinput_event_pointer_get_scroll_value; };\n' > "$test_dir/input.map"
cc -shared -fPIC -Wall -Wextra -Werror "$test_dir/input.c" \
    -Wl,--version-script="$test_dir/input.map" -o "$test_dir/libfake-input.so"
cc -Wall -Wextra -Werror "$test_dir/probe.c" -L "$test_dir" -lfake-input \
    -Wl,-rpath,"$test_dir" -o "$test_dir/gnome-shell"
printf '12345\n' > "$XDG_RUNTIME_DIR/mos-scroll-request"
LD_PRELOAD="$XDG_DATA_HOME/mos-for-ubuntu/libmos-touchpad.so" \
    "$test_dir/gnome-shell" "$XDG_CONFIG_HOME/mos-for-ubuntu/touchpad.conf"
grep -qEx '12345 [0-9]+ 1 10 10 10\.000000 1\.000000' "$XDG_RUNTIME_DIR/mos-scroll-sample"
echo 'Live reload, old-filter fallback, malformed config, smoothing, zero events, and other input paths passed.'
