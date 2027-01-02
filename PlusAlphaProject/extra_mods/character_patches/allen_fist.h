/* Allen's level 3 (tools/allen_patch_recipe.py), the parts that do not depend on the plugin framework: the damage it deals and the
 * light on his fist. tools/tests/test_allen_fist.c calls them directly.
 *
 * Everything comes from three numbers the game already keeps (step, animation frame, frames he has been holding), so there is no
 * state here: savestates and the KO replay show the same picture, and the light goes out by itself when he is hit. */
#ifndef ALLEN_FIST_H
#define ALLEN_FIST_H

#include <stdint.h>

/* Fixed, by the owner's rule (2027-01-02): 50% of a full life, 10% when guarded. It was 65%, but it links from a jump-in and a
 * strong normal, and that took 85%. Holding the punches does not change it. */
#define AF_DAMAGE       100u
#define AF_GUARDED      20u

#define AF_QUADS        8u
#define AF_STEP_WIND    1u          /* +5 of the fighter */
#define AF_STEP_PUNCH   2u
#define AF_STEP_HOLD    3u
#define AF_LIT          3u          /* the super flash is over: the fist lights up */
#define AF_THROWN       11u         /* first frame of the punch */
#define AF_FADE         26u
#define AF_OUT          36u
#define AF_LAST_CALL    240u        /* of the 300 frames he can hold: the light starts to blink */

typedef struct AfQuad {
    uint8_t u, v, size;             /* square picture of the game's effect page at (704, 0) */
    uint8_t back;                   /* how many frames behind the fist (the trail of the punch) */
    int16_t half;                   /* half of the side, in units of the world */
    uint32_t color;                 /* 0xBBGGRR, 0x80 = as in the picture */
} AfQuad;

static uint32_t af_color(uint32_t r, uint32_t g, uint32_t b, uint32_t level) {      /* level: 256 = as given */
    r = r * level >> 8;
    g = g * level >> 8;
    b = b * level >> 8;
    return (r > 255u ? 255u : r) | (g > 255u ? 255u : g) << 8 | (b > 255u ? 255u : b) << 16;
}

static AfQuad af_ball(int32_t half, uint32_t back, uint32_t level) {                /* soft red ball */
    const AfQuad q = {48, 0, 47, (uint8_t)back, (int16_t)half, af_color(0xD0, 0x14, 0x08, level)};
    return q;
}

static AfQuad af_star(int32_t half, uint32_t back, uint32_t level) {                /* bright core with rays */
    const AfQuad q = {0, 0, 47, (uint8_t)back, (int16_t)half, af_color(0xFF, 0x60, 0x28, level)};
    return q;
}

/* The pictures of this frame, back to front; returns how many (0 = no light). */
static uint32_t af_light(uint32_t step, int32_t frame, uint32_t held, AfQuad out[AF_QUADS]) {
    static const int8_t beat[8] = {0, 4, 8, 11, 12, 10, 7, 3};
    uint32_t n = 0;
    if (held > 300u) held = 300u;
    const int32_t grow = (int32_t)(held < 90u ? held * 2u / 3u : 60u + (held - 90u) / 7u);      /* 0..90, fast at first */
    if (step == AF_STEP_HOLD) {
        const uint32_t cell = (held >> 1) & 15u;                                    /* rays that close in on the fist, 32 frames */
        const int32_t pulse = beat[(held >> (held < AF_LAST_CALL ? 1 : 0)) & 7u];
        const uint32_t blink = held >= AF_LAST_CALL && (held & 2u) ? 400u : 256u;
        const AfQuad rays = {(uint8_t)((cell & 7u) * 32u), (uint8_t)(96u + (cell >> 3) * 32u), 31, 0, (int16_t)(130 + grow / 2),
                             af_color(0xFF, 0x58, 0x20, 256)};
        out[n++] = af_ball(44 + grow * 2 / 3 + pulse, 0, blink);
        out[n++] = rays;
        out[n++] = af_star(26 + grow / 3 + pulse / 2, 0, blink);
    } else if (step == AF_STEP_WIND && frame >= (int32_t)AF_LIT) {
        out[n++] = af_ball(44 + grow * 2 / 3, 0, 256);                              /* as big as it got while he held */
        out[n++] = af_star(26 + grow / 3, 0, 256);
    } else if (step == AF_STEP_PUNCH && frame >= (int32_t)AF_THROWN && frame < (int32_t)AF_OUT) {
        const uint32_t age = (uint32_t)frame - AF_THROWN;
        const uint32_t level = frame < (int32_t)AF_FADE ? 256u : 256u * (AF_OUT - (uint32_t)frame) / (AF_OUT - AF_FADE);
        for (uint32_t i = 4; i; --i)                                                /* the trail, while he slides */
            if (age >= i) out[n++] = af_ball(74 - 9 * (int32_t)i, i, level * (5u - i) / 6u);
        if (age < 16u) {                                                            /* a ring that opens as the fist leaves */
            const AfQuad ring = {(uint8_t)((age >> 1) * 32u), 192, 31, 0, (int16_t)(90 + 5 * (int32_t)age), af_color(0xFF, 0x50, 0x20, 256)};
            out[n++] = ring;
        }
        out[n++] = af_ball(80, 0, level);
        out[n++] = af_star(54, 0, level);
    }
    return n;
}

#endif
