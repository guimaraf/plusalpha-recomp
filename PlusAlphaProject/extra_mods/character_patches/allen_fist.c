/* Allen's level 3 ("explusalpha.patch.allen", Character Patches, offline Versus only): a charged Justice Fist, made for this port.
 * 214214 + the three punches, three bars; holding them keeps him charging for up to five seconds. docs/PATCHES.md has the numbers.
 *
 * The move itself is game code written by tools/allen_patch_recipe.py and ex2_patch.c, and it takes nothing from EX2. Here are the
 * damage, which the game's own levels cannot give in one blow, and the light on his fist. The pictures are the gray ones of the
 * game's effect page, which is always in video memory; the red comes from the color of each quad. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "ex2_patch.h"
#include "allen_fist.h"
#include "allen_patch_recipe.h"

#include <stdint.h>

#define AL_SITE_DAMAGE  0x8015C5ECu /* damage function (0x8015C054), final value: s1 = damage, s2 = who takes it */
#define AL_WORD_DAMAGE  0x964214F2u
#define AL_SITE_DRAW    0x8010C1E0u /* entry of the body draw: a0 = fighter */
#define AL_WORD_DRAW    0x27BDFFD8u
#define AL_BONES        0x1FCu      /* + 0xC0 * bone; matrix +0x48 (3x3 s16), translation +0x5C */
#define AL_FIST         7u
#define AL_REACH        0x1C        /* the centre of the fist, along the bone */
#define AL_CAMERA       0x801D19B4u /* world -> camera: 3x3 s16, then 3 x s32 at +0x14 */
#define AL_FACING       0x801D1A04u /* the rotation that turns a flat picture to the camera */
#define AL_BUFFER       0x801D7974u
#define AL_OT           0x801D78F8u
#define AL_OT_BASE      0x7Cu       /* entry = OT + 0x7C + 4 * (depth / 8), as the game's effects */
#define AL_OT_FIRST     0x31u
#define AL_OT_COUNT     0x3CFu
#define AL_NEARER       5
#define AL_RTPT         0x4A280030u
#define AL_TPAGE        0x002Bu     /* (704, 0), 4 bpp, additive */
#define AL_CLUT         0x7F10u     /* (256, 508): sixteen grays */
#define AL_PACKET       0x28u       /* POLY_FT4 */
_Static_assert(2u * AF_QUADS * AL_PACKET <= ALP_GLOW_BYTES, "packet area");

static uint32_t s_vblanks, s_drawn[2];

/* The side has the move (the overlay points to our decision) and `fighter` is doing it. */
static int al_punching(uint32_t side, uint32_t fighter) {
    if (psx_mod_read_byte(CP_MODE) != 1u || psx_mod_read_byte(fighter + 2u) != alp_patch.fighter ||
        psx_mod_read_byte(fighter + 0x1512u) != 0x13u || psx_mod_read_byte(fighter + 0x1517u) != ALP_STATE) return 0;
    const uint32_t* entry = alp_patch.side[side].patches[alp_patch.npatches - alp_patch.nentries];
    return psx_mod_read_word(entry[0]) == entry[1];
}

static int al_side(uint32_t fighter, uint32_t* side) {
    *side = (fighter - CP_FIGHTER) / CP_FIGHTER_STEP;
    return *side < 2u && fighter == CP_FIGHTER + *side * CP_FIGHTER_STEP;
}

static void allen_damage(struct CPUState* cpu, uint32_t address) {
    (void)address;
    uint32_t side;
    const uint32_t target = cpu->gpr[18], hitter = psx_mod_read_word(target + 0x6Cu);
    if (!al_side(target, &side) || !al_side(hitter, &side) || !al_punching(side, hitter) || psx_mod_read_byte(hitter + 0x72u) != ALP_RECORD) return;
    cpu->gpr[17] = psx_mod_read_half(hitter + 0x70u) & 0x10u ? AF_GUARDED : AF_DAMAGE;
    psx_mod_counter_add("patch.allen_fist_hit", 1);
}

static void al_matrix(uint32_t at, int32_t m[3][3]) {
    for (uint32_t k = 0; k < 9u; ++k) m[k / 3u][k % 3u] = (int16_t)psx_mod_read_half(at + 2u * k);
}

