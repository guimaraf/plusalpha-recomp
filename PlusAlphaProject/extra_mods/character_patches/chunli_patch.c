/* Chun-Li ("explusalpha.patch.chunli", Character Patches, offline Versus only): her super Hazan Tenshokyaku (214214+K) from
 * Street Fighter EX2 Plus, and the special Tenshokyaku (charge down, up+K) from the Alpha series, made with the super's
 * poses. docs/PATCHES.md has the moves; tools/chunli_patch_recipe.py, what is written and where.
 *
 * The routine and the command are words of the recipe. The three animations and what they hit come from the player's own EX2
 * disc (the "ex2-disc" resource); without it she stays as she is. Everything is written once per load, right after her
 * overlay is read, into the free room between the overlay and the PAC, and two overlay entries lead to it. All of it is
 * checked first: with any byte that is neither the game's nor ours, nothing is written. No state is kept here, so
 * savestates carry the move in RAM. The last hit of her Kiko-Sho also changes, so that the Hazan connects after it.
 *
 * Her Command List gets both moves too, on the side that has them: the game draws the list from data, so the plugin serves a
 * copy of her list with two more lines, below the stack of the function that draws it (command_list.c explains the place). */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "character_patches.h"
#include "../extra_characters/ex2/ex2_fighter.h"

#include "chunli_patch_recipe.h"

#include <stdint.h>
#include <string.h>

#define CHL_ID           0x0Eu
#define CHL_PLUGIN       "explusalpha.patch.chunli"
#define CHL_ENTRY_ROWS   2u          /* the last rows of the patches: the overlay entries, written last */

#define CHL_SITE_LIST    0x8018B3E8u /* addu at,at,v1: at = 0x801B7CCC, v1 = 4 * id, v0 = side * 0x1528 */
#define CHL_WORD_LIST    0x00230821u
#define CHL_LISTS        0x801B7CCCu
#define CHL_LIST_ROWS    16u         /* most rows of the game's own list */
#define CHL_LIST_FIRST   16u         /* not 8: command_list.c recognizes its own lists by that offset */
#define CHL_LIST_ROOM    0x200u
#define CHL_STACK_SKIP   0x100u
#define CHL_STACK_TOP    0x801FE400u
#define CHL_STACK_LOW    0x801FDC00u

static Ex2Move s_move;
static int s_failed;

static void chunli_activate(void) {
    ex2_move_free(&s_move);          /* the donor may have changed */
    s_failed = 0;
}

static uint32_t host_crc(const uint8_t* p, uint32_t n) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < n; ++i) crc = cp_crc_step(crc, p[i]);
    return ~crc;
}

/* The move read from the EX2 disc, once per activation; 0 without the disc or when it is not what the recipe was made from. */
static int chunli_move(void) {
    Ex2Disc disc = {0};
    const Ex2MoveSpec spec = {CHL_ID, CHL_DATA_SIDE1 - (0x8004E800u + CHL_BANK), chl_anims, CHL_NANIMS,
                              chl_records, CHL_NRECORDS, chl_spheres, CHL_NSPHERES, CHL_LEVEL};
    if (s_move.data) return 1;
    if (s_failed) return 0;
    if (!psx_mod_current_resource_bytes("ex2-disc", &disc.bytes, &disc.size) || !disc.bytes) {
        psx_mod_counter_add("patch.chunli_no_disc", 1);
        return 0;
    }
    if (!ex2_move_build(&disc, &spec, &s_move) || s_move.size != CHL_DATA_BYTES ||
        host_crc(s_move.data, s_move.size) != CHL_DATA_CRC || host_crc(s_move.hits, s_move.hits_size) != CHL_HITS_CRC) {
        ex2_move_free(&s_move);
        s_failed = 1;
        psx_mod_counter_add("patch.chunli_build_failed", 1);
        return 0;
    }
    return 1;
}

