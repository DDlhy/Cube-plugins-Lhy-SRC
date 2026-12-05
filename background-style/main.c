/* SPDX-License-Identifier: AGPL-3.0-only */
#include "cube_plugin.h"
#include "fw043.h"
#include "engine.h"
#include "firmware_signatures.h"

static const cube_host_v1 *host;
static uint32_t timer;
static uint32_t selected = STYLE_SYSTEM;
static uint32_t persisted = STYLE_SYSTEM;
static unsigned stopping, in_tick, retry_save;

static void tick(uint32_t t);
static int timer_owned(void) {
    return fw_ram(timer) && *(volatile uint32_t *)(uintptr_t)(timer + 8u) == (uint32_t)(uintptr_t)tick;
}

static void tick(uint32_t t) {
    if (!host || t != timer || in_tick || !timer_owned()) return;
    in_tick = 1;
    int applied = style_engine_apply(stopping ? STYLE_SYSTEM : selected);
    style_engine_poll();
    if (!stopping && applied < 0) {
        selected = style_engine_mode();
        host->redraw(host->owner);
    }
    if (!stopping && applied == 1 && selected != persisted && !retry_save) {
        if (settings_save(selected)) persisted = selected;
        else retry_save = 10; /* Bounded retry; no flash writes on every frame. */
    }
    if (retry_save) --retry_save;
    uint32_t period = !fw_awake() ? 1000u :
        (applied == 0 || style_engine_pending() ? 50u : 400u);
    if (*(volatile uint32_t *)(uintptr_t)timer != period) fw_timer_period(timer, period);
    in_tick = 0;
}

static int32_t activate(const cube_host_v1 *api) {
    if (!api || api->size != sizeof(*api) || api->abi != CUBE_ABI_V1 ||
        !api->redraw || !api->open_page || host || timer || !firmware_matches()) return -1;
    selected = persisted = settings_load();
    stopping = in_tick = retry_save = 0;
    host = api;
    timer = fw_timer_create(tick, 50u);
    if (!timer_owned() || *(volatile uint32_t *)(uintptr_t)timer != 50u) {
        if (timer_owned()) fw_timer_delete(timer);
        timer = 0;
        host = NULL;
        return -1;
    }
    return 0;
}

static int32_t deactivate(void) {
    if (!host && !timer) return 0;
    if (!timer_owned() || in_tick) return -1;
    /* Keep servicing deferred render-START retirement if this attempt is busy.
     * A subsequent disable/delete/update can complete once the native owner is
     * idle. Selecting any radio cancels this request and keeps the module usable. */
    stopping = 1;
    if (style_engine_apply(STYLE_SYSTEM) != 1 || style_engine_pending()) return -1;
    if (selected != persisted && !settings_save(selected)) {
        stopping = 0;
        return -1;
    }
    persisted = selected;
    fw_timer_delete(timer);
    timer = 0;
    host = NULL;
    stopping = 0;
    return 0;
}

static const char *title(uint32_t page) {
    return page == 0 ? "背景样式" : "";
}

static int32_t render(uint32_t page, const cube_ui_v1 *ui) {
    if (!host || page || !ui || ui->size != sizeof(*ui) || ui->abi != CUBE_ABI_V1 || !ui->row) return -1;
    static const char *const labels[] = {"背景模糊", "背景全透", "系统背景"};
    for (uint32_t mode = STYLE_BLUR; mode <= STYLE_SYSTEM; ++mode)
        if (!ui->row(ui->parent, labels[mode], NULL, (uint16_t)(mode + 1u),
            CUBE_ROW_RADIO | (selected == mode ? CUBE_ROW_CHECKED : 0u))) return -1;
    return 0;
}

static int32_t event(uint32_t page, uint32_t action) {
    if (!host || page || action < 1u || action > 3u || !timer_owned()) return -1;
    selected = action - 1u;
    stopping = 0;
    retry_save = 0;
    fw_timer_period(timer, 50u);
    host->redraw(host->owner);
    return 0;
}

const cube_plugin_v1 cube_plugin = {
    .size = sizeof(cube_plugin_v1), .magic = CUBE_DESCRIPTOR_MAGIC,
    .abi = CUBE_ABI_V1, .id = "background-style", .page_count = 1,
    .activate = activate, .deactivate = deactivate, .title = title,
    .render = render, .event = event,
};