static void al_light(const struct CPUState* cpu, uint32_t side, uint32_t fighter) {
    AfQuad quads[AF_QUADS];
    const uint32_t n = af_light(psx_mod_read_byte(fighter + 5u), (int16_t)psx_mod_read_half(fighter + 0x1DAu),
                                psx_mod_read_word(fighter + ALP_WAIT), quads);
    if (!n) return;
    static struct CPUState gte;                                     /* a copy with the game's projection */
    int32_t cam[3][3], face[3][3], flat[3][3], fist[3], step[3] = {0, 0, 0};
    gte = *cpu;
    al_matrix(AL_CAMERA, cam);
    al_matrix(AL_FACING, face);
    for (int r = 0; r < 3; ++r)
        for (int c = 0; c < 3; ++c) flat[r][c] = (cam[r][0] * face[0][c] + cam[r][1] * face[1][c] + cam[r][2] * face[2][c]) >> 12;
    const int32_t* m = &flat[0][0];
    for (int k = 0; k < 4; ++k) gte.gte_ctrl[k] = ((uint32_t)m[2 * k] & 0xFFFFu) | (uint32_t)m[2 * k + 1] << 16;
    gte.gte_ctrl[4] = (uint32_t)m[8];
    const uint32_t bone = fighter + AL_BONES + 0xC0u * AL_FIST;
    for (uint32_t r = 0; r < 3u; ++r)
        fist[r] = (int32_t)psx_mod_read_word(bone + 0x5Cu + 4u * r) + (((int16_t)psx_mod_read_half(bone + 0x48u + 6u * r) * AL_REACH) >> 12);
    step[0] = (int32_t)psx_mod_read_word(fighter + 0x28u) >> 16;    /* the game subtracts the speed from the position */
    step[2] = (int32_t)psx_mod_read_word(fighter + 0x30u) >> 16;
    const uint32_t buffer = psx_mod_read_word(AL_BUFFER) & 1u, ot = psx_mod_read_word(AL_OT);
    uint32_t at = alp_patch.side[side].data + alp_patch.data_bytes - ALP_GLOW_BYTES + buffer * (ALP_GLOW_BYTES / 2u);
    for (uint32_t i = 0; i < n; ++i, at += AL_PACKET) {
        const AfQuad* q = &quads[i];
        int32_t world[3];
        for (int r = 0; r < 3; ++r) world[r] = fist[r] + step[r] * q->back;
        for (uint32_t r = 0; r < 3u; ++r)
            gte.gte_ctrl[5 + r] = psx_mod_read_word(AL_CAMERA + 0x14u + 4u * r) +
                                  (uint32_t)((cam[r][0] * world[0] + cam[r][1] * world[1] + cam[r][2] * world[2]) >> 12);
        const uint32_t low = (uint16_t)q->half, high = (uint16_t)-q->half;
        gte.gte_data[0] = high | high << 16;
        gte.gte_data[2] = gte.gte_data[4] = low | low << 16;
        gte.gte_data[1] = gte.gte_data[3] = gte.gte_data[5] = 0;
        gte_execute(&gte, AL_RTPT);
        const uint32_t depth = gte.gte_data[17] & 0xFFFFu, slot = (depth >> 3) - AL_NEARER;
        if (!depth || slot - AL_OT_FIRST >= AL_OT_COUNT) continue;
        const uint32_t xy0 = gte.gte_data[12], xy1 = gte.gte_data[14], entry = ot + AL_OT_BASE + 4u * slot, link = psx_mod_read_word(entry);
        const uint32_t uv0 = q->u | (uint32_t)q->v << 8, uv1 = (q->u + (uint32_t)q->size) | (q->v + (uint32_t)q->size) << 8;
        const uint32_t packet[AL_PACKET / 4u] = {
            (link & 0x00FFFFFFu) | 9u << 24, 0x2E000000u | q->color, xy0, AL_CLUT << 16 | uv0,
            (xy1 & 0xFFFFu) | (xy0 & 0xFFFF0000u), AL_TPAGE << 16 | (uv0 & 0xFF00u) | (uv1 & 0xFFu),
            (xy0 & 0xFFFFu) | (xy1 & 0xFFFF0000u), (uv1 & 0xFF00u) | (uv0 & 0xFFu), xy1, uv1};
        for (uint32_t k = 0; k < AL_PACKET / 4u; ++k) psx_mod_write_code_word(at + 4u * k, packet[k]);
        psx_mod_write_word(entry, (link & 0xFF000000u) | (at & 0x00FFFFFFu));
    }
}

static void allen_draw(struct CPUState* cpu, uint32_t address) {
    (void)address;
    uint32_t side;
    const uint32_t fighter = cpu->gpr[4];
    if (!al_side(fighter, &side) || s_drawn[side] == s_vblanks || !al_punching(side, fighter)) return;
    s_drawn[side] = s_vblanks;                                      /* a packet can be linked only once per frame */
    al_light(cpu, side, fighter);
}

static void allen_vblank(void) {
    ++s_vblanks;
}

PSX_MOD_CONSTRUCTOR(psx_register_allen_fist) {
    (void)psx_mod_register_vblank_plugin("explusalpha.patch.allen", allen_vblank);
    (void)psx_mod_register_instruction_plugin("explusalpha.patch.allen", AL_SITE_DAMAGE, AL_WORD_DAMAGE, allen_damage);
    (void)psx_mod_register_instruction_plugin("explusalpha.patch.allen", AL_SITE_DRAW, AL_WORD_DRAW, allen_draw);
}
