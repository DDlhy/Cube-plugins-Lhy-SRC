/* SPDX-License-Identifier: AGPL-3.0-only */
#include "cube_plugin.h"
#include "firmware.h"
#include "metrics.h"

/* Cube keeps up to 24 native page instances. Each owns three data rows. */
#define ROW_CAPACITY 72
typedef struct {
    object row, name, value, space, bar, parent;
    uint32_t tag, last_value, kind, marker;
    int32_t row_height, value_y, space_y, bar_y;
    char last_text[80];
} data_row;
static data_row rows[ROW_CAPACITY];
static usage_metric values[USAGE_COUNT];
static const cube_host_v1 *host;
static uint32_t timer, revision=1, sampled, generation;
static int active;
static const char *const names[]={"CPU占用","内存占用","储存占用"};
static const usage_io io={fw_open,fw_read,fw_close};

static void tick(uint32_t ignored) {
    (void)ignored;
    if (!active || !host) return;
    if (++revision==0) revision=1;
    /* The host schedules render on its UI owner only for a foreground page.
     * Never read procfs or touch native objects from this timer callback. */
    host->redraw(host->owner);
}
static int32_t activate(const cube_host_v1 *api) {
    if (!api || api->size!=sizeof(*api) || api->abi!=CUBE_ABI_V1
        || !api->redraw || !fw_supported()) return -1;
    if (active) return host==api ? 0 : -1;
    host=api; sampled=0; revision=1;
    timer=fw_timer_create(tick,1000);
    if (!timer) { host=0; return -1; }
    active=1; return 0;
}
static int32_t deactivate(void) {
    active=0;
    uint32_t old=timer; timer=0; host=0;
    if (old) fw_timer_delete(old);
    /* Native row DELETE callbacks retain their records until the actual
     * object dies. Cube keeps this module resident, including after updates. */
    return 0;
}
static const char *title(uint32_t page) { (void)page; return "系统占用"; }
static void row_deleted(uint32_t event) {
    uint32_t tag=fw_event_tag(event), index=tag&127u;
    if (fw_event_code(event)!=USAGE_DELETE || index>=ROW_CAPACITY
        || rows[index].tag!=tag || !rows[index].row
        || fw_event_current(event)!=rows[index].row
        || fw_event_original(event)!=rows[index].row) return;
    rows[index]=(data_row){0};
}
static object label(object parent, const char *text, uint32_t style, uint32_t color, int32_t y) {
    object result=fw_label_create(parent);
    if (result) {
        fw_style(result,style); fw_property(result,88,color,0);
        fw_size(result,296,USAGE_CONTENT_SIZE);
        fw_label_wrap(result);
        fw_text(result,text); fw_align(result,USAGE_TOP_LEFT,16,y);
        fw_clear_flag(result,0x12);
    }
    return result;
}
static data_row *find(object parent, unsigned kind) {
    for (unsigned i=0;i<ROW_CAPACITY;++i)
        if (rows[i].row && rows[i].parent==parent && rows[i].kind==kind) return &rows[i];
    return 0;
}
static data_row *attach(object row, object parent, unsigned kind) {
    data_row *entry=0; unsigned slot=0;
    for (unsigned i=0;i<ROW_CAPACITY;++i) {
        if (rows[i].row==row) { entry=&rows[i]; break; }
        if (!rows[i].row && !entry) { entry=&rows[i]; slot=i; }
    }
    if (!entry) return 0;
    if (!entry->row) {
        generation=(generation+1)&0x1ffffffu;
        if (!generation) generation=1;
        uint32_t tag=(generation<<7)|slot;
        if (!fw_add_event(row,row_deleted,USAGE_DELETE,tag)) return 0;
        entry->row=row; entry->parent=parent; entry->kind=kind;
        entry->tag=tag; entry->last_value=UINT32_MAX;
        fw_size(row,328,112); fw_clear_flag(row,2);
    }
    if (!entry->name) entry->name=label(row,names[kind],0x2010ce5c,0xffffff,8);
    if (!entry->value) entry->value=label(row,"",0x2010cef8,0xaaaaaa,40);
    /* A real blank label measures one line in the exact subtitle font. */
    if (!entry->space) entry->space=label(row," ",0x2010cef8,0xaaaaaa,0);
    if (!entry->bar) {
        entry->bar=fw_bar_create(row);
        if (entry->bar) {
            object bar=entry->bar;
            fw_size(bar,296,12); fw_bar_range(bar,0,1000);
            fw_color(bar,0x676767,0); fw_color(bar,0xffffff,USAGE_PART_INDICATOR);
            fw_property(bar,29,255,0); fw_property(bar,29,255,USAGE_PART_INDICATOR);
            fw_radius(bar,6,0); fw_radius(bar,6,USAGE_PART_INDICATOR);
            fw_clear_flag(bar,0x12);
        }
    }
    return entry->name && entry->value && entry->space && entry->bar ? entry : 0;
}
static int32_t measured_height(object obj) {
    int32_t area[4]={0}; fw_coords(obj,area);
    int32_t height=area[3]-area[1]+1;
    return height>0 && height<=2048 ? height : -1;
}
/* Return 1 on a geometry change, 0 when already current, -1 on bad geometry.
 * Resolve native wrapping before measuring; never assume a fixed line height. */
