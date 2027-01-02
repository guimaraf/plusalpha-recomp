/* The light on Allen's fist (extra_mods/character_patches/allen_fist.h): pictures inside the effect page, sizes and colors in range, when
 * it is on and how it grows. Exit 0 = all good. */
#include "../../extra_mods/character_patches/allen_fist.h"
#include <stdio.h>

static int bad;
#define CHECK(c) do { if (!(c)) { printf("%d: %s\n", __LINE__, #c); ++bad; } } while (0)

static uint32_t look(uint32_t step, int32_t frame, uint32_t held, AfQuad q[AF_QUADS]) {
    const uint32_t n = af_light(step, frame, held, q);
    CHECK(n <= AF_QUADS);
    for (uint32_t i = 0; i < n; ++i) {
        CHECK(q[i].u + q[i].size < 256 && q[i].v + q[i].size < 256);
        CHECK(q[i].half > 0 && q[i].half < 256);
        CHECK(q[i].color && q[i].color < 0x1000000u);
        CHECK((q[i].color & 0xFFu) >= (q[i].color >> 8 & 0xFFu) && (q[i].color & 0xFFu) >= q[i].color >> 16);     /* red */
        CHECK(q[i].back <= 4);
    }
    return n;
}

int main(void) {
    AfQuad q[AF_QUADS];
    for (int f = -1; f < 110; ++f) {
        CHECK(!look(0, f, 0, q));
        CHECK((look(AF_STEP_WIND, f, 0, q) != 0) == (f >= 3));
        CHECK((look(AF_STEP_PUNCH, f, 0, q) != 0) == (f >= 11 && f < 36));
    }
    for (uint32_t t = 0; t < 1000; ++t) CHECK(look(AF_STEP_HOLD, 10, t, q) == 3);
    look(AF_STEP_HOLD, 10, 0, q);
    const int first = q[0].half;
    look(AF_STEP_HOLD, 10, 288, q);
    CHECK(q[0].half > 2 * first);                                   /* it grows while he holds */
    look(AF_STEP_WIND, 5, 288, q);
    CHECK(q[0].half > 2 * first);                                   /* and does not shrink when he lets go */
    for (uint32_t c = 0; c < 16; ++c) {                             /* sixteen pictures of rays, two frames each */
        look(AF_STEP_HOLD, 10, 2 * c, q);
        CHECK(q[1].u == (c & 7u) * 32u && q[1].v == 96u + (c >> 3) * 32u && q[1].size == 31);
    }
    CHECK(AF_DAMAGE * 100 == 50 * 200 && AF_GUARDED * 100 == 10 * 200);
    return bad != 0;
}
