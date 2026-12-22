#define _GNU_SOURCE
#include <ctype.h>
#include <dlfcn.h>
#include <inttypes.h>
#include <limits.h>
#include <math.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#if __has_include(<libinput.h>)
#include <libinput.h>
#else
/* Stable public libinput 1.19 ABI. The library is resolved at runtime. */
struct libinput_event;
struct libinput_event_pointer;
struct libinput_device;
enum libinput_pointer_axis {
    LIBINPUT_POINTER_AXIS_SCROLL_VERTICAL = 0,
    LIBINPUT_POINTER_AXIS_SCROLL_HORIZONTAL = 1,
};
enum libinput_event_type {
    LIBINPUT_EVENT_POINTER_SCROLL_FINGER = 405,
};
#endif

struct options {
    unsigned enabled;
    unsigned vertical;
    unsigned horizontal;
    unsigned smoothing;
};

struct axis_state {
    struct libinput_event_pointer *event;
    uint64_t timestamp;
    double raw;
    double value;
};

struct device_state {
    struct libinput_device *device;
    uint64_t last_used;
    struct axis_state axes[2];
};

static struct options settings = {0, 100, 100, 0};
static struct device_state devices[8];
static uint64_t config_check;
static char config_path[PATH_MAX];
static char probe_path[PATH_MAX];
static char sample_path[PATH_MAX];
static uint64_t probe_request;
static uint64_t sampled_request;
static bool gnome_shell;
static pthread_once_t initialized = PTHREAD_ONCE_INIT;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static double (*original)(struct libinput_event_pointer *, enum libinput_pointer_axis);
static struct libinput_event *(*base_event)(struct libinput_event_pointer *);
static struct libinput_device *(*event_device)(struct libinput_event *);
static enum libinput_event_type (*event_type)(struct libinput_event *);
static uint64_t (*event_time)(struct libinput_event_pointer *);

static bool running_in_shell(void)
{
    char exe[PATH_MAX];
    ssize_t length = readlink("/proc/self/exe", exe, sizeof exe - 1);
    if (length < 1)
        return false;
    exe[length] = '\0';
    const char *name = strrchr(exe, '/');
    return name && strcmp(name + 1, "gnome-shell") == 0;
}

__attribute__((constructor)) static void limit_preload_inheritance(void)
{
    Dl_info library;
    const char *preload = getenv("LD_PRELOAD");
    if (running_in_shell() && preload && dladdr((void *)limit_preload_inheritance, &library)
            && !strcmp(preload, library.dli_fname))
        unsetenv("LD_PRELOAD");
}

static void initialize(void)
{
    original = dlsym(RTLD_NEXT, "libinput_event_pointer_get_scroll_value");
    gnome_shell = running_in_shell();
    if (!gnome_shell)
        return;
    base_event = dlsym(RTLD_NEXT, "libinput_event_pointer_get_base_event");
    event_device = dlsym(RTLD_NEXT, "libinput_event_get_device");
    event_type = dlsym(RTLD_NEXT, "libinput_event_get_type");
    event_time = dlsym(RTLD_NEXT, "libinput_event_pointer_get_time_usec");
    gnome_shell = base_event && event_device && event_type && event_time;
    const char *config = getenv("XDG_CONFIG_HOME");
    const char *home = getenv("HOME");
    int count = 0;
    if (config && config[0] == '/')
        count = snprintf(config_path, sizeof config_path, "%s/mos-for-ubuntu/touchpad.conf", config);
    else if (home && home[0] == '/')
        count = snprintf(config_path, sizeof config_path, "%s/.config/mos-for-ubuntu/touchpad.conf", home);
    if (count <= 0 || (size_t) count >= sizeof config_path)
        gnome_shell = false;

    const char *runtime = getenv("XDG_RUNTIME_DIR");
    if (runtime && runtime[0] == '/') {
        int probe_length = snprintf(probe_path, sizeof probe_path, "%s/mos-scroll-request", runtime);
        int sample_length = snprintf(sample_path, sizeof sample_path, "%s/mos-scroll-sample", runtime);
        if (probe_length < 0 || (size_t) probe_length >= sizeof probe_path ||
            sample_length < 0 || (size_t) sample_length >= sizeof sample_path)
            probe_path[0] = '\0';
    }
}

