/* SPDX-License-Identifier: AGPL-3.0-only */
#ifndef SYSTEM_USAGE_FIRMWARE_H
#define SYSTEM_USAGE_FIRMWARE_H
#include <stdint.h>
typedef uint32_t object;
typedef void (*timer_callback)(uint32_t timer);
typedef void (*event_callback)(uint32_t event);
enum { USAGE_DELETE=0x24, USAGE_TOP_LEFT=1, USAGE_PART_INDICATOR=0x20000 };
#define USAGE_CONTENT_SIZE ((int32_t)0x200007d1)
int fw_supported(void);
int fw_open(const char *path);
int fw_read(int fd, void *buffer, uint32_t size);
int fw_close(int fd);
uint32_t fw_timer_create(timer_callback callback, uint32_t period);
void fw_timer_delete(uint32_t timer);
object fw_label_create(object parent);
void fw_text(object label, const char *text);
void fw_style(object obj, uint32_t style);
void fw_property(object obj, uint32_t property, uint32_t value, uint32_t selector);
void fw_size(object obj, int32_t width, int32_t height);
void fw_align(object obj, uint32_t alignment, int32_t x, int32_t y);
void fw_clear_flag(object obj, uint32_t flag);
void fw_label_wrap(object label);
void fw_layout(object obj);
void fw_coords(object obj, int32_t area[4]);
object fw_bar_create(object parent);
void fw_bar_range(object bar, int32_t low, int32_t high);
void fw_bar_value(object bar, uint32_t value);
void fw_color(object obj, uint32_t rgb, uint32_t selector);
void fw_radius(object obj, uint32_t radius, uint32_t selector);
uint32_t fw_add_event(object obj, event_callback callback, uint32_t code, uint32_t tag);
uint32_t fw_event_code(uint32_t event);
uint32_t fw_event_tag(uint32_t event);
object fw_event_current(uint32_t event);
object fw_event_original(uint32_t event);
#endif
