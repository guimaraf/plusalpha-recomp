/* kairi_hair.h alone: links of a fixed length, out of the chest and above the floor, and the swing of the EX2. */
#include <stdio.h>

#include "../../extra_mods/extra_characters/kairi/kairi_hair.h"

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static float apart(const float a[3], const float b[3]) {
    const float d[3] = {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
    return kr_length(d);
}

/* stdin: frames of the EX2 in a line each: 15 numbers of the five joints, then root, upper, lower and push. Prints the largest
 * distance from the joints recorded, each frame started from the one before it, and with the hair left alone from the first. */
static int replay(void) {
    KrHair before, own;
    float n[27], step = 0.0f, run = 0.0f;
    int frames = 0;
    for (;; ++frames) {
        for (int i = 0; i < 27; ++i) if (scanf("%f", &n[i]) != 1) goto done;
        KrHair now;
        memcpy(now.node, n, sizeof(now.node));
        if (!frames) own = now;
        else {
            kr_step(&before, n + 15, n + 18, n + 21, n + 24);
            kr_step(&own, n + 15, n + 18, n + 21, n + 24);
            for (int i = 0; i <= KR_LINKS; ++i) {
                const float a = apart(before.node[i], now.node[i]), b = apart(own.node[i], now.node[i]);
                if (a > step) step = a;
                if (b > run) run = b;
            }
        }
        before = now;
    }
done:
    printf("%d %.2f %.2f\n", frames, step, run);
    return 0;
}

int main(int argc, char** argv) {
    (void)argv;
    if (argc > 1) return replay();
    const float chest[3] = {0.0f, -300.0f, 0.0f}, lower[3] = {0.0f, -240.0f, 0.0f}, push[3] = {-44.0f, -32.0f, 0.0f};
    float root[3] = {-40.0f, -400.0f, 0.0f};
    KrHair h;
    kr_gather(&h, root);
    for (int k = 0; k < 400; ++k) {
        root[0] = -40.0f + 60.0f * sinf((float)k * 0.1f);                    /* he moves, then stands */
        if (k > 200) root[0] = -40.0f;
        kr_step(&h, root, chest, lower, push);
        for (int i = 1; i <= KR_LINKS; ++i) {
            CHECK(h.node[i][1] <= 0.0f);
            CHECK(h.node[i][1] == 0.0f || fabsf(apart(h.node[i], h.node[i - 1]) - KR_LENGTH) < 0.01f);
        }
    }
    for (int i = 2; i <= KR_LINKS; ++i) {
        CHECK(h.node[i][0] < 0.0f);                                          /* down the back, not through the chest */
        CHECK(apart(h.node[i], chest) > KR_BALL - 20.0f && apart(h.node[i], lower) > KR_BALL - 20.0f);
    }
    for (int l = 0; l < KR_LINKS; ++l) {                                     /* z along the link, and a rotation */
        float m[3][3];
        kr_axes(&h, l, m);
        for (int c = 0; c < 3; ++c) CHECK(fabsf(h.node[l][c] + KR_LENGTH * m[c][2] - h.node[l + 1][c]) < 0.05f);
        for (int a = 0; a < 3; ++a)
            for (int b = 0; b < 3; ++b)
                CHECK(fabsf(m[0][a] * m[0][b] + m[1][a] * m[1][b] + m[2][a] * m[2][b] - (a == b)) < 0.001f);
    }
    root[1] = -20.0f;                                                        /* lying down: never under the floor */
    for (int k = 0; k < 60; ++k) kr_step(&h, root, chest, lower, push);
    CHECK(h.node[KR_LINKS][1] <= 0.0f);
    puts("OK");
    return 0;
}
