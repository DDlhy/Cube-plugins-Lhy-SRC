/* SPDX-License-Identifier: AGPL-3.0-only
 * Empty-notification image ownership, adapted from Chaos b2dcd6b / 2026-12-05.
 * Only the exact system no_message resource is changed. All non-black palette
 * entries and all index pixels are preserved; no firmware image is distributed.
 */
#define NOTICE_LIMIT 128u
#define NOTICE_PAYLOAD (1024u + 96u * 96u)
static const char notice_path[] = "/resource/app/notifications/no_message.bin";
struct notice_entry { uint32_t object, generation; unsigned owned; };
static struct notice_entry notice_entries[NOTICE_LIMIT];
static uint32_t notice_serial, notice_source;
static unsigned notice_retry, notice_work;

static int notice_read_all(int fd, unsigned char *data, unsigned size) {
    while (size) {
        unsigned step = size > 4096u ? 4096u : size;
        int n = fw_read(fd, data, step);
        if (n <= 0 || (unsigned)n > step) return 0;
        data += (unsigned)n;
        size -= (unsigned)n;
    }
    return 1;
}
static uint32_t notice_load(void) {
    unsigned char header[12], extra;
    const unsigned char expected[12] = {25,10,0,0,96,0,96,0,96,0,0,0};
    int fd = fw_open(notice_path, 1, 0);
    if (fd < 0) return 0;
    int valid = notice_read_all(fd, header, sizeof(header));
    for (unsigned i = 0; i < 12 && valid; ++i) valid &= header[i] == expected[i];
    uint32_t owner = valid ? FW_FN(0x0c1f903du, uint32_t (*)(uint32_t))(28u + NOTICE_PAYLOAD + 63u) : 0;
    uint32_t pixels = (owner + 28u + 63u) & ~63u;
    if (!owner) { fw_close(fd); return 0; }
    valid = notice_read_all(fd, (unsigned char *)(uintptr_t)pixels, NOTICE_PAYLOAD);
    valid &= fw_read(fd, &extra, 1) == 0;
    valid &= fw_close(fd) == 0;
    if (!valid) { FW_FN(0x0c1f8ff9u, void (*)(uint32_t))(owner); return 0; }
    for (unsigned i = 0; i < 256u; ++i) {
        unsigned char *color = (unsigned char *)(uintptr_t)(pixels + i * 4u);
        if (!(color[0] | color[1] | color[2])) color[3] = 0;
    }
    uint32_t *descriptor = (uint32_t *)(uintptr_t)owner;
    for (unsigned i = 0; i < 7; ++i) descriptor[i] = 0;
    descriptor[0] = 0x00000a19u;
    descriptor[1] = 96u | (96u << 16);
    descriptor[2] = 96u;
    descriptor[3] = NOTICE_PAYLOAD;
    descriptor[4] = pixels;
    p67_blur_native_clean();
    return owner;
}
static int notice_is_path(uint32_t source) {
    if (source < 0x20000000u || source > 0x3fffff00u) return 0;
    const unsigned char *s = (const unsigned char *)(uintptr_t)source;
    for (unsigned i = 0; i < sizeof(notice_path); ++i)
        if (s[i] != (unsigned char)notice_path[i]) return 0;
    return 1;
}
static void notice_event(void *event) {
    uint32_t *words = event;
    if (!words || words[0] != words[1] || (words[2] & 0x7fffu) != 36u) return;
    for (unsigned i = 0; i < NOTICE_LIMIT; ++i) {
        struct notice_entry *entry = &notice_entries[i];
        if (entry->object == words[0] && entry->generation == words[3]) {
            entry->object = entry->owned = 0;
            notice_work = 1;
            return;
        }
    }
}
static unsigned notice_pending(void) {
    for (unsigned i = 0; i < NOTICE_LIMIT; ++i)
        if (notice_entries[i].object) return 1;
    return !!notice_source;
}
struct notice_scan { unsigned wanted, visited, mutated; };
static int notice_visit(uint32_t object, void *cookie) {
    struct notice_scan *scan = cookie;
    if (++scan->visited > 1024u) { notice_work = 1; return 2; }
    if (load32(object) != 0x2cce61ecu) return 0;
    uint32_t source = load32(object + 0x34u);
    struct notice_entry *entry = NULL;
    unsigned free_slot = NOTICE_LIMIT;
    for (unsigned i = 0; i < NOTICE_LIMIT; ++i) {
        if (notice_entries[i].object == object) { entry = &notice_entries[i]; break; }
        if (!notice_entries[i].object && free_slot == NOTICE_LIMIT) free_slot = i;
    }
    if (!scan->wanted) {
        if (!entry) return 0;
        uint32_t generation = entry->generation;
        uint32_t *record = p67_descriptor(object, (uint32_t)(uintptr_t)notice_event);
        if (!record || record[1] != generation || record[2] != 36u) return 0;
        if (entry->owned && source == notice_source) {
            FW_FN(0x0c587fa1u, void (*)(uint32_t, uint32_t))(object, (uint32_t)(uintptr_t)notice_path);
            scan->mutated = 1;
            if (entry->object != object || entry->generation != generation) return 2;
            if (load32(object + 0x34u) == notice_source) { notice_work = 1; return 2; }
        }
        FW_FN(0x002bf811u, int (*)(uint32_t, uint32_t))(object, (uint32_t)(uintptr_t)notice_event);
        entry->object = entry->owned = 0;
        scan->mutated = 1;
        return 2;
    }
    if (!notice_is_path(source)) return 0;
    if (!entry) {
        if (free_slot == NOTICE_LIMIT) { notice_work = 1; return 0; }
        entry = &notice_entries[free_slot];
        uint32_t generation = ++notice_serial;
        *entry = (struct notice_entry){object, generation, 0};
        uint32_t *record = FW_FN(0x0c5883f1u, uint32_t *(*)(uint32_t,uint32_t,uint32_t,uint32_t))
            (object, (uint32_t)(uintptr_t)notice_event, 36, generation);
        if (entry->object != object || entry->generation != generation) return 2;
        if (!record || record[0] != (uint32_t)(uintptr_t)notice_event ||
            record[1] != generation || record[2] != 36u) { entry->object = 0; return 0; }
    }
    uint32_t generation = entry->generation;
    entry->owned = 1;
    FW_FN(0x0c587fa1u, void (*)(uint32_t,uint32_t))(object, notice_source);
    scan->mutated = 1;
    if (entry->object == object && entry->generation == generation)
        entry->owned = load32(object + 0x34u) == notice_source;
    return 2; /* A setter can delete ancestors; abandon this traversal now. */
}
static void notice_poll(unsigned wanted) {
    if ((!wanted && !notice_pending()) || !fw_awake() || !p67_blur_native_idle()) return;
    notice_work = 0;
    if (wanted && !notice_source) {
        if (notice_retry) { --notice_retry; return; }
        notice_source = notice_load();
        if (!notice_source) { notice_retry = 10; return; }
    }
    uint32_t roots[3] = {load32(0x20110ef4u), 0, 0};
    const uint32_t descriptors[2] = {0x200d10c0u, 0x200d1134u};
    const uint32_t keys[2] = {0x00140001u, 0x00140000u};
    for (unsigned i = 0; i < 2; ++i)
        if (load32(descriptors[i] + 0x14u) == keys[i] &&
            *(volatile unsigned char *)(uintptr_t)(descriptors[i] + 0x28u) != 4u)
            roots[i + 1u] = load32(descriptors[i] + 0x30u);
    for (unsigned i = 0; i < 3; ++i) {
        if (!p67_live(roots[i])) continue;
        struct notice_scan scan = {wanted, 0, 0};
        FW_FN(RH_FW_OBJECT_TREE_WALK, void (*)(uint32_t,int (*)(uint32_t,void *),void *))
            (roots[i], notice_visit, &scan);
        if (scan.mutated) { notice_work = 1; return; }
    }
    if (!wanted && notice_source) {
        for (unsigned i = 0; i < NOTICE_LIMIT; ++i) if (notice_entries[i].object) return;
        if (!p67_blur_native_fence() || !p67_blur_native_idle()) return;
        FW_FN(0x0c5890d1u, void (*)(uint32_t))(notice_source);
        FW_FN(0x0c1f8ff9u, void (*)(uint32_t))(notice_source);
        notice_source = notice_retry = 0;
    }
}
