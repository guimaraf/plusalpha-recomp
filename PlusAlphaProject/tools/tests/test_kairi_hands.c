/* kairi_hands.h alone: when the flames are born, how long they live, how they move and how bright they are. */
#include <stdio.h>

#include "../../extra_mods/extra_characters/kairi/kairi_hands.h"

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static int count(const KhState* s, int h) {
    int n = 0;
    for (unsigned i = 0; i < KH_FLAMES; ++i) n += s->hand[h].flame[i].age != 0;
    return n;
}

int main(void) {
    KhState s;
    int16_t hands[2][3] = {{100, -400, 20}, {200, -390, 0}};
    kh_clear(&s, 0);
    for (int k = 0; k < 40; ++k) kh_step(&s, hands, 0);
    CHECK(!kh_any(&s));                                     /* no bar, no flame */

    for (int k = 0; k < 60; ++k) kh_step(&s, hands, 1);
    CHECK(count(&s, 0) == 5 && count(&s, 1) == 5);          /* what the EX2 draws: 5 per hand */
    unsigned pictures = 0;
    for (int k = 0; k < 600; ++k) {
        kh_step(&s, hands, 1);
        for (int h = 0; h < 2; ++h)
            for (unsigned i = 0; i < KH_FLAMES; ++i) {
                const KhFlame* f = &s.hand[h].flame[i];
                if (!f->age) continue;
                CHECK(f->picture < KH_PICTURES && f->age >= 2 && f->age < KH_LIFE);
                pictures |= 1u << f->picture;
                const int n = f->age - 1;                   /* the colors recorded in the EX2 follow this line */
                CHECK(f->color[0] == 0x78 - 6 * n && f->color[1] == 0x78 - 5 * n && f->color[2] == 0xC8 - 5 * n);
                CHECK(f->height == KH_HEIGHT + KH_GROWTH * n);
                CHECK(f->pos[0] >> 16 > -60 && f->pos[0] >> 16 < 60 && f->pos[1] >> 16 > -110 && f->pos[1] >> 16 < 20);
            }
    }
    CHECK(pictures == 0x7Fu);

    for (int k = 0; k < 17; ++k) kh_step(&s, hands, 0);     /* the bar is spent: the last ones die out */
    CHECK(!kh_any(&s));

    kh_clear(&s, 1);                                        /* first frame: no jump from the origin */
    kh_step(&s, hands, 1);
    kh_step(&s, hands, 1);
    CHECK(s.hand[0].flame[0].pos[0] >> 16 > -60 && s.hand[0].flame[0].pos[0] >> 16 < 60);
    const int32_t x = s.hand[0].flame[0].pos[0], v = s.hand[0].flame[0].vel[0];
    hands[0][0] += 50;                                      /* the hand goes 50 to the right: the flame stays 10 behind */
    kh_step(&s, hands, 1);
    CHECK(s.hand[0].flame[0].pos[0] == x + v - 10 * 65536);

    const KhFlame f = {.age = 2, .color = {0xA0, 0x50, 0x48}};
    CHECK(kh_color(&f, 150) == 0x4850A0u && kh_color(&f, 149) == 0x242850u && kh_color(&f, 50) == 0x121428u && kh_color(&f, 49) == 0x090A14u);
    puts("OK");
    return 0;
}
