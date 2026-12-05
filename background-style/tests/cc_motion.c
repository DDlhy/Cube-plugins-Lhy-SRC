/* SPDX-License-Identifier: AGPL-3.0-only
 * Native leaves adapted from the recorded Chaos button harness. */
static unsigned force_motion;
#define CC_INTERACTION_BUSY() force_motion
#define CC_INTERACTION_NOTE() ((void)0)
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cube_cc_pixels.h"
#include "vendor/chaos/supervisor/blur_v2_params.h"
#define CHAOS_CC_BUTTONS_HOST 1
struct node {uint32_t id,parent,clz,record[3];int live,hidden,area[4];unsigned radius,opacity;};
static struct node nodes[6];
static unsigned wanted,idle=1,fence_ok=1,source_ready=1,stamp=1;
static unsigned fences,allocs,frees,syncs,draws,fail_alloc,fail_add,bad_buffer,delete_alloc;
static uint32_t root=10;
static unsigned root_checks,walks,flushes,requests,now_ms,awake=1,invalidates;
static uint32_t params[BP_COUNT]=BP_DEFAULTS,params_epoch=1;
#define CC_PARAM(i) params[i]
#define CC_PARAM_EPOCH() params_epoch
static unsigned char source_pixels[336*480*3];
static struct image {unsigned used,w,h;unsigned char *pixels;} images[40];
static void cc_button_event(void *);
static struct node *node(uint32_t id){for(unsigned i=0;i<6;++i)if(nodes[i].id==id)return &nodes[i];assert(0);return 0;}
static int chaos_cc_buttons_demand(void){return wanted;}
static int cc_idle(void){return idle;}
static uint32_t cc_root(void){++root_checks;return root;}
static uint32_t cc_root_slot(void){return root;}
static int cc_live(uint32_t id){return node(id)->live;}
static uint32_t cc_class(uint32_t id){return node(id)->clz;}
static int cc_attached(uint32_t id,uint32_t r){return node(id)->live && !node(id)->hidden && node(id)->parent==r;}
static void cc_walk(uint32_t r,int(*cb)(uint32_t,void*),void *p){++walks;for(unsigned i=0;i<6;++i)if(nodes[i].live&&nodes[i].parent==r)if(cb(nodes[i].id,p)==2)break;}
static uint32_t *cc_record(uint32_t id){return node(id)->record[0]?node(id)->record:0;}
static uint32_t *cc_add(uint32_t id,uint32_t generation){if(fail_add)return 0;uint32_t *r=node(id)->record;r[0]=1;r[1]=generation;r[2]=0;return r;}
static void cc_remove(uint32_t id){node(id)->record[0]=0;}
static void cc_invalidate(uint32_t id){assert(cc_live(id));++invalidates;}
static void cc_coords(uint32_t id,int *area){memcpy(area,node(id)->area,16);}
static unsigned cc_radius(uint32_t id){return node(id)->radius;}
static unsigned cc_opacity(uint32_t id){return node(id)->opacity;}
static void cc_set_opacity(uint32_t id,unsigned opacity){assert(cc_live(id));node(id)->opacity=opacity;}
static int cc_fence(void){assert(idle);++fences;return fence_ok;}
static unsigned cc_awake(void){return awake;}
static uint32_t cc_now(void){return now_ms;}
static void cc_request_source(void){++requests;}
static void cc_flush(void){++flushes;}
static void erase(uint32_t id){struct node *n=node(id);uint32_t e[5]={id,id,36,n->record[1],0};cc_button_event(e);n->live=0;n->record[0]=0;}
static uint32_t cc_alloc(unsigned w,unsigned h){
    assert(fences && idle);if(fail_alloc)return 0;
    unsigned i;for(i=1;i<40;++i)if(!images[i].used)break;assert(i<40);
    images[i]=(struct image){1,w,h,calloc(w*h,4)};assert(images[i].pixels);++allocs;
    if(delete_alloc){delete_alloc=0;erase(11);}return i;
}
static void cc_free(uint32_t id){assert(fences&&idle&&images[id].used);free(images[id].pixels);images[id].used=0;++frees;}
static int cc_buffer(uint32_t id,unsigned w,unsigned h,unsigned char **p,unsigned *s,unsigned *size){
    if(bad_buffer)return 0;assert(images[id].used&&images[id].w==w&&images[id].h==h);
    *p=images[id].pixels;*s=w*4;*size=w*h*4;return 1;
}
static void cc_sync(uint32_t id){assert(images[id].used);++syncs;}
static int cc_source(struct cc_pixels *p,uint32_t *s){if(!source_ready)return 0;*p=(struct cc_pixels){source_pixels,336,480,1008,sizeof(source_pixels)};*s=stamp;return 1;}
static void cc_submit(uint32_t layer,uint32_t id,const int *area){assert(layer==99&&images[id].used&&area[2]>=area[0]);++draws;}
#include "cube_cc_buttons.inc"
static void draw(uint32_t id){uint32_t e[5]={id,id,25,node(id)->record[1],99};cc_button_event(e);}
static void empty(void){wanted=0;idle=1;fence_ok=1;cc_buttons_poll();assert(!cc_resources()&&!cc_cleanup_pending()&&allocs==frees);for(unsigned i=0;i<6;++i)if(nodes[i].live)assert(nodes[i].opacity==255);}

int main(void) {
    params[BP_BUTTON_INTERVAL]=100;
    for(unsigned y=0;y<480;++y) for(unsigned x=0;x<336;++x)
        for(unsigned c=0;c<3;++c) source_pixels[(y*336+x)*3+c]=(unsigned char)((y/2+x/3+c*40)%256);
    nodes[0]=(struct node){11,10,CC_BUTTON_CLASS,{0},1,0,{0,20,155,147},36,255};
    nodes[1]=(struct node){12,10,CC_BUTTON_CLASS,{0},1,0,{88,200,247,265},33,255};
    wanted=1;cc_buttons_poll();
    assert(allocs==4 && cc_resources()==2 && cc_updates==2);
    unsigned original_allocs=allocs,original_updates=cc_updates,original_walks=walks;
    unsigned char front[78*64*4];
    force_motion=1;
    for(unsigned i=1;i<=120;++i) {
        now_ms+=16;node(11)->area[1]=20+(int)i;node(11)->area[3]=147+(int)i;
        struct cc_button *b=&cc_buttons[0];uint32_t old=b->image,back=b->spare;
        memcpy(front,images[old].pixels,sizeof(front));
        unsigned f=fences,fl=flushes;
        cc_buttons_frame();
        assert(b->image==back && b->spare==old);
        assert(!memcmp(front,images[old].pixels,sizeof(front)));
        assert(b->y==20+(int)i && cc_updates==original_updates+i);
        assert(fences==f+1 && flushes==fl+1);
        draw(11);
    }
    assert(allocs==original_allocs && walks==original_walks && requests==0);
    force_motion=0;cc_buttons_frame();assert(requests==1);
    now_ms+=99;cc_buttons_frame();assert(requests==1);
    ++now_ms;cc_buttons_frame();assert(requests==2);
    /* A failed fence leaves the published front fully intact. */
    node(11)->area[1]++;node(11)->area[3]++;
    uint32_t front_id=cc_buttons[0].image;unsigned u=cc_updates;
    fence_ok=0;cc_buttons_frame();assert(cc_buttons[0].image==front_id && cc_updates==u);
    force_motion=1;empty();assert(allocs==frees);
    puts("PASS actual feature CC adapter: 120 moving frames, immutable front/back swaps, one fence/flush, no gesture allocations/scans, 100ms refresh and full pair retirement");
    return 0;
}
