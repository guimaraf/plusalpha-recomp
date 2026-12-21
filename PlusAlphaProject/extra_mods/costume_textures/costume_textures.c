/* Costumes: swaps the texture of a costume with a painted one, offline modes only (plugin "explusalpha.costumes").
 *
 * The fighter PAC is read to RAM at 0x8004E800 (side 1) and 0x80098200 (side 2); the instruction right after each read
 * (the same sites the Extra Characters plugin hooks: 0x8018E4F0 / 0x8018E5D0, word 0x3C03801D) sees the whole PAC in RAM.
 * There we locate the costume's TIM (section table at the PAC start), copy it to a buffer, let costume_texture_apply()
 * check the CRCs of the original page and palettes, and write back only the words that changed. The CRC guard identifies the
 * page: no fighter or costume id is needed to apply (a PAC from another fighter fails the guard and is left alone). Nothing is
 * kept between calls, so each load is independent and rollback-safe. Online matches clear the mod plan: the original stays. */
#include "mod_plugins.h"
#include "cpu_state.h"

#include "costume_texture.h"
#include "costume_textures_recipe.h"

#include <stdint.h>

#define CT_SITE_PAC1    0x8018E4F0u /* first instruction after the side 1 PAC read */
#define CT_SITE_PAC2    0x8018E5D0u /* same, side 2 */
#define CT_WORD_PAC     0x3C03801Du
#define CT_PAC_BASE_1   0x8004E800u
#define CT_PAC_BASE_2   0x80098200u
#define CT_PAC_WINDOW   0x60000u    /* sanity bound for a PAC (P08 is 0x4BBDC bytes, longer than the 0x49A00 between the bases) */
#define CT_FIGHTER_ID   0x801D4EA0u /* + side * 0x1528 + 2: fighter id of the side */
#define CT_FIGHTER_STEP 0x1528u

static uint8_t s_tim[COSTUME_TEX_BYTES];

typedef struct {
    uint32_t section;
    uint32_t fighter;
    const CostumeTextureEntry* entry;
    const char* applied;
    const char* already;
    const char* guard;
} CostumeSwap;

static const CostumeSwap k_swaps[] = {
    {CTX_CJACK3_SECTION, CTX_CJACK3_FIGHTER, &ctx_cjack3, "costumes.cjack3_applied", "costumes.cjack3_already", "costumes.cjack3_guard"},
};

static void ct_swap(uint32_t side, const CostumeSwap* s) {
    const uint32_t base = side ? CT_PAC_BASE_2 : CT_PAC_BASE_1;
    const uint32_t off = psx_mod_read_word(base + 4u * s->section);
    uint32_t i;
    int r;
    if (off < 4u * 11u || (off & 3u) || off > CT_PAC_WINDOW || CT_PAC_WINDOW - off < COSTUME_TEX_BYTES) return;
    for (i = 0; i < COSTUME_TEX_BYTES; i += 4u) {
        const uint32_t v = psx_mod_read_word(base + off + i);
        s_tim[i] = (uint8_t)v;
        s_tim[i + 1u] = (uint8_t)(v >> 8);
        s_tim[i + 2u] = (uint8_t)(v >> 16);
        s_tim[i + 3u] = (uint8_t)(v >> 24);
    }
    r = costume_texture_apply(s_tim, COSTUME_TEX_BYTES, s->entry);
    if (r == COSTUME_TEX_APPLIED) {
        for (i = 0; i < COSTUME_TEX_BYTES; i += 4u) {
            const uint32_t v = (uint32_t)s_tim[i] | (uint32_t)s_tim[i + 1u] << 8 | (uint32_t)s_tim[i + 2u] << 16 |
                               (uint32_t)s_tim[i + 3u] << 24;
            if (v != psx_mod_read_word(base + off + i)) psx_mod_write_word(base + off + i, v);
        }
        psx_mod_counter_add(s->applied, 1);
    } else if (r == COSTUME_TEX_ALREADY) {
        psx_mod_counter_add(s->already, 1);
    } else if (r == COSTUME_TEX_GUARD && psx_mod_read_byte(CT_FIGHTER_ID + side * CT_FIGHTER_STEP + 2u) == s->fighter) {
        psx_mod_counter_add(s->guard, 1);   /* the right fighter but not the expected original page: left untouched */
    }
}

static void ct_side(uint32_t side) {
    uint32_t i;
    for (i = 0; i < sizeof(k_swaps) / sizeof(k_swaps[0]); ++i) ct_swap(side, &k_swaps[i]);
}

static void costumes_pac1(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    ct_side(0);
}

static void costumes_pac2(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    ct_side(1);
}

PSX_MOD_CONSTRUCTOR(psx_register_costumes_plugin) {
    static const char id[] = "explusalpha.costumes";
    (void)psx_mod_register_instruction_plugin(id, CT_SITE_PAC1, CT_WORD_PAC, costumes_pac1);
    (void)psx_mod_register_instruction_plugin(id, CT_SITE_PAC2, CT_WORD_PAC, costumes_pac2);
}
