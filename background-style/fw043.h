/* SPDX-License-Identifier: AGPL-3.0-only */
#ifndef BACKGROUND_STYLE_FW043_H
#define BACKGROUND_STYLE_FW043_H
#include <stdint.h>
#include <stddef.h>

#define FW_FN(address, type) ((type)(uintptr_t)(address))
static inline int fw_open(const char *p, unsigned f, unsigned m) {
    return FW_FN(0x0c1d0a29u, int (*)(const char *, unsigned, unsigned))(p, f, m);
}
static inline int fw_close(int fd) {
    return FW_FN(0x0c1b9e49u, int (*)(int))(fd);
}
static inline int fw_read(int fd, void *p, unsigned n) {
    return FW_FN(0x0c1d129du, int (*)(int, void *, unsigned))(fd, p, n);
}
static inline int fw_write(int fd, const void *p, unsigned n) {
    return FW_FN(0x0c1d2641u, int (*)(int, const void *, unsigned))(fd, p, n);
}
static inline int fw_sync(int fd) {
    return FW_FN(0x0c1d2a7du, int (*)(int))(fd);
}
static inline int fw_remove(const char *p) {
    return FW_FN(0x0c1eabe1u, int (*)(const char *))(p);
}
static inline int fw_rename(const char *a, const char *b) {
    return FW_FN(0x0c1d12e9u, int (*)(const char *, const char *))(a, b);
}
static inline unsigned fw_awake(void) {
    return *(volatile unsigned char *)(uintptr_t)0x2013fbd2u == 2u;
}
static inline uint32_t fw_timer_create(void (*cb)(uint32_t), uint32_t period) {
    return FW_FN(0x0c587ed1u, uint32_t (*)(void (*)(uint32_t), uint32_t, uint32_t))(cb, period, 0);
}
static inline void fw_timer_period(uint32_t t, uint32_t ms) {
    FW_FN(0x0c16d545u, void (*)(uint32_t, uint32_t))(t, ms);
}
static inline void fw_timer_delete(uint32_t t) {
    FW_FN(0x0c588129u, void (*)(uint32_t))(t);
}
static inline int fw_ram(uint32_t p) {
    return !(p & 3u) && ((p >= 0x20000000u && p <= 0x2400ffe0u) ||
                         (p >= 0x30000000u && p <= 0x3fffffe0u));
}
#endif
