/* Hayate, part 2: moves (hayate_moves_recipe.h, tools/hayate_moves_recipe.py). Part of the Extra Characters plugin.
 *
 * Right after the side's fighter overlay is read, his routines (normals, specials, supers, throws and the command
 * decision, translated from his EX2 overlay) go over Hokuto's specials, which he never reaches, and the unused tail of
 * the overlay window; then the walk and jump speeds and, last, the dispatch words that lead to them. Every replaced
 * word is checked first: when one is not Hokuto's stock word, or the PAC in RAM does not serve the animations the code
 * asks for, nothing is written and he keeps Hokuto's moves. */
#include "mod_plugins.h"
#include "hayate.h"
#include "hayate_moves_recipe.h"

#include <stdint.h>

static uint8_t s_moves[2];      /* the side's overlay in RAM has his moves */

int hayate_moves_live(uint32_t side) { return side < 2 && s_moves[side]; }

static int hm_guard(const HmPatch* p, uint32_t n) {
    for (uint32_t k = 0; k < n; ++k) {
        const uint32_t now = psx_mod_read_word(p[k].addr);
        if (now != p[k].old && now != p[k].value) return 0;
    }
    return 1;
}

void hayate_apply_moves(uint32_t side) {
    s_moves[side] = 0;
    if (!hayate_side_live[side]) return;
    const int live = hayate_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &hayate_pacs[live - 1];
    for (uint32_t k = 0; k < (uint32_t)(sizeof(hm_anims) / sizeof(hm_anims[0])); ++k) {
        if (hm_anims[k].id < 0x300 || pac->ex2_of[hm_anims[k].id - 0x300] != hm_anims[k].ex2) {
            psx_mod_counter_add("hayate.moves_anim_guard", 1);
            return;
        }
    }
    const HmRun* runs = side ? hm_runs_side2 : hm_runs_side1;
    const uint32_t nruns = side ? (uint32_t)(sizeof(hm_runs_side2) / sizeof(hm_runs_side2[0]))
                                : (uint32_t)(sizeof(hm_runs_side1) / sizeof(hm_runs_side1[0]));
    const HmPatch* patches = side ? hm_patches_side2 : hm_patches_side1;
    const HmPatch* motion = side ? hm_motion_side2 : hm_motion_side1;
    const uint32_t npatches = (uint32_t)(sizeof(hm_patches_side1) / sizeof(hm_patches_side1[0]));
    const uint32_t nmotion = (uint32_t)(sizeof(hm_motion_side1) / sizeof(hm_motion_side1[0]));
    if (!hm_guard(patches, npatches) || !hm_guard(motion, nmotion)) {
        psx_mod_counter_add("hayate.moves_guard", 1);
        return;
    }
    for (uint32_t r = 0; r < nruns; ++r) {
        if (runs[r].addr < es_ovl_base[side] || runs[r].addr + 4 * runs[r].words > es_pac_base[side]) {
            psx_mod_counter_add("hayate.moves_guard", 1);
            return;
        }
    }
    for (uint32_t r = 0; r < nruns; ++r)
        for (uint32_t k = 0; k < runs[r].words; ++k) es_store(side, runs[r].addr + 4 * k, runs[r].data[k]);
    for (uint32_t k = 0; k < nmotion; ++k) es_store(side, motion[k].addr, motion[k].value);
    for (uint32_t k = 0; k < npatches; ++k) es_store(side, patches[k].addr, patches[k].value);
    s_moves[side] = 1;
    psx_mod_counter_add("hayate.moves_applied", 1);
}

/* Return address (side 1 terms) inside his own code: his voice calls ask in EX2 indices. */
int hayate_own_code(uint32_t ra) {
    for (uint32_t r = 0; r < (uint32_t)(sizeof(hm_runs_side1) / sizeof(hm_runs_side1[0])); ++r)
        if (ra - hm_runs_side1[r].addr < 4 * hm_runs_side1[r].words) return 1;
    return 0;
}

/* After a state load: his code is in RAM when the words that lead to it are. */
void hayate_moves_sync(uint32_t side) {
    const HmPatch* p = side ? hm_patches_side2 : hm_patches_side1;
    s_moves[side] = hayate_side_live[side];
    for (uint32_t k = 0; k < (uint32_t)(sizeof(hm_patches_side1) / sizeof(hm_patches_side1[0])) && s_moves[side]; ++k)
        if (psx_mod_read_word(p[k].addr) != p[k].value) s_moves[side] = 0;
}

void hayate_moves_reset(void) { s_moves[0] = s_moves[1] = 0; }
