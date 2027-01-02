/* The red sparks of the EX2 Kairi's eye: the numbers of the EX2 (overlay object 0x80032D50, draw 0x80034E84), without touching the
 * game's memory, so tools/tests/test_kairi_eye.c can run them alone.
 *
 * Every frame one spark is born at the eye and stays where it was born, darkening, until it goes out 14 frames later. Standing
 * still they pile up on the eye; when he moves they are left behind as a trail. */
#ifndef KAIRI_EYE_H
#define KAIRI_EYE_H

#include <stdint.h>
#include <string.h>

#define KE_SPARKS     16u
#define KE_LIFE       15u            /* at birth; the first picture already has one less */
#define KE_HALF       4              /* half side of the square */
#define KE_BONE       3u             /* the head */
#define KE_EYE_X      0x27           /* the eye, in the head's own axes */
#define KE_EYE_Y      0x0A
#define KE_EYE_Z      (-0x35)

typedef struct KeSpark {
    uint8_t life;                    /* 0 = free */
    int16_t at[3];
} KeSpark;

typedef struct KeState {
    uint32_t clock;
    KeSpark spark[KE_SPARKS];
} KeState;

static inline void ke_clear(KeState* s) { memset(s, 0, sizeof(*s)); }

/* One frame. `eye` = where the eye is. */
static inline void ke_step(KeState* s, const int16_t eye[3]) {
    ++s->clock;
    for (uint32_t i = 0; i < KE_SPARKS; ++i)
        if (!s->spark[i].life) {
            s->spark[i].life = KE_LIFE;
            memcpy(s->spark[i].at, eye, sizeof(s->spark[i].at));
            break;
        }
    for (uint32_t i = 0; i < KE_SPARKS; ++i)
        if (s->spark[i].life) --s->spark[i].life;
}

/* Color word of the packet, without the command: only red, and it flickers from one frame to the next. */
static inline uint32_t ke_color(const KeState* s, const KeSpark* k) { return k->life * (s->clock & 1u ? 15u : 12u); }

#endif
