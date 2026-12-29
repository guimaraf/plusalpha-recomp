/* Reach of Chun-Li's Kiko-Sho-Goku ball (the EX2 level 3). The alpha keeps a ball's hit radius in one byte (+0x10C0, at
 * most 255) and this ball needs 512, shrinking, so its real radius lives in a u16 at +0xEC0 of the ball object. One
 * instruction hook on the `jal 0x80121338` of the ball x body test (0x801222B0, in 0x8012216C) replaces a2, the ball
 * radius just loaded from +0x10C0, with that u16 — only when s3 is one of the four ball slots, holding a live Kiko-Sho
 * ball marked as level 3 and owned by a Chun-Li. Everything else is left as it is. Memory is only read and no state is
 * kept here, so rollback and savestates need nothing.
 *
 * The including file provides struct CPUState and psx_mod_read_byte/half/word
 * (tools/tests/test_chunli_ball_reach.py builds it against a fake memory). */
#ifndef CHUNLI_BALL_REACH_H
#define CHUNLI_BALL_REACH_H

#include <stdint.h>

#define CBR_SITE 0x801222B0u /* jal 0x80121338 (a0 ball center, a1 body sphere, a2 ball radius, a3 body radius) */
#define CBR_WORD 0x0C0484CEu

#define CBR_BALLS        0x801DF158u /* ball objects: side * 0x2188 + index * 0x10C4, two per side (0x80123CA8) */
#define CBR_SIDE_STEP    0x2188u
#define CBR_BALL_STEP    0x10C4u
#define CBR_FIGHTERS     0x801D4EA0u
#define CBR_FIGHTER_STEP 0x1528u
#define CBR_TYPE         0x02u       /* ball type */
#define CBR_RADIUS       0x0EC0u     /* u16 real radius of the new ball */
#define CBR_OWNER        0x10B4u     /* pointer to the fighter who threw it */
#define CBR_MARK         0x10BFu     /* u8 level mark */
#define CBR_KIKOSHO      4u
#define CBR_LEVEL3       2u
#define CBR_FIGHTER_ID   0x02u
#define CBR_CHUNLI       0x0Eu

static void chunli_ball_reach(struct CPUState* cpu, uint32_t address) {
    const uint32_t obj = cpu->gpr[19]; /* s3 */
    const uint32_t offset = obj - CBR_BALLS;
    (void)address;
    if (offset >= 2u * CBR_SIDE_STEP || (offset % CBR_SIDE_STEP != 0u && offset % CBR_SIDE_STEP != CBR_BALL_STEP)) return;
    if (!psx_mod_read_byte(obj) || psx_mod_read_byte(obj + CBR_TYPE) != CBR_KIKOSHO ||
        psx_mod_read_byte(obj + CBR_MARK) != CBR_LEVEL3) return;
    const uint32_t owner = psx_mod_read_word(obj + CBR_OWNER);
    if (owner != CBR_FIGHTERS && owner != CBR_FIGHTERS + CBR_FIGHTER_STEP) return;
    if (psx_mod_read_byte(owner + CBR_FIGHTER_ID) != CBR_CHUNLI) return;
    cpu->gpr[6] = psx_mod_read_half(obj + CBR_RADIUS); /* a2 */
}

#endif
