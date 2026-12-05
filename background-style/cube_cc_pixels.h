/* SPDX-License-Identifier: AGPL-3.0-only
 * Adapted from Chaos b2dcd6b, 2026-12-05: fractional moving sample phase. */
/* Shared V2 material atlas and cached rounded masks for real-time GPU sprites. */
#ifndef CUBE_CC_BUTTON_PIXELS_H
#define CUBE_CC_BUTTON_PIXELS_H
#include <stdint.h>
#include <stddef.h>
#include "vendor/chaos/supervisor/blur_color.h"
#define CC_ATLAS_W 168u
#define CC_ATLAS_H 240u
struct cc_pixels { const unsigned char *data; unsigned width,height,stride,size; };
static unsigned cc_corner_alpha(unsigned x,unsigned y,unsigned w,unsigned h,unsigned r) {
    if(!r || (x>=r && x<w-r) || (y>=r && y<h-r)) return 255u;
    unsigned hits=0,rr=r*8u;
    for(unsigned sy=1;sy<8;sy+=2) for(unsigned sx=1;sx<8;sx+=2) {
        unsigned px=x*8u+sx,py=y*8u+sy;
        unsigned dx=px<rr?rr-px:px>(w-r)*8u?px-(w-r)*8u:0;
        unsigned dy=py<rr?rr-py:py>(h-r)*8u?py-(h-r)*8u:0;
        hits+=dx*dx+dy*dy<=rr*rr;
    }
    return (hits*255u+8u)/16u;
}
static int cc_build_atlas_styled(const struct cc_pixels *source,uint32_t *atlas,const struct chaos_blur_color *style) {
    if(!source || !source->data || !atlas || !chaos_blur_color_valid(style)) return 0;
    int small=source->width==84 && source->height==120;
    if((!small && (source->width!=336 || source->height!=480)) ||
       source->stride<source->width*3 || source->stride>2048 || source->size<source->stride*source->height) return 0;
    static struct chaos_blur_color_lut lut; /* serialized UI owner; avoid 772B on its stack */
    chaos_blur_color_prepare(&lut,style);
    for(unsigned y=0;y<CC_ATLAS_H;++y)for(unsigned x=0;x<CC_ATLAS_W;++x) {
        unsigned char sample[3];
        const unsigned char *p;
        if(small) {
            // Same pixel-centre interpolation as the full background, sampled
            // at half resolution. Runs only on source/parameter changes.
            int fx=(int)x*128-96,fy=(int)y*128-96;
            if(fx<0)fx=0;if(fy<0)fy=0;
            if(fx>83*256)fx=83*256;if(fy>119*256)fy=119*256;
            unsigned sx=(unsigned)fx>>8,sy=(unsigned)fy>>8,ax=(unsigned)fx&255,ay=(unsigned)fy&255;
            unsigned nx=sx<83?sx+1:sx,ny=sy<119?sy+1:sy;
            for(unsigned c=0;c<3;++c) {
                unsigned top=source->data[sy*source->stride+sx*3+c]*(256-ax)+source->data[sy*source->stride+nx*3+c]*ax;
                unsigned bottom=source->data[ny*source->stride+sx*3+c]*(256-ax)+source->data[ny*source->stride+nx*3+c]*ax;
                sample[c]=(unsigned char)((top*(256-ay)+bottom*ay+32768)>>16);
            }
            p=sample;
        } else p=source->data+y*2u*source->stride+x*6u;
        unsigned char adjusted[3];chaos_blur_color_apply_lut(p,adjusted,&lut);
        uint32_t packed=0xff000000u;
        for(unsigned c=0;c<3;++c) packed|=(uint32_t)adjusted[c]<<(c*8u);
        atlas[y*CC_ATLAS_W+x]=packed;
    }
    return 1;
}
/* Compatibility helper for the original 75% saturation material. */
static inline int cc_build_atlas(const struct cc_pixels *source,uint32_t *atlas,unsigned brightness) {
    struct chaos_blur_color style={brightness,75,100,0,0,0,0};
    return brightness<=100 && cc_build_atlas_styled(source,atlas,&style);
}
static int cc_prepare_mask(unsigned char *out,unsigned w,unsigned h,unsigned stride,unsigned size,unsigned radius) {
    if(!out || !w || !h || w>336 || h>128 || stride<w*4 || stride>2048 || size<stride*h) return 0;
    if(radius>w/2)radius=w/2;if(radius>h/2)radius=h/2;
    for(unsigned y=0;y<h;++y)for(unsigned x=0;x<w;++x) {
        unsigned char *p=out+y*stride+x*4;p[0]=p[1]=p[2]=0;
        p[3]=(unsigned char)cc_corner_alpha(x,y,w,h,radius);
    }
    return 1;
}
static int cc_copy_atlas(const uint32_t *atlas,unsigned char *out,unsigned w,unsigned h,
                         unsigned stride,unsigned size,int left,int top,unsigned scale) {
    if(!atlas || !out || ((uintptr_t)out&3u) || (stride&3u) || !w || !h || w>336 || h>128 || stride<w*4 || stride>2048 || size<stride*h ||
       (scale!=1 && scale!=2) || left < -1024 || left>1024 || top < -2048 || top>2048) return 0;
    /* Cache horizontal indices once; the common even phase remains one word
     * copy per interior pixel. Packed channel averages avoid per-channel
     * interpolation on every scrolling pixel. */
    uint16_t columns[336],neighbors[336];unsigned char phases[336];
    for(unsigned x=0;x<w;++x) {
        int px=left+(int)(x*scale),sx=px>=0?px/2:-((-px+1)/2),nx=sx+1;
        phases[x]=(unsigned char)(px-sx*2);
        if(sx<0)sx=0;if(sx>167)sx=167;
        if(nx<0)nx=0;if(nx>167)nx=167;
        columns[x]=(uint16_t)sx;neighbors[x]=(uint16_t)nx;
    }
    for(unsigned y=0;y<h;++y) {
        int py=top+(int)(y*scale),sy=py>=0?py/2:-((-py+1)/2),ny=sy+1;
        unsigned ay=(unsigned)(py-sy*2);
        if(sy<0)sy=0;if(sy>239)sy=239;
        if(ny<0)ny=0;if(ny>239)ny=239;
        const uint32_t *upper=atlas+(unsigned)sy*CC_ATLAS_W;
        const uint32_t *lower=atlas+(unsigned)ny*CC_ATLAS_W;
        for(unsigned x=0;x<w;++x) {
            unsigned char *q=out+y*stride+x*4;unsigned alpha=q[3];
            if(!alpha)continue;
            unsigned sx=columns[x],nx=neighbors[x],ax=phases[x];
            uint32_t a=upper[sx],pixel;
            if(!ax && !ay)pixel=a;
            else if(!ax || !ay) {
                uint32_t b=ax?upper[nx]:lower[sx];
                pixel=((a&0xfefefefeu)>>1)+((b&0xfefefefeu)>>1)+((a|b)&0x01010101u);
            } else {
                uint32_t b=upper[nx],c=lower[sx],d=lower[nx];
                uint32_t rb=((a&0x00ff00ffu)+(b&0x00ff00ffu)+(c&0x00ff00ffu)+(d&0x00ff00ffu)+0x00020002u)>>2;
                unsigned green=(((a>>8)&255u)+((b>>8)&255u)+((c>>8)&255u)+((d>>8)&255u)+2u)/4u;
                pixel=0xff000000u|(rb&0x00ff00ffu)|(green<<8);
            }
            if(alpha==255u) {*(uint32_t *)(void *)q=pixel;continue;}
            for(unsigned channel=0;channel<3;++channel)
                q[channel]=(unsigned char)((((pixel>>(channel*8u))&255u)*alpha+127u)/255u);
        }
    }
    return 1;
}
#endif
