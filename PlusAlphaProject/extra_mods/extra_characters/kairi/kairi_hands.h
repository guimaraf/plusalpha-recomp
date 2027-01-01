/* The flames in the EX2 Kairi's hands: the numbers of the EX2 (overlay object 0x800355AC, step 0x8003585C), without touching
 * the game's memory, so tools/tests/test_kairi_hands.c can run them alone.
 *
 * From one full bar on, every third frame a flame is born in each hand, unless he used his level 3 aura. Each one lives 18
 * frames: it sinks a little, rises, stretches, trails behind the hand and darkens. The brightness doubles with each bar. */
#ifndef KAIRI_HANDS_H
#define KAIRI_HANDS_H

#include <math.h>
#include <stdint.h>
#include <string.h>

#define KH_HANDS      2u
#define KH_FLAMES     5u             /* per hand */
#define KH_PERIOD     3u             /* frames between two flames */
#define KH_LIFE       19u            /* age that kills */
#define KH_BAR        50u            /* gauge of one bar */
#define KH_PICTURES   7u
#define KH_RISE       120000         /* 16.16 per frame, y down */
#define KH_LIFT       (-50000)
#define KH_HEIGHT     0x11D0         /* hundredths of a unit */
#define KH_GROWTH     0x100
#define KH_HALF       38             /* half width, and the part below the centre */

typedef struct KhFlame {
    uint8_t age;                     /* 0 = free */
    uint8_t picture;
    uint8_t color[3];
    int32_t pos[3], vel[3], lift;    /* 16.16, from the hand */
    int32_t height;
} KhFlame;

typedef struct KhHand {
    int16_t at[3], before[3];        /* the hand, this frame and the one before */
    KhFlame flame[KH_FLAMES];
} KhHand;

typedef struct KhState {
    uint32_t rng, clock;
    uint8_t started;
    KhHand hand[KH_HANDS];
} KhState;

static inline void kh_clear(KhState* s, uint32_t seed) {
    memset(s, 0, sizeof(*s));
    s->rng = 0x9E3779B9u + seed;
}

static inline int32_t kh_rand(KhState* s) {         /* own generator: the game's is not touched */
    uint32_t x = s->rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    s->rng = x ? x : 1u;
    return (int32_t)((x >> 8) & 0x7FFFu);
}

static inline void kh_birth(KhState* s, KhFlame* f) {
    memset(f, 0, sizeof(*f));
    const int32_t speed = 0x4000 - kh_rand(s);
    const float turn = (float)(kh_rand(s) & 0xFFF) * 6.28318530718f / 4096.0f;
    const int32_t c = (int32_t)lrintf(4096.0f * cosf(turn)), n = (int32_t)lrintf(4096.0f * sinf(turn));
    const int32_t away = kh_rand(s) % 160;
    f->vel[0] = speed * c / 409;
    f->vel[1] = KH_RISE;
    f->vel[2] = speed * n / 409;
    f->pos[0] = away * c;
    f->pos[2] = away * n;
    f->lift = KH_LIFT * (1600 - 4 * away) / 1600;
    f->height = KH_HEIGHT;
    f->color[0] = f->color[1] = 0x78u;
    f->color[2] = 0xC8u;
    f->picture = (uint8_t)((uint32_t)kh_rand(s) % KH_PICTURES);
    f->age = 1;
}

/* One frame. `hands` = where the hands are; `burn` = new flames may be born. */
static inline void kh_step(KhState* s, int16_t hands[KH_HANDS][3], int burn) {
    const int birth = burn && s->clock % KH_PERIOD == 0;
    ++s->clock;
    for (uint32_t h = 0; h < KH_HANDS; ++h) {
        KhHand* hand = &s->hand[h];
        memcpy(hand->before, s->started ? hand->at : hands[h], sizeof(hand->before));
        memcpy(hand->at, hands[h], sizeof(hand->at));
        int born = !birth;
        for (uint32_t i = 0; i < KH_FLAMES; ++i) {
            KhFlame* f = &hand->flame[i];
            if (!f->age) {
                if (born) continue;
                kh_birth(s, f);
                born = 1;
            }
            if (f->age >= 2u) {                     /* it stays behind a hand that moves */
                static const int32_t drag[3] = {5, 6, 5};
                for (int k = 0; k < 3; ++k) f->pos[k] -= (hand->at[k] - hand->before[k]) / drag[k] * 65536;
            }
            if (++f->age >= KH_LIFE) {
                f->age = 0;
                continue;
            }
            f->color[0] = (uint8_t)(f->color[0] - 6u);
            f->color[1] = (uint8_t)(f->color[1] - 5u);
            f->color[2] = (uint8_t)(f->color[2] - 5u);
            for (int k = 0; k < 3; ++k) f->pos[k] += f->vel[k];
            f->vel[1] += f->lift;
            f->height += KH_GROWTH;
        }
    }
    s->started = 1;
}

static inline int kh_any(const KhState* s) {
    for (uint32_t h = 0; h < KH_HANDS; ++h)
        for (uint32_t i = 0; i < KH_FLAMES; ++i)
            if (s->hand[h].flame[i].age) return 1;
    return 0;
}

/* Color word of the packet, without the command: 3 bars = full, 2 = half, 1 = a quarter, and the last ones an eighth. */
static inline uint32_t kh_color(const KhFlame* f, uint32_t gauge) {
    const uint32_t bars = gauge / KH_BAR, shift = bars > 3u ? 0u : 3u - bars;
    return (uint32_t)(f->color[0] >> shift) | (uint32_t)(f->color[1] >> shift) << 8 | (uint32_t)(f->color[2] >> shift) << 16;
}

#endif
