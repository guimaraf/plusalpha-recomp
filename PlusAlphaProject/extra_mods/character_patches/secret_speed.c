/* Akuma ("explusalpha.patch.akuma", with Shin Akuma) and Evil Ryu ("explusalpha.patch.evilryu"), Character Patches, offline
 * Versus only: their level 3 Shungoku-Satsu becomes Evil Sakura's in speed (40 units per frame instead of 20, over the same
 * distance as hers) and damage (60% of the life bar instead of 75%). Cost, command, start-up and recovery are the disc's.
 * docs/PATCHES.md has the numbers.
 *
 * A few words per fighter (secret_speed_recipe.h), written right after the overlay is read (0x8018ED60, where the PAC is
 * already in RAM) and only over the disc's own words or ours. No state is kept: savestates carry the change in RAM. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "character_patches.h"

#include "secret_speed_recipe.h"

#include <stdint.h>

#define SSP_AKUMA       0x10u
#define SSP_SHIN_AKUMA  0x11u
#define SSP_EVIL_RYU    0x12u
#define SSP_EXE         0x00101000u /* the executable, physical: overlays and PACs are below it */

/* A `jal` into the overlay itself moves with the side; the others go to the executable. */
static uint32_t ssp_word(const uint32_t* row, uint32_t delta) {
    return row[1] >> 24 == 0x0Cu && (row[1] & 0x03FFFFFFu) << 2 < SSP_EXE ? row[1] + (delta >> 2) : row[1];
}

static void ssp_apply(uint32_t side, const uint32_t (*rows)[3]) {
    const uint32_t delta = cp_ovl_base[side] - cp_ovl_base[0];
    for (uint32_t i = 0; i < SSP_ROWS; ++i) {
        const uint32_t now = psx_mod_read_word(rows[i][0] + delta);
        if (now != ssp_word(rows[i], delta) && now != rows[i][2]) {
            psx_mod_counter_add("patch.secret_speed_guard", 1);
            return;
        }
    }
    for (uint32_t i = 0; i < SSP_ROWS; ++i) {
        const uint32_t at = rows[i][0] + delta, word = ssp_word(rows[i], delta);
        if (at >= cp_pac_base[side]) psx_mod_write_word(at, word);      /* data */
        else psx_mod_write_code_word(at, word);
    }
    psx_mod_counter_add("patch.secret_speed_applied", 1);
}

static void ssp_akuma_overlay(struct CPUState* cpu, uint32_t address) {
    uint32_t side = cp_side(cpu, SSP_AKUMA);
    (void)address;
    if (side >= 2u) side = cp_side(cpu, SSP_SHIN_AKUMA);
    if (side < 2u) ssp_apply(side, ssp_akuma);
}

static void ssp_evil_ryu_overlay(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cp_side(cpu, SSP_EVIL_RYU);
    (void)address;
    if (side < 2u) ssp_apply(side, ssp_evil_ryu);
}

PSX_MOD_CONSTRUCTOR(psx_register_secret_speed_plugin) {
    (void)psx_mod_register_instruction_plugin("explusalpha.patch.akuma", CP_SITE_OVL, CP_WORD_OVL, ssp_akuma_overlay);
    (void)psx_mod_register_instruction_plugin("explusalpha.patch.evilryu", CP_SITE_OVL, CP_WORD_OVL, ssp_evil_ryu_overlay);
}
