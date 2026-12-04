/* SPDX-License-Identifier: AGPL-3.0-only
 * Exact Band 10 Pro 3.101.043 ABI. Sources and verification in NOTICE.md.
 */
#include "firmware.h"
#include "firmware_signatures.h"
#define FN(address, type) ((type)(uintptr_t)(address))
int fw_supported(void) {
    for (unsigned i=0;i<sizeof(usage_signatures)/sizeof(usage_signatures[0]);++i)
        for (unsigned j=0;j<16;++j)
            if (((volatile const uint8_t *)(uintptr_t)usage_signatures[i].address)[j]
                !=usage_signatures[i].bytes[j]) return 0;
    return 1;
}
int fw_open(const char *path) { return FN(0x0c1d0a29u,int (*)(const char *,uint32_t,uint32_t))(path,1,0); }
int fw_read(int fd, void *buffer, uint32_t size) { return FN(0x0c1d129du,int (*)(int,void *,uint32_t))(fd,buffer,size); }
int fw_close(int fd) { return FN(0x0c1b9e49u,int (*)(int))(fd); }
uint32_t fw_timer_create(timer_callback cb, uint32_t period) { return FN(0x0c587ed1u,uint32_t (*)(timer_callback,uint32_t,uint32_t))(cb,period,0); }
void fw_timer_delete(uint32_t timer) { FN(0x0c588129u,void (*)(uint32_t))(timer); }
object fw_label_create(object parent) { return FN(0x0c588f31u,object (*)(object))(parent); }
void fw_text(object obj, const char *text) { (void)FN(0x0c589491u,uint32_t (*)(object,const char *))(obj,text); }
void fw_style(object obj, uint32_t style) { (void)FN(0x0c4bf899u,int (*)(object,uint32_t,uint32_t,uint32_t))(obj,style,255,0); }
void fw_property(object obj, uint32_t property, uint32_t value, uint32_t selector) { FN(0x0cac0bb1u,void (*)(object,uint32_t,uint32_t,uint32_t))(obj,property,value,selector); }
void fw_size(object obj, int32_t w, int32_t h) { (void)FN(0x0c588629u,uint32_t (*)(object,int32_t,int32_t))(obj,w,h); }
void fw_align(object obj, uint32_t alignment, int32_t x, int32_t y) { (void)FN(0x0c589189u,uint32_t (*)(object,uint32_t,int32_t,int32_t))(obj,alignment,x,y); }
void fw_clear_flag(object obj, uint32_t flags) { (void)FN(0x0c5891b1u,uint32_t (*)(object,uint32_t))(obj,flags); }
void fw_label_wrap(object obj) { (void)FN(0x0c588bf9u,uint32_t (*)(object,uint32_t))(obj,0); }
void fw_layout(object obj) { (void)FN(0x0c588091u,uint32_t (*)(object))(obj); }
void fw_coords(object obj, int32_t area[4]) { FN(0x0c588769u,void (*)(object,int32_t *))(obj,area); }
object fw_bar_create(object parent) { return FN(0x0c5880d1u,object (*)(object))(parent); }
void fw_bar_range(object obj, int32_t low, int32_t high) { (void)FN(0x0c5883d9u,uint32_t (*)(object,int32_t,int32_t))(obj,low,high); }
void fw_bar_value(object obj, uint32_t value) { (void)FN(0x0c5890a9u,uint32_t (*)(object,uint32_t,uint32_t))(obj,value,0); }
void fw_color(object obj, uint32_t rgb, uint32_t part) { (void)FN(0x0c588cb9u,uint32_t (*)(object,uint32_t,uint32_t))(obj,rgb,part); }
void fw_radius(object obj, uint32_t radius, uint32_t part) { (void)FN(0x0c588501u,uint32_t (*)(object,uint32_t,uint32_t))(obj,radius,part); }
uint32_t fw_add_event(object obj, event_callback cb, uint32_t code, uint32_t tag) { return FN(0x0c5883f1u,uint32_t (*)(object,event_callback,uint32_t,uint32_t))(obj,cb,code,tag); }
uint32_t fw_event_code(uint32_t event) { return FN(0x0c588211u,uint32_t (*)(uint32_t))(event); }
uint32_t fw_event_tag(uint32_t event) { return FN(0x0c588311u,uint32_t (*)(uint32_t))(event); }
/* Exact .043 lv_event_t layout; source: NOTICE.md. */
object fw_event_current(uint32_t event) { return ((volatile const uint32_t *)(uintptr_t)event)[0]; }
object fw_event_original(uint32_t event) { return ((volatile const uint32_t *)(uintptr_t)event)[1]; }
