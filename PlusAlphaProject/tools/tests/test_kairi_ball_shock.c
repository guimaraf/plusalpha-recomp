/* Teste isolado de kairi_ball_shock.h contra uma memoria falsa (compilado e executado por test_kairi_ball_shock.py). */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint8_t g_mem[0x5000];                       /* janela: 0x801DF158 .. +0x5000 */
#define BASE 0x801DF158u
static uint8_t psx_mod_read_byte(uint32_t a) { return g_mem[a - BASE]; }
static void psx_mod_write_byte(uint32_t a, uint8_t v) { g_mem[a - BASE] = v; }

#include "../../extra_mods/extra_characters/kairi/kairi_ball_shock.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FALHA linha %d: %s\n", __LINE__, #c); ++fails; } } while (0)

static uint32_t obj(uint32_t side, uint32_t i) { return KBS_BALLS + side * KBS_SIDE_STEP + i * KBS_BALL_STEP; }
static void make(uint32_t side, uint32_t i, uint8_t type, uint8_t state, uint8_t phase, uint8_t radius, uint8_t flags) {
    const uint32_t o = obj(side, i);
    psx_mod_write_byte(o, 2);
    psx_mod_write_byte(o + KBS_TYPE, type);
    psx_mod_write_byte(o + KBS_STATE, state);
    psx_mod_write_byte(o + KBS_PHASE, phase);
    psx_mod_write_byte(o + KBS_BLAST, phase != 0);
    psx_mod_write_byte(o + KBS_HIT, radius);
    psx_mod_write_byte(o + KBS_FLAGS, flags);
}
static uint8_t at(uint32_t side, uint32_t i, uint32_t off) { return psx_mod_read_byte(obj(side, i) + off); }

int main(void) {
    const uint8_t p1[2] = {1, 0}, p2[2] = {0, 1}, none[2] = {0, 0};
    uint8_t before[sizeof g_mem];
    /* o estouro vale no comeco, no meio e sumindo; na mao, livre ou solto, nao */
    for (uint8_t state = 0; state < 8; ++state) {
        for (uint8_t phase = 0; phase < 4; ++phase) {
            memset(g_mem, 0, sizeof g_mem);
            make(0, 0, 0, state, phase, 0x28, 0x11);
            make(1, 0, 0, 1, 1, 0x20, 0x13);                                /* a magia do outro lado nunca muda aqui */
            memcpy(before, g_mem, sizeof before);
            kairi_ball_shock_enter(p1);
            const int on = state >= 1 && state <= 5 && phase;
            CHECK(at(0, 0, KBS_HIT) == (on ? KBS_RADIUS : 0x28) && at(0, 0, KBS_FLAGS) == (on ? 0x13 : 0x11));
            CHECK(at(1, 0, KBS_HIT) == 0x20 && at(1, 0, KBS_FLAGS) == 0x13);
            CHECK(kairi_ball_shock_leave() == 0);
            CHECK(!memcmp(before, g_mem, sizeof before));
        }
    }
    /* choque: a passada poe 3 nas duas e apaga a marca; a dele volta ao que era, a outra fica */
    memset(g_mem, 0, sizeof g_mem);
    make(1, 1, 2, 5, 3, 0x10, 0x11);
    make(0, 0, 0, 1, 0, 0x20, 0x13);
    psx_mod_write_byte(obj(1, 1) + KBS_STEP, 1);
    kairi_ball_shock_enter(p2);
    for (uint32_t s = 0; s < 2; ++s) {
        psx_mod_write_byte(obj(s, s) + KBS_STEP, 0);
        psx_mod_write_byte(obj(s, s) + KBS_STATE, 3);
        psx_mod_write_byte(obj(s, s) + KBS_FLAGS, 0x11);
    }
    CHECK(kairi_ball_shock_leave() == 1);
    CHECK(at(1, 1, KBS_STATE) == 5 && at(1, 1, KBS_HIT) == 0x10 && at(1, 1, KBS_FLAGS) == 0x11);
    CHECK(at(1, 1, KBS_STEP) == 1);
    CHECK(at(0, 0, KBS_STATE) == 3 && at(0, 0, KBS_FLAGS) == 0x11);
    CHECK(kairi_ball_shock_leave() == 0);
    /* a aura (tipo 4), o lado sem ele e o raio que ja e maior */
    make(0, 0, 4, 1, 1, 0xFF, 0x11);
    make(1, 0, 0, 1, 1, 0x28, 0x11);
    memcpy(before, g_mem, sizeof before);
    kairi_ball_shock_enter(p1);
    CHECK(!memcmp(before, g_mem, sizeof before));
    kairi_ball_shock_enter(none);
    CHECK(!memcmp(before, g_mem, sizeof before));
    make(0, 0, 2, 1, 1, 0x80, 0x11);
    kairi_ball_shock_enter(p1);
    CHECK(at(0, 0, KBS_HIT) == 0x80);
    if (!fails) puts("OK");
    return fails != 0;
}
