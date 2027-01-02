/* Zangief's Daikaku is a parry: each press takes one hit. 0x8015201C handles, once per side and frame, the hit the collision pass left in
 * the victim's +0x6C (the attacker: the other fighter or one of his objects). This hook runs before it:
 *   - a blow or a fireball on his body during the active frames is taken out (+0x6C = 0) before damage and reaction. The attacker sees
 *     what a guarded hit leaves, and his move goes on;
 *   - a fireball breaks up on his chest. One of several hits loses one, stays there and waits
 *     for the pause to end before the next.
 * The press is spent, and the next hit lands unless he parries again. He is free as soon
 * as the pause is over, and a new press is read during the pause. It works from the frame the command is accepted, even while a pause
 * or a super's flash still holds the animation (step 0). Throws are not taken.
 *
 * All the state is guest memory (+0x148C to +0x148E of the fighter), so savestates and replays need nothing. The including file provides struct
 * CPUState and the psx_mod_* calls; zangief_patch_recipe.h gives the state, the field and the active frames
 * (tools/tests/test_zangief_daikaku.py builds it against a fake memory). */
#pragma once

#include <stdint.h>

#define ZD_SITE          0x8015201Cu    /* a0 = victim */
#define ZD_FIGHTERS      0x801D4EA0u
#define ZD_FIGHTER_STEP  0x1528u
#define ZD_BALLS         0x801DF158u    /* side * 0x2188 + index * 0x10C4 */
#define ZD_RECORDS       0x801D1FC8u    /* hit records of each side */
#define ZD_PAUSES        0x801B2AF4u    /* pause rows by the high nibble of record byte 8 */
#define ZD_F_EFFECT      0x80123BA8u
#define ZD_F_SPARK       0x80123A94u
#define ZD_F_SFX         0x801690D4u
#define ZD_PAUSE         10u            /* both fighters, as in the game's own counter (0x801521C8) */
#define ZD_BALL_BACK     8u             /* a fireball of several hits comes back 16 frames after a parry (3 after a hit) */

static uint32_t zd_record(uint32_t attacker, uint32_t index) {
    return psx_mod_read_word(ZD_RECORDS + 4u * (psx_mod_read_byte(attacker + 0x70u) & 1u)) + 32u * index;
}

static void zd_pause(uint32_t who, uint32_t row, uint32_t frames) {
    psx_mod_write_byte(who + 0x75u, (uint8_t)row);
    psx_mod_write_byte(who + 0x74u, 0);
    psx_mod_write_byte(who + 0x73u, (uint8_t)frames);
}

/* Takes back the step `ball` has just moved (0x80159FD8: position -= velocity, then velocity += acceleration). */
static void zd_step_back(uint32_t ball) {
    for (uint32_t k = 0; k < 12u; k += 4u)
        psx_mod_write_word(ball + 0x10u + k, psx_mod_read_word(ball + 0x10u + k) + psx_mod_read_word(ball + 0x28u + k) -
                                                 psx_mod_read_word(ball + 0x34u + k));
}

/* A fireball of several hits comes back 3 frames after each one (+0xC, in state 2 or 3, step 1), drifting on meanwhile. After a parry it
 * waits for the pause to end, and then a little more: the rhythm of the last kicks of Chun-Li's Senretsu-Kyaku. It stays where it
 * touched him, as the parry does not push him back, until its hits run out or one lands (modes 0x14 up: hit or guarding). */
