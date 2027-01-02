/* kairi_eye.h alone: one spark per frame, where the eye is; it stays there, darkens and goes out. */
#include <stdio.h>

#include "../../extra_mods/extra_characters/kairi/kairi_eye.h"

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static int count(const KeState* s) {
    int n = 0;
    for (unsigned i = 0; i < KE_SPARKS; ++i) n += s->spark[i].life != 0;
    return n;
}

int main(void) {
    KeState s;
    ke_clear(&s);
    int16_t eye[3] = {0, -400, 10};
    for (int k = 0; k < 200; ++k) {
        eye[0] = (int16_t)(7 * k);                          /* he walks */
        ke_step(&s, eye);
        CHECK(count(&s) == (k < 14 ? k + 1 : 14));          /* what the EX2 draws: 14 */
        unsigned lives = 0;
        for (unsigned i = 0; i < KE_SPARKS; ++i) {
            const KeSpark* p = &s.spark[i];
            if (!p->life) continue;
            CHECK(p->life <= 14 && p->at[0] == eye[0] - 7 * (14 - p->life) && p->at[1] == -400 && p->at[2] == 10);
            lives |= 1u << p->life;
        }
        if (k >= 14) CHECK(lives == 0x7FFEu);               /* one of each brightness: an even trail */
    }
    KeSpark young = {.life = 14, .at = {0}}, old = {.life = 1, .at = {0}};
    s.clock = 1;                                            /* the colors recorded in the EX2, in two frames in a row */
    CHECK(ke_color(&s, &young) == 0xD2u && ke_color(&s, &old) == 0x0Fu);
    s.clock = 2;
    CHECK(ke_color(&s, &young) == 0xA8u && ke_color(&s, &old) == 0x0Cu);
    puts("OK");
    return 0;
}
