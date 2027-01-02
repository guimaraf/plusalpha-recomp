/* Moves from Street Fighter EX2 Plus for the game's own fighters, one plugin each (Character Patches, offline Versus only). Without
 * the player's EX2 disc the fighter stays as he is. docs/PATCHES.md has the moves; tools/<fighter>_patch_recipe.py, what is written
 * and where; ex2_patch.c, how.
 *
 *  Allen ("explusalpha.patch.allen"): level 3 Final Justice Fist (214214 + the three punches). Made for this port and the only one
 *  here that takes nothing from EX2; its damage and the light on his fist are in allen_fist.c.
 *  Guile ("explusalpha.patch.guile"): super Sonic Boom, from the arcade EX2 (charge back, 6 4 6 + punch), and level 3 Sonic Boom
 *  Typhoon (the same + the three punches). Opening Gambit, which had that command, becomes 236236 + punch.
 *  Ryu ("explusalpha.patch.ryu"): level 3 Shin Shoryuken (236236 + the three punches). Sagat uses the same slot: his PAC does not
 *  pass the checks and his side is left alone.
 *  C. Jack ("explusalpha.patch.cjack"): super Grand Slam Crusher (236236 + punch) and level 3 Home Run King (the same + the three
 *  punches). Blanka uses the same slot, with the same care.
 *  Zangief ("explusalpha.patch.zangief"): special Daikaku (MP + LK), from EX2's Darun, a parry: it takes one hit, a blow or a
 *  fireball (zangief_daikaku.h). Super Aerial Russian Slam (214214 + kick), his own in EX2: a throw that only grabs who is in the
 *  air. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "ex2_patch.h"

#include "allen_patch_recipe.h"
#include "cjack_patch_recipe.h"
#include "guile_patch_recipe.h"
#include "ryu_patch_recipe.h"
#include "zangief_patch_recipe.h"
#include "zangief_daikaku.h"

#include <stdint.h>

#define ROWS(rows) rows, sizeof(rows) / sizeof((rows)[0])

/* The hooks of a fighter: the runtime calls back without a context, so each one has its own five. */
#define EX2_FIGHTER(who, patch, rows, specials) \
    static Ex2PatchState s_##who; \
    static void who##_activate(void) { ex2_patch_reset(&s_##who); } \
    static void who##_pac1(struct CPUState* cpu, uint32_t address) { (void)cpu; (void)address; ex2_patch_sheet(&patch, 0); } \
    static void who##_pac2(struct CPUState* cpu, uint32_t address) { (void)cpu; (void)address; ex2_patch_sheet(&patch, 1); } \
    static void who##_overlay(struct CPUState* cpu, uint32_t address) { \
        (void)address; \
        (void)ex2_patch_overlay(&patch, &s_##who, cp_side(cpu, patch.fighter)); \
    } \
    static void who##_list(struct CPUState* cpu, uint32_t address) { (void)address; ex2_patch_list(&patch, cpu, ROWS(rows), specials); } \
    PSX_MOD_CONSTRUCTOR(psx_register_##who##_patch_plugin) { \
        static const char id[] = "explusalpha.patch." #who; \
        (void)psx_mod_register_activation_plugin(id, who##_activate); \
        (void)psx_mod_register_instruction_plugin(id, EP_SITE_PAC1, EP_WORD_PAC, who##_pac1); \
        (void)psx_mod_register_instruction_plugin(id, EP_SITE_PAC2, EP_WORD_PAC, who##_pac2); \
        (void)psx_mod_register_instruction_plugin(id, CP_SITE_OVL, CP_WORD_OVL, who##_overlay); \
        (void)psx_mod_register_instruction_plugin(id, EP_SITE_LIST, EP_WORD_LIST, who##_list); \
    }

static const Ex2PatchRow k_allen_rows[] = {{{1, 0x06, 0x06, 0x05, 0x00, 0x00, 0x00, 0x28, 0xFF, 0xFF, 0xFF, 0xFF}, "Final Justice Fist"}};  /* 214 214 + P P P lv3 */
EX2_FIGHTER(allen, alp_patch, k_allen_rows, 0)

static const Ex2PatchRow k_guile_rows[] = {
    {{1, 0x07, 0x07, 0x05, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, "Opening Gambit"},        /* the game's row: 236 236 + P */
    {{1, 0x0C, 0x27, 0x0D, 0x1E, 0x05, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, "Super Sonic Boom"},      /* charge 4, 6 4 6 + P */
    {{1, 0x0C, 0x27, 0x0D, 0x1E, 0x05, 0x00, 0x00, 0x00, 0x28, 0xFF, 0xFF}, "Sonic Boom Typhoon"}};   /* charge 4, 6 4 6 + P P P lv3 */
EX2_FIGHTER(guile, glp_patch, k_guile_rows, 0)

static const Ex2PatchRow k_ryu_rows[] = {{{1, 0x07, 0x07, 0x05, 0x00, 0x00, 0x00, 0x28, 0xFF, 0xFF, 0xFF, 0xFF}, "Shin-Shoryu-Ken"}};   /* 236 236 + P P P lv3 */
EX2_FIGHTER(ryu, ryp_patch, k_ryu_rows, 0)

static const Ex2PatchRow k_cjack_rows[] = {
    {{1, 0x07, 0x07, 0x05, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, "Grand Slam Crusher"},    /* 236 236 + P */
    {{1, 0x07, 0x07, 0x05, 0x00, 0x00, 0x00, 0x28, 0xFF, 0xFF, 0xFF, 0xFF}, "Home Run King"}};        /* 236 236 + P P P lv3 */
EX2_FIGHTER(cjack, cjp_patch, k_cjack_rows, 0)

static const Ex2PatchRow k_zangief_rows[] = {
    {{0, 0x03, 0x00, 0x05, 0x02, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, "Daikaku"},               /* M P + L K */
    {{1, 0x06, 0x06, 0x05, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}, "Aerial Russian Slam"}};  /* 214 214 + K */
EX2_FIGHTER(zangief, zgp_patch, k_zangief_rows, 1)

static void zangief_hit(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t side = (cpu->gpr[4] - CP_FIGHTER) / CP_FIGHTER_STEP;
    if (side >= 2 || cpu->gpr[4] != CP_FIGHTER + side * CP_FIGHTER_STEP || psx_mod_read_byte(CP_MODE) != 1u ||
        psx_mod_read_byte(cpu->gpr[4] + 2u) != zgp_patch.fighter) return;
    const uint32_t* entry = zgp_patch.side[side].patches[zgp_patch.npatches - zgp_patch.nentries];
    if (psx_mod_read_word(entry[0]) == entry[1]) zangief_daikaku_hit(cpu, cpu->gpr[4]);     /* the side has the move */
}
PSX_MOD_CONSTRUCTOR(psx_register_zangief_daikaku) {
    (void)psx_mod_register_function_entry_plugin("explusalpha.patch.zangief", ZD_SITE, zangief_hit);
}
