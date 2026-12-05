/* SPDX-License-Identifier: AGPL-3.0-only */
#ifndef BACKGROUND_STYLE_ENGINE_H
#define BACKGROUND_STYLE_ENGINE_H
#include <stdint.h>
enum { STYLE_BLUR = 0, STYLE_CLEAR = 1, STYLE_SYSTEM = 2 };
/* 1=applied, 0=retry on the UI owner, -1=invalid/missing resource. */
int style_engine_apply(uint32_t mode);
void style_engine_poll(void);
uint32_t style_engine_mode(void);
unsigned style_engine_pending(void);
uint32_t settings_load(void);
int settings_save(uint32_t mode);
#endif
