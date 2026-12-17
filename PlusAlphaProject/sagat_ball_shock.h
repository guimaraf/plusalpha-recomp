/* Sagat's ball x ball "shock sphere" (the EX2 objects 0x20/0x21 keep a second sphere for colliding with other balls:
 * center y = body y + 0x20 on the high variants, radius 0x30 for the Tiger Shot and 0x50 for the Tiger Cannon, against
 * the body sphere of radius 0x20 that the ball x fighter test uses). The alpha reads one y (+0x16) and one radius
 * (+0x10C0) for both tests, so the owner's code (sagat_special_recipe.py / sagat_super_recipe.py) stores two bytes in the
 * alignment slack of each ball object: +0x10C2 = signed y offset of the shock sphere, +0x10C3 = its radius (0 = none), and
 * the plugin applies them ONLY while 0x80122404 (the ball x ball pass called from 0x801228D0) runs: one instruction
 * hook right before the `jal` (0x80122900) switches y and radius, one right after it (0x80122908) puts the exact original
 * values back. Nothing else runs in between, so no state outlives the window. Only the two ball objects of a side whose
 * fighter is Sagat are touched; every other ball (Ryu's, other fighters') is left alone.
 *
 * The logic is independent of the plugin framework: the including file provides psx_mod_read_byte/half and
 * psx_mod_write_byte/half (tools/tests/test_sagat_ball_shock.py builds it against a fake memory). */
#ifndef SAGAT_BALL_SHOCK_H
#define SAGAT_BALL_SHOCK_H

#include <stdint.h>

#define SBS_SITE_ENTER 0x80122900u /* jal 0x80122404 (ball x ball pass): the hook runs right before it */
#define SBS_WORD_ENTER 0x0C048901u
#define SBS_SITE_LEAVE 0x80122908u /* lui a0,0x1F80: the first instruction after the call and its delay slot */
#define SBS_WORD_LEAVE 0x3C041F80u

#define SBS_BALLS     0x801DF158u /* ball objects: side * 0x2188 + index * 0x10C4, two per side */
#define SBS_SIDE_STEP 0x2188u
#define SBS_BALL_STEP 0x10C4u
#define SBS_Y         0x16u   /* s16 collision y */
#define SBS_RADIUS    0x10C0u /* u8 collision radius */
#define SBS_FLAGS     0x10C1u /* bit 1: can hit/clash */
#define SBS_DY        0x10C2u /* s8 shock y offset (Sagat's code) */
#define SBS_SHOCK     0x10C3u /* u8 shock radius (Sagat's code); 0 = no shock sphere */

static struct {
    uint8_t live;
    uint8_t radius;
    int8_t dy;
} s_sbs[2][2];

/* Right before the ball x ball pass: for each active, clash-capable ball of a Sagat side whose shock radius is set,
 * y += dy and the radius becomes the shock radius. Returns how many balls were switched. */
static uint32_t sagat_ball_shock_leave(void);

static uint32_t sagat_ball_shock_enter(const uint8_t sagat_side[2]) {
    uint32_t n = 0;
    (void)sagat_ball_shock_leave(); /* nothing is live between the two sites; a stray window is closed, never stacked */
    for (uint32_t side = 0; side < 2; ++side) {
        if (!sagat_side[side]) continue;
        for (uint32_t i = 0; i < 2; ++i) {
            const uint32_t obj = SBS_BALLS + side * SBS_SIDE_STEP + i * SBS_BALL_STEP;
            if (s_sbs[side][i].live || !psx_mod_read_byte(obj) || !(psx_mod_read_byte(obj + SBS_FLAGS) & 2u)) continue;
            const uint8_t shock = psx_mod_read_byte(obj + SBS_SHOCK);
            if (!shock) continue;
            s_sbs[side][i].live = 1;
            s_sbs[side][i].radius = psx_mod_read_byte(obj + SBS_RADIUS);
            s_sbs[side][i].dy = (int8_t)psx_mod_read_byte(obj + SBS_DY);
            psx_mod_write_half(obj + SBS_Y, (uint16_t)(psx_mod_read_half(obj + SBS_Y) + (uint16_t)(int16_t)s_sbs[side][i].dy));
            psx_mod_write_byte(obj + SBS_RADIUS, shock);
            ++n;
        }
    }
    return n;
}

/* Right after the pass: put back exactly what `enter` changed (y modulo 2^16, original radius). */
static uint32_t sagat_ball_shock_leave(void) {
    uint32_t n = 0;
    for (uint32_t side = 0; side < 2; ++side) {
        for (uint32_t i = 0; i < 2; ++i) {
            if (!s_sbs[side][i].live) continue;
            const uint32_t obj = SBS_BALLS + side * SBS_SIDE_STEP + i * SBS_BALL_STEP;
            psx_mod_write_half(obj + SBS_Y, (uint16_t)(psx_mod_read_half(obj + SBS_Y) - (uint16_t)(int16_t)s_sbs[side][i].dy));
            psx_mod_write_byte(obj + SBS_RADIUS, s_sbs[side][i].radius);
            s_sbs[side][i].live = 0;
            ++n;
        }
    }
    return n;
}

#endif
