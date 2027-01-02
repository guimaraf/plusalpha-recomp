/* The long hair of the EX2 Kairi: the numbers of the EX2 (overlay object 0x80032D50, step 0x80033240), without touching the
 * game's memory, so tools/tests/test_kairi_hair.c can run them alone.
 *
 * Four links of 64 units hang from the nape, in world space (y down). Every frame each joint falls, is pushed out of two
 * spheres in the chest, which keeps the hair on his back, and is put back at its distance from the joint before it.
 *
 * The EX2 works in whole units and always rounds down; over many frames that decides where the hair comes to rest, so the
 * directions are rounded here in the same places. */
#ifndef KAIRI_HAIR_H
#define KAIRI_HAIR_H

#include <math.h>
#include <stdint.h>
#include <string.h>

#define KR_LINKS      4
#define KR_LENGTH     64.0f
#define KR_BALL       80.0f          /* radius of both spheres */
#define KR_HEAD       3u             /* bones */
#define KR_CHEST      2u
#define KR_ROOT       {-26.0f, 0.0f, -50.0f}     /* the nape, in the head's own axes */
#define KR_BALL_UPPER {64.0f, 0.0f, 0.0f}        /* in the chest's */
#define KR_BALL_LOWER {2.0f, 0.0f, 0.0f}
#define KR_PUSH       {-32.0f, 44.0f, 0.0f}      /* which way the spheres push: a direction of the chest */

typedef struct KrHair { float node[KR_LINKS + 1][3]; } KrHair;

static inline float kr_length(const float v[3]) { return sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); }

static inline void kr_gather(KrHair* h, const float root[3]) {
    for (int i = 0; i <= KR_LINKS; ++i) memcpy(h->node[i], root, sizeof(h->node[i]));
}

static inline void kr_ball(float p[3], const float before[3], const float ball[3], const float push[3]) {
    float d[3], way[3];
    for (int c = 0; c < 3; ++c) {
        const float at = floorf(ball[c]);
        d[c] = floorf(p[c]) - at;
        way[c] = floorf((floorf(before[c]) + floorf(push[c]) - at) / 2.0f);
    }
    const float size = kr_length(way);
    if (kr_length(d) >= KR_BALL || size < 0.001f) return;
    for (int c = 0; c < 3; ++c) p[c] += (floorf(ball[c]) + way[c] * KR_BALL / size - p[c]) / 4.0f;
}

/* One frame. */
static inline void kr_step(KrHair* h, const float root[3], const float upper[3], const float lower[3], const float push[3]) {
    for (int c = 0; c < 3; ++c) h->node[0][c] = floorf(root[c]);
    for (int i = 1; i <= KR_LINKS; ++i) {
        float *p = h->node[i], d[3];
        const float* before = h->node[i - 1];
        p[1] += 10.0f - 0.5f * (float)i;
        kr_ball(p, before, upper, push);
        kr_ball(p, before, lower, push);
        for (int c = 0; c < 3; ++c) d[c] = floorf((p[c] - before[c]) / 2.0f);
        const float size = kr_length(d);
        for (int c = 0; c < 3; ++c) p[c] = before[c] + (size > 0.001f ? d[c] * KR_LENGTH / size : c == 1 ? KR_LENGTH : 0.0f);
        if (p[1] > 0.0f) p[1] = 0.0f;                     /* the floor */
    }
}

/* Axes of link `l` (columns x, y, z; z runs along it), as the EX2 turns them (0x80033B98). */
static inline void kr_axes(const KrHair* h, int l, float m[3][3]) {
    float d[3];
    for (int c = 0; c < 3; ++c) d[c] = h->node[l + 1][c] - h->node[l][c];
    const float flat = sqrtf(d[0] * d[0] + d[2] * d[2]), size = kr_length(d);
    const float sx = size > 0.001f ? -d[1] / size : 0.0f, cx = size > 0.001f ? flat / size : 1.0f;
    const float sy = flat > 0.001f ? d[0] / flat : 0.0f, cy = flat > 0.001f ? d[2] / flat : 1.0f;
    const float o[3][3] = {{cy, sx * sy, sy * cx}, {0.0f, cx, -sx}, {-sy, sx * cy, cx * cy}};
    memcpy(m, o, sizeof(o));
}

#endif