static uint32_t host_word(const uint8_t* p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

/* Every word of the slots is either still free (`filler` first, zeros after) or already the move's. */
static int slots_ok(uint32_t address, const uint8_t* want, uint32_t slots, uint32_t slot_bytes, uint32_t filler) {
    for (uint32_t i = 0; i < slots * slot_bytes; i += 4) {
        const uint32_t now = psx_mod_read_word(address + i);
        if (now != host_word(want + i) && now != (i % slot_bytes ? 0u : filler)) return 0;
    }
    return 1;
}

static void chunli_overlay(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cp_side(cpu, CHL_ID);
    (void)address;
    if (side >= 2 || !chunli_move()) return;
    const uint32_t pac = cp_pac_base[side];
    const uint32_t base = side ? CHL_BASE_SIDE2 : CHL_BASE_SIDE1, copy = side ? CHL_REC0_SIDE2 : CHL_REC0_SIDE1;
    const uint32_t data = side ? CHL_DATA_SIDE2 : CHL_DATA_SIDE1;
    const uint32_t* words = side ? chl_words_side2 : chl_words_side1;
    const uint32_t (*patches)[3] = side ? chl_patches_side2 : chl_patches_side1;
    /* the first animation's record makes room for the longer index: from its place or, in a PAC already patched, our copy */
    const int stock = cp_crc(pac + CHL_REC0, CHL_REC0_BYTES) == CHL_REC0_CRC;
    int ok = stock || cp_crc(copy, CHL_REC0_BYTES) == CHL_REC0_CRC;
    for (uint32_t i = 0; ok && i < CHL_PATCHES; ++i) {
        const uint32_t now = psx_mod_read_word(patches[i][0]);
        ok = now == patches[i][1] || now == patches[i][2];
    }
    ok = ok && slots_ok(pac + CHL_RECORDS, s_move.hits, CHL_NRECORDS, 32u, CHL_FILLER) &&
         slots_ok(pac + CHL_SPHERES, s_move.hits + 32u * CHL_NRECORDS, CHL_NSPHERES, 8u, 0u);
    if (!ok) {
        psx_mod_counter_add("patch.chunli_guard", 1);
        return;
    }
    if (stock)
        for (uint32_t i = 0; i < CHL_REC0_BYTES; i += 4) psx_mod_write_code_word(copy + i, psx_mod_read_word(pac + CHL_REC0 + i));
    for (uint32_t i = 0; i < CHL_DATA_BYTES; i += 4) psx_mod_write_code_word(data + i, host_word(s_move.data + i));
    for (uint32_t i = 0; i < CHL_WORDS; ++i) psx_mod_write_code_word(base + 4u * i, words[i]);
    for (uint32_t i = 0; i < 32u * CHL_NRECORDS; i += 4) psx_mod_write_word(pac + CHL_RECORDS + i, host_word(s_move.hits + i));
    for (uint32_t i = 0; i < 8u * CHL_NSPHERES; i += 4)
        psx_mod_write_word(pac + CHL_SPHERES + i, host_word(s_move.hits + 32u * CHL_NRECORDS + i));
    for (uint32_t i = 0; i < CHL_PATCHES; ++i) {
        if (i < CHL_PATCHES - CHL_ENTRY_ROWS) psx_mod_write_word(patches[i][0], patches[i][1]);
        else psx_mod_write_code_word(patches[i][0], patches[i][1]);
    }
    psx_mod_counter_add("patch.chunli_applied", 1);
}

/* --- Command List ----------------------------------------------------------- */

static void put_word(uint8_t* p, uint32_t v) {
    for (uint32_t i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8 * i));
}

static void chunli_list(struct CPUState* cpu, uint32_t address) {
    /* the special goes before her supers (red lines) and the super after them; a row ends with the pointer to the name */
    static const uint8_t special[12] = {0, 0x0F, 0x27, 0x0E, 0x05, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};    /* charge 2, 8 + K */
    static const uint8_t super[12] = {1, 0x06, 0x06, 0x05, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};      /* 214 214 + K */
    static const char special_name[] = "Tensho-Kyaku", super_name[] = "Hazan-Tensho-Kyaku";
    const uint32_t offset = cpu->gpr[2], side = offset / CP_FIGHTER_STEP;
    const uint32_t base = (cpu->gpr[29] - CHL_STACK_SKIP - CHL_LIST_ROOM) & ~15u;
    uint8_t image[CHL_LIST_ROOM];
    uint32_t n = 0, at = CHL_LIST_FIRST, special_at = 0;
    (void)address;
    if (offset % CP_FIGHTER_STEP || side >= 2 || cpu->gpr[3] != 4u * CHL_ID || psx_mod_read_byte(CP_MODE) != 1u) return;
    const uint32_t* entry = (side ? chl_patches_side2 : chl_patches_side1)[CHL_PATCHES - CHL_ENTRY_ROWS];
    if (psx_mod_read_word(entry[0]) != entry[1]) return;             /* the side does not have the move */
    if (base < CHL_STACK_LOW || cpu->gpr[29] > CHL_STACK_TOP) return;
    const uint32_t list = psx_mod_read_word(CHL_LISTS + 4u * CHL_ID);
    memset(image, 0, sizeof(image));
    put_word(image, base + CHL_LIST_FIRST);
    for (; n < CHL_LIST_ROWS && psx_mod_read_byte(list + 16u * n) != 0xFFu; ++n, at += 16) {
        if (!special_at && psx_mod_read_byte(list + 16u * n) == 1u) {
            memcpy(image + at, special, sizeof(special));
            special_at = at;
            at += 16;
        }
        for (uint32_t i = 0; i < 16; i += 4) put_word(image + at + i, psx_mod_read_word(list + 16u * n + i));
    }
    if (n == CHL_LIST_ROWS || !special_at) return;
    memcpy(image + at, super, sizeof(super));
    put_word(image + at + 12, base + at + 32);
    put_word(image + special_at + 12, base + at + 32 + (uint32_t)sizeof(super_name));
    at += 16;
    for (uint32_t i = 0; i < 16; i += 4) put_word(image + at + i, psx_mod_read_word(list + 16u * n + i));     /* the end row */
    memcpy(image + at + 16, super_name, sizeof(super_name));
    memcpy(image + at + 16 + sizeof(super_name), special_name, sizeof(special_name));
    if (!psx_mod_host_write_ram(base, image, at + 16 + (uint32_t)(sizeof(super_name) + sizeof(special_name)))) return;
    cpu->gpr[3] = base - CHL_LISTS;
    psx_mod_counter_add("patch.chunli_list", 1);
}

PSX_MOD_CONSTRUCTOR(psx_register_chunli_patch_plugin) {
    (void)psx_mod_register_activation_plugin(CHL_PLUGIN, chunli_activate);
    (void)psx_mod_register_instruction_plugin(CHL_PLUGIN, CP_SITE_OVL, CP_WORD_OVL, chunli_overlay);
    (void)psx_mod_register_instruction_plugin(CHL_PLUGIN, CHL_SITE_LIST, CHL_WORD_LIST, chunli_list);
}
