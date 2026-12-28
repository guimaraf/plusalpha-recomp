/* Teste isolado de sagat_damage.h (compilado e executado por test_sagat_damage.py): os combos gravados no treino do EX2 (Sagat
 * contra o Ken parado, vida 200), acerto por acerto, com os pontos de cada nivel no rank 4 (o do Versus). */
#include <stdio.h>
#include "../../extra_mods/extra_characters/sagat/sagat_damage.h"

typedef struct { uint8_t points, air; uint16_t flags; uint8_t want; } Step;
static int fails;

static void combo(const char* name, const Step* s, int n, int total) {
    int life = 200, sum = 0;
    for (int i = 0; i < n; ++i) {
        const SagatHit h = {.level = s[i].points, .option = 32, .flags = s[i].flags, .airborne = s[i].air, .combo = (uint8_t)i,
                            .defense = 4, .life = (uint8_t)life};
        const int d = (int)sagat_ex2_damage(&h);
        if (d != s[i].want) { printf("FALHA %s, acerto %d: %d, no video %d\n", name, i + 1, d, s[i].want); ++fails; }
        life -= d;
        sum += d;
    }
    if (sum != total) { printf("FALHA %s: total %d, no video %d\n", name, sum, total); ++fails; }
}
#define COMBO(name, total, ...) do { const Step s[] = {__VA_ARGS__}; combo(name, s, (int)(sizeof(s) / sizeof(s[0])), total); } while (0)
#define ONE(name, want, ...) do { const SagatHit h = {__VA_ARGS__}; const unsigned d = sagat_ex2_damage(&h); \
    if (d != (want)) { printf("FALHA %s: %u\n", name, d); ++fails; } } while (0)
#define TWO {1, 1, 0, 2}
#define TWO4 TWO, TWO, TWO, TWO

int main(void) {
    COMBO("Tiger Storm", 120, {40, 0, 0, 35}, {40, 0, 0, 32}, {28, 1, 0, 21}, TWO4, TWO4, TWO4, TWO4);
    COMBO("Tiger Cannon", 30, {35, 0, 0, 30});
    COMBO("voadora HK, MK, Tiger Blow HP", 68, {26, 0, 0, 22}, {19, 0, 0, 15}, {20, 0, 0, 15}, {10, 1, 0, 6}, TWO4, TWO);
    COMBO("voadora HK, agachado MK, Tiger Cannon", 60, {26, 0, 0, 22}, {15, 0, 0, 12}, {35, 0, 0, 26});
    COMBO("voadora HK, agachado MK, Tiger Cyclone", 84, {26, 0, 0, 22}, {15, 0, 0, 12}, {18, 0, 0, 13}, {11, 0, 0, 7}, {20, 0, 0, 13},
          {11, 1, 0, 5}, TWO4, TWO, TWO);
    COMBO("arremesso de soco", 35, {40, 0, 0x40, 35});
    COMBO("arremesso de chute", 23, {15, 0, 0x240, 13}, {6, 0, 0x240, 5}, {6, 0, 0x40, 5});
    ONE("defesa: no minimo 1", 1, .level = 10, .option = 32, .guarded = 1, .defense = 4, .life = 200);
    ONE("defesa: no maximo 12", 12, .level = 141, .option = 44, .guarded = 1, .defense = 0, .life = 200);
    ONE("combo longo para no indice 10", 12, .level = 25, .option = 32, .combo = 40, .defense = 4, .life = 200);
    ONE("pouca vida reduz", 13, .level = 25, .option = 32, .defense = 4, .life = 6);
    ONE("opcao DAMAGE", 48, .level = 40, .option = 44, .defense = 4, .life = 200);
    ONE("nivel que o combo nao reduz", 17, .level = 20, .option = 32, .flags = 0x100, .combo = 8, .airborne = 1, .defense = 4, .life = 200);
    if (!fails) printf("OK\n");
    return fails != 0;
}
