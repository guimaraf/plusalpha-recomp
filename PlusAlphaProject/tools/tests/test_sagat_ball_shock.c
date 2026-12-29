/* Teste isolado de sagat_ball_shock.h contra uma memoria falsa (compilado e executado por test_sagat_ball_shock.py). */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint8_t g_mem[0x5000];                       /* janela: 0x801DF158 .. +0x5000 */
#define BASE 0x801DF158u
static uint8_t psx_mod_read_byte(uint32_t a) { return g_mem[a - BASE]; }
static void psx_mod_write_byte(uint32_t a, uint8_t v) { g_mem[a - BASE] = v; }
static uint16_t psx_mod_read_half(uint32_t a) { return (uint16_t)(g_mem[a - BASE] | (g_mem[a - BASE + 1] << 8)); }
static void psx_mod_write_half(uint32_t a, uint16_t v) { g_mem[a - BASE] = (uint8_t)v; g_mem[a - BASE + 1] = (uint8_t)(v >> 8); }

#include "../../extra_mods/extra_characters/sagat/sagat_ball_shock.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FALHA linha %d: %s\n", __LINE__, #c); ++fails; } } while (0)

static uint32_t obj(uint32_t side, uint32_t i) { return SBS_BALLS + side * SBS_SIDE_STEP + i * SBS_BALL_STEP; }
static void make(uint32_t side, uint32_t i, uint8_t active, int16_t y, uint8_t radius, uint8_t flags, int8_t dy, uint8_t shock) {
    const uint32_t o = obj(side, i);
    psx_mod_write_byte(o, active);
    psx_mod_write_half(o + SBS_Y, (uint16_t)y);
    psx_mod_write_byte(o + SBS_RADIUS, radius);
    psx_mod_write_byte(o + SBS_FLAGS, flags);
    psx_mod_write_byte(o + SBS_DY, (uint8_t)dy);
    psx_mod_write_byte(o + SBS_SHOCK, shock);
}
static int16_t gy(uint32_t side, uint32_t i) { return (int16_t)psx_mod_read_half(obj(side, i) + SBS_Y); }
static uint8_t gr(uint32_t side, uint32_t i) { return psx_mod_read_byte(obj(side, i) + SBS_RADIUS); }