static bool load_settings(struct options *loaded)
{
    FILE *file = fopen(config_path, "re");
    if (!file)
        return false;

    char line[128];
    size_t length = fread(line, 1, sizeof line - 1, file);
    bool complete = feof(file) && !ferror(file);
    fclose(file);
    if (!complete || !length || memchr(line, '\0', length))
        return false;
    line[length] = '\0';

    unsigned fields[5] = {0};
    size_t count = 0;
    char *cursor = line;
    while (*cursor) {
        while (*cursor == ' ' || *cursor == '\t')
            cursor++;
        if (*cursor == '\r' && cursor[1] == '\n')
            cursor++;
        if (!*cursor || (*cursor == '\n' && !cursor[1]))
            break;
        if (*cursor < '0' || *cursor > '9' || count == 5)
            return false;
        char *end;
        unsigned long value = strtoul(cursor, &end, 10);
        if (end - cursor > 3 || value > 150 || (*end && !isspace((unsigned char) *end)))
            return false;
        fields[count++] = (unsigned) value;
        cursor = end;
    }

    unsigned vertical = fields[1];
    if (count == 5) {
        vertical = fields[4];
        if (fields[1] != (vertical < 20 ? 20 : vertical))
            return false;
    } else if (count != 4) {
        return false;
    }
    if (fields[0] > 1 || vertical < 1 || fields[2] < 20 || fields[3] > 65)
        return false;
    *loaded = (struct options){fields[0], vertical, fields[2], fields[3]};
    return true;
}

static void refresh_settings(uint64_t now)
{
    if (config_check && now >= config_check && now - config_check < 250000)
        return;
    config_check = now;
    probe_request = 0;
    if (probe_path[0]) {
        FILE *probe = fopen(probe_path, "re");
        if (probe) {
            if (fscanf(probe, "%" SCNu64, &probe_request) != 1)
                probe_request = 0;
            fclose(probe);
        }
    }
    struct options fresh;
    // Keep the last good settings across an invalid or unavailable file.
    if (!load_settings(&fresh))
        return;
    if (settings.enabled != fresh.enabled || settings.vertical != fresh.vertical ||
            settings.horizontal != fresh.horizontal || settings.smoothing != fresh.smoothing) {
        settings = fresh;
        memset(devices, 0, sizeof devices);
    }
}

static void sample_vertical(double raw, double output)
{
    if (!probe_request || sampled_request == probe_request || raw == 0.0)
        return;
    sampled_request = probe_request;

    char temporary[PATH_MAX];
    int length = snprintf(temporary, sizeof temporary, "%s.XXXXXX", sample_path);
    if (length < 0 || (size_t) length >= sizeof temporary)
        return;
    int fd = mkstemp(temporary);
    if (fd < 0)
        return;
    if (dprintf(fd, "%" PRIu64 " %ld %u %u %u %.6f %.6f\n", probe_request,
                (long) getpid(), settings.enabled, settings.vertical, settings.smoothing,
                raw, output) > 0)
        (void) rename(temporary, sample_path);
    close(fd);
    unlink(temporary);
}

static struct device_state *state_for(struct libinput_device *device, uint64_t now)
{
    struct device_state *oldest = &devices[0];
    for (size_t i = 0; i < sizeof devices / sizeof devices[0]; i++) {
        struct device_state *entry = &devices[i];
        if (entry->device == device) {
            entry->last_used = now;
            return entry;
        }
        if (entry->last_used < oldest->last_used)
            oldest = entry;
    }
    *oldest = (struct device_state){.device = device, .last_used = now};
    return oldest;
}

__attribute__((visibility("default")))
double libinput_event_pointer_get_scroll_value(struct libinput_event_pointer *event,
                                                enum libinput_pointer_axis axis)
{
    pthread_once(&initialized, initialize);
    if (!original)
        return 0.0;
    const double raw = original(event, axis);
    double value = raw;
    if (!gnome_shell || !event || !isfinite(value) ||
        (axis != LIBINPUT_POINTER_AXIS_SCROLL_VERTICAL &&
         axis != LIBINPUT_POINTER_AXIS_SCROLL_HORIZONTAL))
        return value;
    struct libinput_event *base = base_event(event);
    if (!base || event_type(base) != LIBINPUT_EVENT_POINTER_SCROLL_FINGER)
        return value;
    uint64_t now = event_time(event);
    struct libinput_device *device = event_device(base);
    pthread_mutex_lock(&lock);
    refresh_settings(now);
    if (settings.enabled) {
        struct axis_state *state = &state_for(device, now)->axes[axis];
        if (state->event == event && state->timestamp == now && state->raw == raw) {
            value = state->value;
        } else {
            double factor = axis == LIBINPUT_POINTER_AXIS_SCROLL_VERTICAL ?
                settings.vertical / 100.0 : settings.horizontal / 100.0;
            value *= factor;
            /* Preserve gesture stops and reversals. Blend only nearby same-direction samples. */
            if (state->timestamp && now > state->timestamp && now - state->timestamp <= 50000 &&
                ((value > 0.0 && state->value > 0.0) || (value < 0.0 && state->value < 0.0))) {
                double weight = settings.smoothing / 100.0;
                double prior = state->value;
                if (fabs(prior) > 2.0 * fabs(value))
                    prior = 2.0 * value;
                value += (prior - value) * weight;
            }
            *state = (struct axis_state){.event = event, .timestamp = now, .raw = raw, .value = value};
        }
    }
    if (axis == LIBINPUT_POINTER_AXIS_SCROLL_VERTICAL)
        sample_vertical(raw, value);
    pthread_mutex_unlock(&lock);
    return value;
}
