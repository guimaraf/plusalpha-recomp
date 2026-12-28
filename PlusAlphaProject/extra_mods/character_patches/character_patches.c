/* Character Patches (offline Versus only): balance changes to the game's own fighters, one plugin per fighter so each
 * can be turned on and off by itself in the launcher (group "Patches").
 *
 * Pullum ("explusalpha.patch.pullum"): the ground Drill Purrus (236+K) starts faster, hits twice, recovers by strength when
 * blocked, and 236+K after it touches is the Res Arcana. docs/PATCHES.md has the numbers.
 *
 * Everything is written once per load, right after the fighter overlay is read (0x8018ED60, where the PAC is already in RAM),
 * and only over the disc's own bytes (or over ours). No state is kept here: savestates carry the change in RAM. The recipe
 * (pullum_patch_recipe.h, tools/pullum_patch_recipe.py) holds positions, CRCs and new words, no game data. Inactive plans, and
 * online matches, where the mod plan is cleared, leave the original fighter. */
#include "mod_plugins.h"
#include "cpu_state.h"

#include "pullum_patch_recipe.h"

#include <stdint.h>

#define CP_SITE_OVL     0x8018ED60u /* first instruction after the overlay read; s0 = fighter, s1 = overlay base */
#define CP_WORD_OVL     0x0C064C9Bu
#define CP_MODE         0x801DC9D0u /* game mode byte: 1 = Versus */
#define CP_FIGHTER      0x801D4EA0u /* side 1; +2 = fighter id */
#define CP_FIGHTER_STEP 0x1528u
#define CP_PULLUM       0x04u

static const uint32_t k_ovl_base[2] = {0x80043000u, 0x8008CA00u};
static const uint32_t k_pac_base[2] = {0x8004E800u, 0x80098200u};

static uint32_t cp_crc(uint32_t address, uint32_t bytes) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < bytes; ++i) {
        crc ^= psx_mod_read_byte(address + i);
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

/* The side whose overlay was just read, when it is an offline Versus fight with `fighter` on it; 2 otherwise. */
static uint32_t cp_side(const struct CPUState* cpu, uint8_t fighter) {
    const uint32_t offset = cpu->gpr[16] - CP_FIGHTER;
    const uint32_t side = offset / CP_FIGHTER_STEP;
    if (offset % CP_FIGHTER_STEP || side >= 2 || cpu->gpr[17] != k_ovl_base[side]) return 2;
    if (psx_mod_read_byte(CP_MODE) != 1u || psx_mod_read_byte(cpu->gpr[16] + 2u) != fighter) return 2;
    return side;
}

/* 1 = every region is the disc's, 2 = every region is already ours, 0 = something else. */
static int pullum_pac_state(uint32_t pac) {
    uint32_t stock = 0, ours = 0;
    const uint32_t count = (uint32_t)(sizeof(pul_regions) / sizeof(pul_regions[0]));
    for (uint32_t i = 0; i < count; ++i) {
        const uint32_t now = cp_crc(pac + pul_regions[i][0], pul_regions[i][1]);
        stock += now == pul_regions[i][2];
        ours += now == pul_regions[i][3];
    }
    return stock == count ? 1 : ours == count ? 2 : 0;
}

static void pullum_pac(uint32_t pac) {
    const uint32_t anim = pac + PUL_ANIM, r1 = pac + PUL_RECORDS, r2 = r1 + 32u;
    uint32_t pose[PUL_FRAMES];
    for (uint32_t k = 0; k < PUL_FRAMES; ++k) pose[k] = pac + PUL_BANK + psx_mod_read_word(anim + 12u + 8u * k);
    /* the hip offsets add up from frame to frame: a kept frame takes those of the frames skipped before it */
    for (uint32_t i = 1; i < PUL_KEEP; ++i) {
        for (uint32_t axis = 0; axis < 3; ++axis) {
            int32_t sum = 0;
            for (uint32_t k = pul_keep[i - 1] + 1u; k <= pul_keep[i]; ++k) sum += (int8_t)psx_mod_read_byte(pose[k] + axis);
            if (sum > 127) sum = 127;
            if (sum < -128) sum = -128;
            psx_mod_write_byte(pose[pul_keep[i]] + axis, (uint8_t)sum);
        }
    }
    for (uint32_t i = 0; i <= PUL_KEEP; ++i) {       /* the last one is the terminator */
        const uint32_t from = anim + 8u + 8u * (i < PUL_KEEP ? pul_keep[i] : PUL_FRAMES);
        const uint32_t a = psx_mod_read_word(from), b = psx_mod_read_word(from + 4u);
        psx_mod_write_word(anim + 8u + 8u * i, a);
        psx_mod_write_word(anim + 12u + 8u * i, b);
    }
    psx_mod_write_half(anim, (uint16_t)(PUL_KEEP - 1u));
    /* hit records: the drill's own and its copy for the second hit, in another hit group */
    psx_mod_write_byte(r1 + 1u, PUL_LEVEL_1);
    psx_mod_write_byte(r1 + 3u, PUL_PUSH_BACK);
    for (uint32_t k = 0; k < 32u; k += 4u) psx_mod_write_word(r2 + k, psx_mod_read_word(r1 + k));
    psx_mod_write_byte(r2 + 1u, PUL_LEVEL_2);
    psx_mod_write_byte(r2 + 4u, PUL_GROUP_2);
    psx_mod_write_byte(pac + PUL_ENTRY, PUL_REC_2);
}

static void pullum_overlay(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cp_side(cpu, CP_PULLUM);
    const uint32_t base = side ? PUL_BLOCK_SIDE2 : PUL_BLOCK_SIDE1;
    const uint32_t* block = side ? pul_block_side2 : pul_block_side1;
    const uint32_t (*patches)[3] = side ? pul_patches_side2 : pul_patches_side1;
    int state, ok;
    (void)address;
    if (side >= 2) return;
    state = pullum_pac_state(k_pac_base[side]);
    ok = state != 0;
    for (uint32_t i = 0; ok && i < PUL_PATCHES; ++i) {
        const uint32_t now = psx_mod_read_word(patches[i][0]);
        ok = now == patches[i][1] || now == patches[i][2];
    }
    for (uint32_t i = 0; ok && i < PUL_BLOCK_WORDS; ++i) {
        const uint32_t now = psx_mod_read_word(base + 4u * i);
        ok = now == 0 || now == block[i];
    }
    if (!ok) {
        psx_mod_counter_add("patch.pullum_guard", 1);
        return;
    }
    if (state == 1) pullum_pac(k_pac_base[side]);
    for (uint32_t i = 0; i < PUL_BLOCK_WORDS; ++i) psx_mod_write_code_word(base + 4u * i, block[i]);
    for (uint32_t i = 0; i < PUL_PATCHES; ++i) psx_mod_write_code_word(patches[i][0], patches[i][1]);
    psx_mod_counter_add("patch.pullum_applied", 1);
}

PSX_MOD_CONSTRUCTOR(psx_register_character_patches_plugin) {
    (void)psx_mod_register_instruction_plugin("explusalpha.patch.pullum", CP_SITE_OVL, CP_WORD_OVL, pullum_overlay);
}