int main(void) {
    const uint8_t sag0[2] = {1, 0}, none[2] = {0, 0}, both[2] = {1, 1};
    /* Shot alto (dy 0x20, raio 0x30), Cannon alto (dy 0x20, raio 0x50), baixo (dy 0, raio 0x30) no lado do Sagat */
    memset(g_mem, 0, sizeof g_mem);
    make(0, 0, 2, -408, 0x20, 2, 0x20, 0x30);
    make(0, 1, 2, -424, 0x20, 2, 0x20, 0x50);
    CHECK(sagat_ball_shock_enter(sag0) == 2);
    CHECK(gy(0, 0) == -408 + 0x20 && gr(0, 0) == 0x30);
    CHECK(gy(0, 1) == -424 + 0x20 && gr(0, 1) == 0x50);
    CHECK(sagat_ball_shock_leave() == 2);
    CHECK(gy(0, 0) == -408 && gr(0, 0) == 0x20 && gy(0, 1) == -424 && gr(0, 1) == 0x20);   /* desfeito exato */
    CHECK(sagat_ball_shock_leave() == 0);                                                /* nada vivo: nada a desfazer */
    /* baixa: so o raio muda (dy 0) */
    make(0, 0, 2, -245, 0x20, 2, 0, 0x30);
    make(0, 1, 0, 0, 0, 0, 0, 0);
    CHECK(sagat_ball_shock_enter(sag0) == 1);
    CHECK(gy(0, 0) == -245 && gr(0, 0) == 0x30);
    sagat_ball_shock_leave();
    CHECK(gy(0, 0) == -245 && gr(0, 0) == 0x20);
    /* bola do Ryu (lado sem Sagat) com bytes marcados: intacta; o lado 1 do Sagat nao toca o 0 do Ryu e vice-versa */
    memset(g_mem, 0, sizeof g_mem);
    make(0, 0, 2, -304, 0x20, 2, 0x20, 0x30);                                           /* lado 0 = Ryu */
    make(1, 0, 2, -408, 0x20, 2, 0x20, 0x30);                                           /* lado 1 = Sagat */
    const uint8_t sag1[2] = {0, 1};
    CHECK(sagat_ball_shock_enter(sag1) == 1);
    CHECK(gy(0, 0) == -304 && gr(0, 0) == 0x20 && gy(1, 0) == -408 + 0x20 && gr(1, 0) == 0x30);
    sagat_ball_shock_leave();
    CHECK(gy(0, 0) == -304 && gr(0, 0) == 0x20 && gy(1, 0) == -408 && gr(1, 0) == 0x20);
    CHECK(sagat_ball_shock_enter(none) == 0);                                            /* nenhum lado Sagat: nada */
    CHECK(gy(1, 0) == -408 && gr(1, 0) == 0x20);
    /* sem marca (raio de choque 0), parada (+0 = 0) ou sem o bit 1: intactas */
    make(1, 0, 2, -408, 0x20, 2, 0x20, 0);
    make(1, 1, 0, -408, 0x20, 2, 0x20, 0x30);
    make(0, 0, 2, -408, 0x20, 0, 0x20, 0x30);
    CHECK(sagat_ball_shock_enter(both) == 0);
    CHECK(gy(1, 0) == -408 && gy(1, 1) == -408 && gy(0, 0) == -408);
    /* dy negativo e giro de 16 bits: restaura exato */
    make(1, 0, 2, -32768, 0x20, 2, -0x10, 0x30);
    make(1, 1, 2, 32767, 0x20, 2, 0x20, 0x30);
    CHECK(sagat_ball_shock_enter(both) == 2);
    CHECK(gy(1, 0) == 32752 && gy(1, 1) == -32737);                                      /* -32768 + (-16) e 32767 + 32 (mod 2^16) */
    sagat_ball_shock_leave();
    CHECK(gy(1, 0) == -32768 && gy(1, 1) == 32767 && gr(1, 0) == 0x20 && gr(1, 1) == 0x20);
    /* uma janela esquecida aberta nao empilha: o enter seguinte fecha a anterior antes de abrir outra */
    make(1, 0, 2, -408, 0x20, 2, 0x20, 0x30);
    make(1, 1, 0, 0, 0, 0, 0, 0);
    sagat_ball_shock_enter(sag1);
    sagat_ball_shock_enter(sag1);
    sagat_ball_shock_leave();
    CHECK(gy(1, 0) == -408 && gr(1, 0) == 0x20);
    /* Hadouken normal da Sakura (tipo 0xE, raio 0x14) contra o Sagat: vale 0x20 so na janela, sem mudar o y, dos dois lados */
    for (uint32_t s = 0; s < 2; ++s) {
        const uint8_t sag[2] = {(uint8_t)(s == 0), (uint8_t)(s == 1)};
        const uint32_t o = s ^ 1u;
        memset(g_mem, 0, sizeof g_mem);
        make(s, 0, 2, -408, 0x20, 2, 0x20, 0x30);
        make(o, 0, 2, -304, 0x14, 2, 0x11, 0x22);                                       /* sobras do objeto dela: ignoradas */
        psx_mod_write_byte(obj(o, 0) + SBS_TYPE, SBS_SAKURA_TYPE);
        CHECK(sagat_ball_shock_enter(sag) == 2);
        CHECK(gy(o, 0) == -304 && gr(o, 0) == 0x20);
        CHECK(gy(o, 0) - gy(s, 0) < gr(o, 0) + gr(s, 0));                                /* alto: 72 < 80 (era 68) */
        CHECK(-245 - gy(o, 0) < gr(o, 0) + 0x30);                                        /* baixo: 59 < 80 (ja era menor que 68; subir a bola 0x20 o perderia) */
        CHECK(sagat_ball_shock_leave() == 2);
        CHECK(gy(o, 0) == -304 && gr(o, 0) == 0x14);
        CHECK(sagat_ball_shock_enter(none) == 0 && gr(o, 0) == 0x14);                    /* sem Sagat na luta: nada */
        psx_mod_write_byte(obj(o, 0) + SBS_RADIUS, 0x2B);                                /* carregado: ja alcanca */
        CHECK(sagat_ball_shock_enter(sag) == 1 && gr(o, 0) == 0x2B);
        sagat_ball_shock_leave();
        psx_mod_write_byte(obj(o, 0) + SBS_RADIUS, 0x14);
        psx_mod_write_byte(obj(o, 0) + SBS_TYPE, 0);                                     /* outro tipo: intacto */
        CHECK(sagat_ball_shock_enter(sag) == 1 && gr(o, 0) == 0x14);
        sagat_ball_shock_leave();
    }
    /* Kikoken da Chun-Li (tipo 4, marca 3): encontra o Shot alto e o baixo, e volta exato; o Kiko-Sho (marcas 0 a 2) nao muda */
    for (uint32_t s = 0; s < 2; ++s) {
        const uint8_t sag[2] = {(uint8_t)(s == 0), (uint8_t)(s == 1)};
        const uint32_t o = s ^ 1u;
        for (uint8_t mark = 0; mark < 4; ++mark) {
            memset(g_mem, 0, sizeof g_mem);
            make(s, 0, 2, -408, 0x20, 2, 0x20, 0x30);
            make(s, 1, 2, -245, 0x20, 2, 0, 0x30);
            make(o, 0, 2, -288, 0x20, 2, 0x11, 0x22);
            psx_mod_write_byte(obj(o, 0) + SBS_TYPE, SBS_KIKOKEN_TYPE);
            psx_mod_write_byte(obj(o, 0) + SBS_MARK, mark);
            CHECK(sagat_ball_shock_enter(sag) == (mark == 3 ? 3u : 2u));
            CHECK(gy(o, 0) == (mark == 3 ? -304 : -288) && gr(o, 0) == (mark == 3 ? 0x30 : 0x20));
            for (uint32_t i = 0; mark == 3 && i < 2; ++i) {
                const int apart = gy(s, i) - gy(o, 0);
                CHECK((apart < 0 ? -apart : apart) < gr(s, i) + gr(o, 0));
            }
            sagat_ball_shock_leave();
            CHECK(gy(o, 0) == -288 && gr(o, 0) == 0x20);
            CHECK(sagat_ball_shock_enter(none) == 0 && gy(o, 0) == -288);
        }
    }
    printf(fails ? "FALHOU: %d\n" : "OK\n", fails);
    return fails != 0;
}
