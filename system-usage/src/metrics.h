/* SPDX-License-Identifier: AGPL-3.0-only */
#ifndef SYSTEM_USAGE_METRICS_H
#define SYSTEM_USAGE_METRICS_H
#include <stddef.h>
#include <stdint.h>

enum { USAGE_CPU, USAGE_MEMORY, USAGE_STORAGE, USAGE_COUNT };
typedef struct {
    uint64_t used, total;
    uint32_t tenths; /* 0..1000 means 0.0%..100.0%. */
    int available;
} usage_metric;
typedef struct {
    int (*open)(const char *path);
    int (*read)(int fd, void *buffer, uint32_t size);
    int (*close)(int fd);
} usage_io;

/* Bounded parsers, also compiled unchanged by the host regression tests. */
int usage_cpu(const char *line, size_t size, usage_metric *out);
int usage_memory(const char *line, size_t size, usage_metric *out);
int usage_storage(const char *line, size_t size, usage_metric *out);
void usage_collect(usage_metric out[USAGE_COUNT], const usage_io *io);
void usage_format(const usage_metric *metric, int kind, char *out, size_t capacity);
#endif
