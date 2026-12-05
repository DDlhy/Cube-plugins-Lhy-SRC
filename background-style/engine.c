/* SPDX-License-Identifier: AGPL-3.0-only
 * Cube adapter, 2026-12-05. Chaos/Corona supplies the four-surface lifecycle;
 * a documented optional include selects the feature's moving button adapter.
 */
#include "fw043.h"
#include "engine.h"

/* This package does not own launcher layout or launcher button effects. */
#define CC_LAUNCHER_DEMAND() 0
#define CC_LAUNCHER_TARGET(root) (*(root) = 0u, 0u)
#define CUBE_CC_BUTTONS_IMPLEMENTATION "cube_cc_buttons.inc"
#include "vendor/chaos/supervisor/corona_blur.c"
#include "notification_icon.inc"

int chaos_honeycomb_pre_scroll(void *event) { (void)event; return 0; }
uint32_t chaos_blur_monotonic_ms(void) {
    struct { int64_t sec; int32_t nsec, pad; } time = {0};
    static uint32_t last;
    int result = FW_FN(0x0c201fe1u, int (*)(int, void *))(1, &time);
    if (!result && time.sec >= 0 && time.nsec >= 0 && time.nsec < 1000000000)
        last = (uint32_t)time.sec * 1000u + (uint32_t)time.nsec / 1000000u;
    return last;
}
uint32_t chaos_blur_screen_on(void) { return fw_awake(); }

static const char clear_path[] = "/data/cube/background-style/resources/transparent.bin";
static uint32_t applied_mode = STYLE_SYSTEM;
static unsigned retiring;
static unsigned notice_wanted;

/* A reversible opacity ledger for the clear mode. Foreground image opacity,
 * text, colors, event flags, positions and children are never changed. Every
 * entry owns an ALL event record; DELETE invalidates it before pointer reuse.
 */
#define CLEAR_LIMIT 256u
struct clear_style {
    uint32_t object, root, generation, opacity, image_opacity;
    unsigned mask;
};
static struct clear_style clear_styles[CLEAR_LIMIT];
static uint32_t clear_serial;
static unsigned clear_work, clear_budget;