static void zd_hold_balls(uint32_t zangief) {
    const uint32_t balls = ZD_BALLS + (zangief == ZD_FIGHTERS ? 0x2188u : 0u);
    const int paused = psx_mod_read_byte(zangief + ZGP_PARRY) && psx_mod_read_byte(zangief + 0x73u) > 1u;
    if (!psx_mod_read_byte(zangief + ZGP_BALL)) return;
    int waiting = 0;
    for (uint32_t ball = balls; ball < balls + 0x2188u; ball += 0x10C4u) {
        const uint32_t state = psx_mod_read_byte(ball + 4u), left = psx_mod_read_half(ball + 0xCu);
        if (!psx_mod_read_byte(ball) || state > 3u) continue;
        waiting = 1;
        if (state < 2u || psx_mod_read_byte(ball + 5u) != 1u || !left || left > ZD_BALL_BACK) continue;
        if (paused) psx_mod_write_half(ball + 0xCu, ZD_BALL_BACK);
        if (!paused || left != 3u) zd_step_back(ball);          /* 3 in the pause: just set, it has not moved yet */
    }
    if (!waiting || psx_mod_read_byte(zangief + 0x1512u) >= 0x14u) psx_mod_write_byte(zangief + ZGP_BALL, 0);
}

/* `zangief`: a side that has the patch. */
static void zangief_daikaku_hit(struct CPUState* cpu, uint32_t zangief) {
    zd_hold_balls(zangief);
    if (psx_mod_read_byte(zangief + 0x1512u) != 0x13u || psx_mod_read_byte(zangief + 0x1517u) != ZGP_STATE ||
        psx_mod_read_byte(zangief + ZGP_USED)) return;
    const uint32_t attacker = psx_mod_read_word(zangief + 0x6Cu);
    if (!attacker || (psx_mod_read_byte(zangief + 5u) && psx_mod_read_half(zangief + 0x1DAu) >= ZGP_ACTIVE)) return;
    const uint32_t record = zd_record(attacker, psx_mod_read_byte(attacker + 0x72u)), flags = psx_mod_read_half(record + 0xCu);
    if (flags & 0xA0u) return;
    const int blow = attacker - ZD_FIGHTERS < 2u * ZD_FIGHTER_STEP;
    uint32_t bits = psx_mod_read_half(attacker + 0x70u) | 0x18u;                        /* touched, guarded */
    if ((flags & 0x4020u) == 0x4000u) bits |= 0x4000u;
    psx_mod_write_half(attacker + 0x70u, (uint16_t)bits);
    psx_mod_write_word(zangief + 0x6Cu, 0);
    psx_mod_write_byte(zangief + ZGP_USED, 1);
    if (blow) zd_pause(attacker, 15u, ZD_PAUSE);
    else {
        psx_mod_write_byte(zangief + ZGP_BALL, 1);
        zd_step_back(attacker);
        const uint32_t row = psx_mod_read_byte(record + 8u) >> 4;
        zd_pause(attacker, row, psx_mod_read_byte(psx_mod_read_word(ZD_PAUSES + 4u * row)));
    }
    psx_mod_write_byte(zangief + ZGP_PARRY, 1);
    zd_pause(zangief, 15u, ZD_PAUSE);
    const uint32_t flash = psx_mod_call_guest(cpu, ZD_F_EFFECT, ZD_SITE, 0, 0, 0, 0);
    if (flash) {
        psx_mod_write_byte(flash, 1);
        psx_mod_write_byte(flash + 2u, 10);
        psx_mod_write_byte(flash + 3u, (uint8_t)((psx_mod_read_byte(zangief + 0x70u) & 1u) + 2u));
    }
    const uint32_t spark = psx_mod_call_guest(cpu, ZD_F_SPARK, ZD_SITE, 0, 0, 0, 0);
    if (spark) {
        psx_mod_write_byte(spark, 1);
        psx_mod_write_byte(spark + 2u, 5);
    }
    for (uint32_t k = 0; k < 3u; ++k) {                         /* where they touched */
        const uint16_t at = psx_mod_read_half(zangief + 0x1394u + 2u * k);
        if (flash) psx_mod_write_half(flash + 0x3Au + 4u * k, at);
        if (spark) psx_mod_write_half(spark + 0xAAu + 4u * k, at);
    }
    (void)psx_mod_call_guest(cpu, ZD_F_SFX, ZD_SITE, zangief, 8, 0, 0);
}
