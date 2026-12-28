/* Damage of Sagat's hits, by the EX2 rule (its 0x801AA800) instead of the alpha's (0x8015C320..0x8015C5E8).
 *
 * The levels of the two games are nearly the same, but the rules around them are not: the EX2 weakens a combo from its
 * second hit on (the alpha, from the fifth), draws no random -3..+3 and takes the opponent's defense from throws too.
 * With the alpha's rule his Tiger Storm took 145 of the 200 points of life where the EX2 takes 120. The numbers of this
 * rule were checked hit by hit against recordings of the EX2 (tools/tests/test_sagat_damage.c).
 *
 * Independent of the plugin framework: sagat_moves.c reads the fields and the test calls it directly. */
#ifndef SAGAT_DAMAGE_H
#define SAGAT_DAMAGE_H

#include <stdint.h>

typedef struct SagatHit {
    uint8_t level;      /* points of the hit record's level (EX2 0x801D83E8) at the attacker's rank */
    uint8_t option;     /* DAMAGE option, 32 = as is (0x801B5810, the same in both games) */
    uint16_t flags;     /* hit record +0xC: 0x2 less chip damage, 0x40 throw, 0x100 not weakened by the combo */
    uint8_t guarded;
    uint8_t airborne;   /* who takes it is off the ground */
    uint8_t cpu;        /* the attacker is played by the machine */
    uint8_t combo;      /* hits the combo already had */
    uint8_t defense;    /* of who takes it, in 1/32 */
    uint8_t life;       /* left before this hit */
} SagatHit;

/* 1/32 taken off by the hits before this one (0..10): attacker played by a person, by the machine */
static const uint8_t sd_combo[2][11] = {{0, 2, 4, 6, 8, 8, 10, 10, 12, 12, 14}, {0, 2, 4, 8, 10, 12, 14, 16, 18, 18, 18}};
static const uint8_t sd_air[2][11] = {{0, 0, 0, 4, 5, 6, 6, 8, 10, 11, 12}, {0, 0, 2, 4, 6, 7, 8, 10, 12, 12, 14}};
/* {life above this, 1/32 taken off} */
static const uint8_t sd_life[8][2] = {{50, 0}, {40, 2}, {30, 2}, {20, 4}, {15, 6}, {10, 8}, {5, 12}, {0, 16}};

static uint32_t sagat_ex2_damage(const SagatHit* h) {
    int32_t d = (int32_t)(((uint32_t)h->level << 16) * h->option >> 5);
#define SD_TAKE(n) (d -= (int32_t)((d * (int64_t)(n)) >> 5))
    if (!(h->flags & 0x40u)) {
        const uint32_t cpu = h->cpu ? 1u : 0u, n = h->combo > 10u ? 10u : h->combo;
        if (h->guarded) SD_TAKE(h->flags & 0x2u ? 0x1A : 0x1C);
        else if (!(h->flags & 0x100u)) {
            if (h->airborne) SD_TAKE(sd_air[cpu][n]);
            SD_TAKE(sd_combo[cpu][n]);
        }
    }
    SD_TAKE(h->defense);
    if (!(h->flags & 0x40u)) {
        uint32_t k = 0;
        while (k < 7u && h->life <= sd_life[k][0]) ++k;
        SD_TAKE(sd_life[k][1]);
    }
#undef SD_TAKE
    const uint32_t points = d > 0 ? (uint32_t)d >> 16 : 0u;
    if (h->guarded) return points < 1u ? 1u : points > 12u ? 12u : points;
    return points < 2u ? 2u : points;
}

#endif