static uint32_t property(uint32_t object, uint32_t prop) {
    return FW_FN(0x0c1068a9u, uint32_t (*)(uint32_t, uint32_t, uint32_t))(object, 0, prop);
}
static void set_property(uint32_t object, uint32_t prop, uint32_t value) {
    if (prop == 29u)
        FW_FN(0x0c5883f9u, void (*)(uint32_t, uint32_t, uint32_t))(object, value, 0);
    else
        FW_FN(0x0cac0bb1u, uint32_t (*)(uint32_t, uint32_t, uint32_t, uint32_t))(object, prop, value, 0);
}
static void clear_event(void *event) {
    uint32_t *words = event;
    if (!words || words[0] != words[1]) return;
    unsigned code = words[2] & 0x7fffu;
    if (code != 36u && code != 45u) return;
    for (unsigned i = 0; i < CLEAR_LIMIT; ++i) {
        struct clear_style *entry = &clear_styles[i];
        if (entry->object != words[0] || entry->generation != words[3]) continue;
        if (code == 36u) entry->object = entry->mask = 0;
        clear_work = 1;
        return;
    }
}
static int clear_owned(const struct clear_style *entry) {
    if (!entry->object || !p67_live(entry->object)) return 0;
    uint32_t *record = p67_descriptor(entry->object, (uint32_t)(uintptr_t)clear_event);
    return record && record[1] == entry->generation && !record[2];
}
static int clear_still(const struct clear_style *entry, uint32_t object, uint32_t generation) {
    return entry->object == object && entry->generation == generation;
}
static void clear_write(struct clear_style *entry) {
    uint32_t object = entry->object, generation = entry->generation;
    if ((entry->mask & 1u) && property(object, 29u) != 0) set_property(object, 29u, 0);
    if (!clear_still(entry, object, generation)) return;
    if ((entry->mask & 2u) && property(object, 41u) != 0) set_property(object, 41u, 0);
}
struct clear_scan { uint32_t root; unsigned visited; };
static int clear_preserve_button(uint32_t object, uint32_t root) {
    if (root != load32(0x2010fe50u)) return 0;
    for (unsigned depth = 0; object && object != root && depth < 32u; ++depth) {
        if (load32(object) == CC_BUTTON_CLASS) return 1;
        object = FW_FN(0x0c589579u, uint32_t (*)(uint32_t))(object);
    }
    return 0;
}
static int clear_visit(uint32_t object, void *cookie) {
    struct clear_scan *scan = cookie;
    if (++scan->visited > 1024u) { clear_work = 1; return 2; }
    if (clear_preserve_button(object, scan->root)) return 0;
    struct clear_style *entry = NULL;
    unsigned free_slot = CLEAR_LIMIT;
    for (unsigned i = 0; i < CLEAR_LIMIT; ++i) {
        if (clear_styles[i].object == object) { entry = &clear_styles[i]; break; }
        if (!clear_styles[i].object && free_slot == CLEAR_LIMIT) free_slot = i;
    }
    if (entry) {
        if (!clear_budget) { clear_work = 1; return 0; }
        if (((entry->mask & 1u) && property(object, 29u) != 0) ||
            ((entry->mask & 2u) && property(object, 41u) != 0)) {
            --clear_budget;
            clear_write(entry);
        }
        return 0;
    }
    uint32_t opacity = property(object, 29u);
    uint32_t image_opacity = property(object, 40u) ? property(object, 41u) : 0;
    unsigned mask = (opacity ? 1u : 0u) | (image_opacity ? 2u : 0u);
    if (!mask) return 0;
    if (!clear_budget || free_slot == CLEAR_LIMIT) { clear_work = 1; return 0; }
    --clear_budget;
    entry = &clear_styles[free_slot];
    uint32_t generation = ++clear_serial;
    *entry = (struct clear_style){object, scan->root, generation, opacity, image_opacity, mask};
    uint32_t *record = FW_FN(0x0c5883f1u, uint32_t *(*)(uint32_t, uint32_t, uint32_t, uint32_t))
        (object, (uint32_t)(uintptr_t)clear_event, 0, generation);
    if (!clear_still(entry, object, generation)) return 0;
    if (!record || record[0] != (uint32_t)(uintptr_t)clear_event ||
        record[1] != generation || record[2]) { entry->object = entry->mask = 0; return 0; }
    clear_write(entry);
    return 0;
}
static void clear_poll(void) {
    if (!fw_awake() || !p67_blur_native_idle()) return;
    /* The native launcher list is inside this opaque business root. Changing
     * only P67_ROOT_SLOT leaves the outer black surface intact on the device. */
    const uint32_t slots[] = {0x201102f4u, 0x2010fe50u, 0x201100e0u, 0x20110ef4u};
    clear_work = 0;
    clear_budget = 24;
    for (unsigned i = 0; i < 4; ++i) {
        uint32_t root = load32(slots[i]);
        uint32_t expected = 0x2cdba8b4u;
        if (!p67_live(root) || load32(root) != expected) continue;
        struct clear_scan scan = {root, 0};
        FW_FN(RH_FW_OBJECT_TREE_WALK, void (*)(uint32_t, int (*)(uint32_t, void *), void *))
            (root, clear_visit, &scan);
    }
}
static int clear_restore(void) {
    for (unsigned i = 0; i < CLEAR_LIMIT; ++i) {
        struct clear_style *entry = &clear_styles[i];
        uint32_t object = entry->object, generation = entry->generation;
        if (!object) continue;
        /* A temporarily detached object may return; keep the ledger and timer. */
        if (!clear_owned(entry)) return 0;
        if ((entry->mask & 1u) && property(object, 29u) == 0)
            set_property(object, 29u, entry->opacity);
        if (!clear_still(entry, object, generation)) continue;
        if ((entry->mask & 2u) && property(object, 41u) == 0)
            set_property(object, 41u, entry->image_opacity);
        if (!clear_still(entry, object, generation)) continue;
        if (clear_owned(entry))
            FW_FN(0x002bf811u, int (*)(uint32_t, uint32_t))(object, (uint32_t)(uintptr_t)clear_event);
        entry->object = entry->mask = 0;
    }
    clear_work = 0;
    return 1;
}