static int layout_row(data_row *entry, int force) {
    if (!entry->name || !entry->value || !entry->space || !entry->bar) return -1;
    fw_layout(entry->row);
    int32_t name_height=measured_height(entry->name);
    int32_t value_height=measured_height(entry->value);
    int32_t blank_height=measured_height(entry->space);
    if (name_height<0 || value_height<0 || blank_height<0) return -1;
    int32_t value_y=8+name_height+8;
    int32_t space_y=value_y+value_height;
    int32_t bar_y=space_y+blank_height;
    int32_t height=bar_y+12+16;
    if (!force && entry->row_height==height && entry->value_y==value_y
        && entry->space_y==space_y && entry->bar_y==bar_y
        && measured_height(entry->row)==height) return 0;
    fw_size(entry->row,328,height);
    fw_align(entry->value,USAGE_TOP_LEFT,16,value_y);
    fw_align(entry->space,USAGE_TOP_LEFT,16,space_y);
    fw_align(entry->bar,USAGE_TOP_LEFT,16,bar_y);
    entry->row_height=height; entry->value_y=value_y;
    entry->space_y=space_y; entry->bar_y=bar_y;
    fw_layout(entry->row);
    return 1;
}
static int different(const char *a, const char *b) {
    for (unsigned i=0;i<80;++i) { if (a[i]!=b[i]) return 1; if (!a[i]) return 0; }
    return 0;
}
static int32_t render(uint32_t page, const cube_ui_v1 *ui) {
    if (!active || !host || page || !ui || ui->size!=sizeof(*ui) || ui->abi!=CUBE_ABI_V1
        || ui->owner!=host->owner || !ui->parent || !ui->row) return -1;
    if (sampled!=revision) { usage_collect(values,&io); sampled=revision; }
    for (unsigned i=0;i<USAGE_COUNT;++i) {
        char text[80]; usage_format(&values[i],(int)i,text,sizeof(text));
        data_row *previous=find(ui->parent,i);
        int changed=!previous || different(text,previous->last_text);
        int geometry=previous ? layout_row(previous,0) : 0;
        uint32_t marker=previous ? previous->marker : 0;
        if (previous && (changed || geometry>0)) marker^=1;
        /* Changing this invisible native title tells Cube to reflow all
         * following rows, including its enable/delete controls. Child labels
         * remain cached. Stable samples do not trigger native row_update. */
        object row=ui->row(ui->parent,marker ? "  " : " ",0,i,CUBE_ROW_INFO);
        if (!row) return -1;
        data_row *entry=attach(row,ui->parent,i);
        if (!entry) return -1;
        entry->marker=marker;
        if (different(text,entry->last_text)) {
            fw_text(entry->value,text);
            unsigned j=0;
            do { entry->last_text[j]=text[j]; } while (text[j++] && j<sizeof(text));
        }
        if (layout_row(entry,changed || geometry>0)<0) return -1;
        uint32_t pct=values[i].available ? values[i].tenths : 0;
        if (entry->last_value!=pct) { fw_bar_value(entry->bar,pct); entry->last_value=pct; }
    }
    return 0;
}
static int32_t event(uint32_t page, uint32_t action) { (void)page; (void)action; return 0; }
const cube_plugin_v1 cube_plugin={sizeof(cube_plugin_v1),CUBE_DESCRIPTOR_MAGIC,CUBE_ABI_V1,
    "system-usage",1,activate,deactivate,title,render,event};
