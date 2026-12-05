/* SPDX-License-Identifier: AGPL-3.0-only */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "cube_cc_pixels.h"
static uint32_t atlas[CC_ATLAS_W * CC_ATLAS_H];
static unsigned char output[16 * 48];
static int clamp(int x, int maximum) { return x < 0 ? 0 : x > maximum ? maximum : x; }
int main(void) {
    for (unsigned i = 0; i < CC_ATLAS_W * CC_ATLAS_H; ++i)
        atlas[i] = 0xff000000u | ((i * 1234567u) & 0xffffffu);
    const int origins[] = {-1024,-3,-2,-1,0,1,2,3,167,334,335,1024};
    for (unsigned scale = 1; scale <= 2; ++scale)
        for (unsigned ix = 0; ix < sizeof(origins)/sizeof(origins[0]); ++ix)
            for (unsigned iy = 0; iy < sizeof(origins)/sizeof(origins[0]); ++iy) {
                int left = origins[ix], top = origins[iy];
                memset(output, 0x63, sizeof(output));
                assert(cc_prepare_mask(output, 7, 9, 48, sizeof(output), 2));
                unsigned char masks[16 * 48]; memcpy(masks, output, sizeof(output));
                assert(cc_copy_atlas(atlas, output, 7, 9, 48, sizeof(output), left, top, scale));
                for (unsigned y = 0; y < 9; ++y) for (unsigned x = 0; x < 7; ++x) {
                    int px = left + (int)(x * scale), py = top + (int)(y * scale);
                    int sx = px >= 0 ? px / 2 : -((-px + 1) / 2);
                    int sy = py >= 0 ? py / 2 : -((-py + 1) / 2);
                    unsigned ax = (unsigned)(px - 2 * sx), ay = (unsigned)(py - 2 * sy);
                    unsigned alpha = masks[y * 48 + x * 4 + 3];
                    for (unsigned c = 0; c < 3; ++c) {
                        unsigned sum = 0;
                        for (unsigned dy = 0; dy < 2; ++dy) for (unsigned dx = 0; dx < 2; ++dx) {
                            unsigned weight = (dx ? ax : 2u - ax) * (dy ? ay : 2u - ay);
                            unsigned pixel = atlas[clamp(sy + (int)dy, 239) * CC_ATLAS_W + clamp(sx + (int)dx, 167)];
                            sum += ((pixel >> (c * 8)) & 255u) * weight;
                        }
                        unsigned expected = (((sum + 2u) / 4u) * alpha + 127u) / 255u;
                        assert(output[y * 48 + x * 4 + c] == expected);
                    }
                    assert(output[y * 48 + x * 4 + 3] == alpha);
                }
                for (unsigned y = 0; y < 9; ++y)
                    for (unsigned pad = 28; pad < 48; ++pad) assert(output[y * 48 + pad] == 0x63);
            }
    puts("PASS feature pixel sampler: exact single-pixel phases, negative/offscreen clamping, premultiplied corners and untouched stride padding");
    return 0;
}
