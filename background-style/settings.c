/* SPDX-License-Identifier: AGPL-3.0-only */
#include "fw043.h"
#include "engine.h"

static const char *const slots[2] = {
    "/data/cube/background-style/settings/style-0.bin",
    "/data/cube/background-style/settings/style-1.bin"
};
static const char temporary[] = "/data/cube/background-style/settings/style.tmp";
static uint32_t generation;

static uint32_t crc32(const unsigned char *p, unsigned n) {
    uint32_t crc = ~0u;
    for (unsigned i = 0; i < n; ++i) {
        crc ^= p[i];
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

uint32_t settings_load(void) {
    uint32_t mode = STYLE_SYSTEM;
    unsigned valid = 0;
    generation = 0;
    for (unsigned slot = 0; slot < 2; ++slot) {
        uint32_t words[5] = {0};
        unsigned used = 0;
        int good = 1;
        int fd = fw_open(slots[slot], 1, 0);
        if (fd < 0) continue;
        while (used < sizeof(words)) {
            int n = fw_read(fd, (unsigned char *)words + used, sizeof(words) - used);
            if (n < 0 || (unsigned)n > sizeof(words) - used) { good = 0; break; }
            if (!n) break;
            used += (unsigned)n;
        }
        int closed = fw_close(fd);
        if (!good || closed || used != 16 || words[0] != 0x31534742u ||
            words[2] > STYLE_SYSTEM || (words[1] & 1u) != slot ||
            crc32((const unsigned char *)words, 12) != words[3]) continue;
        if (!valid || (int32_t)(words[1] - generation) > 0) {
            valid = 1;
            generation = words[1];
            mode = words[2];
        }
    }
    return mode;
}

int settings_save(uint32_t mode) {
    if (mode > STYLE_SYSTEM) return 0;
    uint32_t next = generation + 1u;
    uint32_t words[4] = {0x31534742u, next, mode, 0};
    words[3] = crc32((const unsigned char *)words, 12);
    fw_remove(temporary);
    int fd = fw_open(temporary, 6u, 0600u);
    if (fd < 0) return 0;
    unsigned used = 0;
    int ok = 1;
    while (used < sizeof(words)) {
        int n = fw_write(fd, (const unsigned char *)words + used, sizeof(words) - used);
        if (n <= 0 || (unsigned)n > sizeof(words) - used) { ok = 0; break; }
        used += (unsigned)n;
    }
    if (ok) ok = fw_sync(fd) == 0;
    if (fw_close(fd)) ok = 0;
    if (ok) {
        fw_remove(slots[next & 1u]); /* Older slot only; current record survives. */
        ok = fw_rename(temporary, slots[next & 1u]) == 0;
    }
    if (ok) generation = next;
    else fw_remove(temporary);
    return ok;
}
