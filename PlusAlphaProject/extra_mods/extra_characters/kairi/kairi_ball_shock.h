/* The EX2 Kairi's blasts (Shinki-Hatsudou, type 0, and Shinki-Hatsudou-Kai, type 2) against the other side's fireballs. The game
 * only tests a ball against another while its bit 1 of +0x10C1 is set and with its hit radius: five frames and 40 units here, much
 * less than the sphere that is drawn, so a Hadou-Ken at the very same height (-304 and -305) went through it. During the ball x
 * ball pass (0x80122404, the window sagat/sagat_ball_shock.h explains) every blast that is on screen counts as able to clash, KBS_RADIUS
 * wide; right after it everything of his goes back to what it was. The other ball keeps what the pass did to it (state 3, its own
 * end), and the blast goes on, as in EX2. How the blast hits a fighter does not change.
 *
 * The including file provides psx_mod_read_byte and psx_mod_write_byte (tools/tests/test_kairi_ball_shock.py builds it against a
 * fake memory). */
#ifndef KAIRI_BALL_SHOCK_H
#define KAIRI_BALL_SHOCK_H

#include <stdint.h>

#define KBS_BALLS     0x801DF158u /* ball objects: side * 0x2188 + index * 0x10C4, two per side */
#define KBS_SIDE_STEP 0x2188u
#define KBS_BALL_STEP 0x10C4u
#define KBS_TYPE      0x02u
#define KBS_STATE     0x04u   /* 0 to 3 alive, 5 fading; 6 frees it */
#define KBS_STEP      0x05u   /* step of the state; the pass clears it with the state */
#define KBS_PHASE     0x06u   /* 0 = still in his hands, 1 to 3 = the blast */
#define KBS_BLAST     0x07u   /* 1 = the sphere is drawn */
#define KBS_HIT       0x10C0u /* u8 hit radius */
#define KBS_FLAGS     0x10C1u /* bit 1: can hit and clash */
#define KBS_RADIUS    0x60u

static struct { uint8_t live, state, step, radius, flags; } s_kbs[2][2];

/* Puts back exactly what `enter` changed; returns how many blasts met a ball. */
static uint32_t kairi_ball_shock_leave(void) {
    uint32_t n = 0;
    for (uint32_t side = 0; side < 2; ++side) {
        for (uint32_t i = 0; i < 2; ++i) {
            if (!s_kbs[side][i].live) continue;
            const uint32_t obj = KBS_BALLS + side * KBS_SIDE_STEP + i * KBS_BALL_STEP;
            n += psx_mod_read_byte(obj + KBS_STATE) == 3u && s_kbs[side][i].state != 3u;
            psx_mod_write_byte(obj + KBS_STATE, s_kbs[side][i].state);
            psx_mod_write_byte(obj + KBS_STEP, s_kbs[side][i].step);
            psx_mod_write_byte(obj + KBS_HIT, s_kbs[side][i].radius);
            psx_mod_write_byte(obj + KBS_FLAGS, s_kbs[side][i].flags);
            s_kbs[side][i].live = 0;
        }
    }
    return n;
}

static void kairi_ball_shock_enter(const uint8_t kairi_side[2]) {
    (void)kairi_ball_shock_leave();     /* nothing is live between the two sites; a stray window is closed, never stacked */
    for (uint32_t side = 0; side < 2; ++side) {
        if (!kairi_side[side]) continue;
        for (uint32_t i = 0; i < 2; ++i) {
            const uint32_t obj = KBS_BALLS + side * KBS_SIDE_STEP + i * KBS_BALL_STEP;
            const uint8_t type = psx_mod_read_byte(obj + KBS_TYPE), state = psx_mod_read_byte(obj + KBS_STATE);
            if (!psx_mod_read_byte(obj) || (type != 0u && type != 2u) || !state || state > 5u) continue;
            if (!psx_mod_read_byte(obj + KBS_PHASE) || !psx_mod_read_byte(obj + KBS_BLAST)) continue;
            s_kbs[side][i].live = 1;
            s_kbs[side][i].state = state;
            s_kbs[side][i].step = psx_mod_read_byte(obj + KBS_STEP);
            s_kbs[side][i].radius = psx_mod_read_byte(obj + KBS_HIT);
            s_kbs[side][i].flags = psx_mod_read_byte(obj + KBS_FLAGS);
            psx_mod_write_byte(obj + KBS_HIT, s_kbs[side][i].radius > KBS_RADIUS ? s_kbs[side][i].radius : KBS_RADIUS);
            psx_mod_write_byte(obj + KBS_FLAGS, s_kbs[side][i].flags | 2u);
        }
    }
}

#endif