uint32_t style_engine_mode(void) { return applied_mode; }
unsigned style_engine_pending(void) {
    return retiring || clear_work || notice_work || (!notice_wanted && notice_pending()) || p67_wake_pending ||
           (p67_blur_pending && p67_blur_armed) || cc_working;
}

int style_engine_apply(uint32_t mode) {
    if (mode > STYLE_SYSTEM) return -1;
    notice_wanted = mode != STYLE_SYSTEM;
    if (mode == applied_mode && !retiring) {
        if (mode == STYLE_SYSTEM) { notice_poll(0); if (notice_pending()) return 0; }
        return 1;
    }
    if (applied_mode != STYLE_SYSTEM || retiring) {
        if (!retiring) {
            if (!chaos_corona_backgrounds_idle() || !clear_restore()) return 0;
            /* A failed commit must keep the previous demand unchanged. */
            if (chaos_corona_backgrounds_commit(0, 0)) return 0;
            chaos_blur_control_buttons_set(0);
            chaos_blur_launcher_buttons_set(0);
            retiring = 1;
        }
        chaos_corona_backgrounds_poll();
        if (chaos_corona_backgrounds_pending()) return 0;
        retiring = 0;
        applied_mode = STYLE_SYSTEM;
    }
    if (mode == STYLE_SYSTEM) { notice_poll(0); return notice_pending() ? 0 : 1; }
    if (!fw_awake() || !chaos_corona_backgrounds_idle()) return 0;
    if (mode == STYLE_BLUR) {
        chaos_v2_params[BP_BUTTON_INTERVAL] = 100u;
        if (chaos_blur_select_algorithm(2u)) return 0;
        if (chaos_corona_backgrounds_commit(1, 15u)) return 0;
        chaos_blur_control_buttons_set(1);
        chaos_blur_launcher_buttons_set(0);
    } else {
        /* Use the original native file-background path with an alpha-zero
         * 336x480 image. No fake source pointer or framebuffer modification. */
        uint32_t header[3] = {0};
        if (FW_FN(RH_FW_IMAGE_GET_INFO, int (*)(const char *, void *))(clear_path, header) != 1) return -1;
        static struct rh_backgrounds backgrounds;
        char *paths[] = {backgrounds.launcher, backgrounds.control_center,
                        backgrounds.notifications, backgrounds.widgets};
        for (unsigned i = 0; i < 4; ++i) {
            unsigned j;
            for (j = 0; j < sizeof(clear_path); ++j) paths[i][j] = clear_path[j];
        }
        if (rh_platform_backgrounds_commit(&backgrounds)) return 0;
        chaos_corona_enabled = 1;
        clear_poll();
    }
    applied_mode = mode;
    return 1;
}

void style_engine_poll(void) {
    /* Leave the stock system mode completely dormant. Cleanup must continue
     * even with the screen off; START owns all deferred GPU retirement. */
    if (applied_mode == STYLE_SYSTEM && !retiring && !p67_wake_pending &&
        !notice_pending() && !chaos_corona_backgrounds_pending()) return;
    if (!fw_awake() && !retiring) return;
    chaos_corona_set_scene(load32(0x20119770u));
    chaos_corona_backgrounds_poll();
    if (applied_mode == STYLE_CLEAR && !retiring) clear_poll();
    notice_poll(notice_wanted);
}
