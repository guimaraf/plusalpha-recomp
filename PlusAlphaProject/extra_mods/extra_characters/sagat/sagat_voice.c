/* Sagat, part 3: voices (sagat_voice_recipe.h, tools/sagat_voice_recipe.py; counters sagat.voice_*). Part of
 * the Extra Characters plugin.
 *
 * Right after the sound bank loader (0x80168348) reads the side's file, his EX2 bank (PLSND/P16S.PAC) replaces
 * Ryu's; his voice and pain lines (read from the EX2 executable) go after the supers' block and
 * three instruction hooks use them only on his side: the bank itself (0x801683D8), the voice
 * function's lines pointer (0x801687A8) and the pain function's table base (0x80168A4C). The
 * recipes ask in EX2 indices; what Ryu's code still asks (the victory routine and three executable
 * routines) is mapped by return address and index, and the standing HP/HK and jumping MK get the
 * EX2 voice from one more block and one overlay word. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "sagat.h"
#include "sagat_voice_recipe.h"

#include <stdint.h>
#include <string.h>

static Ex2Voice s_voice;          /* Sagat's voice lines (the bank pointer is only valid inside the bank hook) */
static uint8_t s_voice_failed;
static uint8_t s_voice_bank[2];   /* the side's sound bank in RAM is Sagat's */
static uint8_t s_voice_lines[2];  /* his lines and pain lines are in the side's overlay window */
static uint32_t s_voice_rng = 0x6D2B79F5u;

/* --- Sagat: voices (docs/IMPORTAR_LUTADOR_EX2.md, stage 6) --------------------------------------------------------- */

#define XC_SND_BUFFER    0x8008CA00u /* scratch the bank loader (0x80168348) reads the fighter's sound file into */
#define XC_SPEECH_SILENT_LINE 0x003C0000u /* {program 0, tone 0, note 0x3C, volume 0}: bytes 00 00 3C 00 as a word */

/* The bank loader just read the side's sound file (SND/P0CS.PAC for Ryu) into 0x8008CA00; s1 = slot (2 = side 1, 3 =
 * side 2), s3 = fighter id. For Sagat the buffer is replaced by his EX2 bank (PLSND/P16S.PAC, at most 61 sectors, the same
 * footprint as the biggest alpha bank); the loader then copies the VAB header, opens it and sends the body to the SPU. */
static void sagat_bank_hook(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t slot = cpu->gpr[17];
    if (slot != 2u && slot != 3u) return;
    const uint32_t side = slot - 2u;
    s_voice_bank[side] = 0;
    s_voice_lines[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_RYU || !xc_loading(side, XC_SAGAT) || s_voice_failed) return;
    Ex2Disc disc;
    const char* why = "";
    if (!xc_ex2_disc(&disc)) return;
    if (!ex2_voice(&disc, XC_SAGAT_EX2_ID, &s_voice, &why) || s_voice.nlines > SV_SILENT) {
        s_voice_failed = 1;                              /* Ryu's voices stay */
        psx_mod_counter_add("sagat.voice_failed", 1);
        return;
    }
    if (!psx_mod_host_write_ram(XC_SND_BUFFER, s_voice.bank, s_voice.bank_size)) {
        psx_mod_counter_add("sagat.voice_write_failed", 1);
        return;
    }
    s_voice_bank[side] = 1;
    psx_mod_counter_add("sagat.voice_bank", 1);
}

static uint32_t sv_data(uint32_t side) {
    return (side ? SV_BLOCK_BASE_SIDE2 : SV_BLOCK_BASE_SIDE1) + SV_DATA_OFF;
}

/* Same step as the moves, after the supers: the lines (a cell with the pointer to the voice lines, the four pain lines and
 * the voice lines, then silent ones up to SV_LINES_MAX) go after the code block, and the standing HP/HK and jumping MK get
 * their voice (the unused tail of the overlay window; the block must not touch the PAC or the overlay the game read). */
void sagat_apply_voice(uint32_t side) {
    if (!s_voice_bank[side]) return;
    const uint32_t base = side ? SV_BLOCK_BASE_SIDE2 : SV_BLOCK_BASE_SIDE1;
    const uint32_t data = sv_data(side);
    if (base < es_ovl_base[side] + SG_OVL_READ || data + SV_DATA_BYTES > es_pac_base[side]) {
        psx_mod_counter_add("sagat.voice_guard", 1);
        return;
    }
    uint8_t bytes[SV_DATA_BYTES];
    memset(bytes, 0, sizeof(bytes));
    const uint32_t cell = data + SV_LINES_OFF;
    memcpy(bytes + SV_CELL_OFF, &cell, 4);
    memcpy(bytes + SV_PAIN_OFF, s_voice.pain, sizeof(s_voice.pain));
    for (uint32_t i = 0; i < SV_LINES_MAX; ++i) {
        if (i < s_voice.nlines) {
            memcpy(bytes + SV_LINES_OFF + 4u * i, s_voice.line[i], 4);
        } else {
            const uint32_t silent = XC_SPEECH_SILENT_LINE;
            memcpy(bytes + SV_LINES_OFF + 4u * i, &silent, 4);
        }
    }
    for (uint32_t k = 0; k < SV_DATA_BYTES; k += 4) {
        uint32_t word;
        memcpy(&word, bytes + k, 4);
        es_store(side, data + k, word);
    }
    s_voice_lines[side] = 1;                              /* from here the line hooks redirect this side */
    psx_mod_counter_add("sagat.voice_lines", 1);
    /* the normals' voice: code first, the one overlay word last; only on Ryu's stock words */
    const SvGuard* guard = side ? sv_guards_side2 : sv_guards_side1;
    const SvPatch* patch = side ? sv_patches_side2 : sv_patches_side1;
    const uint32_t* block = side ? sv_block_side2 : sv_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sv_block_side2) / sizeof(sv_block_side2[0]))
                                : (uint32_t)(sizeof(sv_block_side1) / sizeof(sv_block_side1[0]));
    for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_guards_side1) / sizeof(sv_guards_side1[0])); ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.voice_normals_guard", 1);
            return;
        }
    }
    const uint32_t patches = (uint32_t)(sizeof(sv_patches_side1) / sizeof(sv_patches_side1[0]));
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.voice_normals_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < patches; ++k) es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.voice_normals_patched", 1);
}

static uint32_t sv_pick(const uint8_t* set, uint32_t count) {
    s_voice_rng ^= s_voice_rng << 13;
    s_voice_rng ^= s_voice_rng >> 17;
    s_voice_rng ^= s_voice_rng << 5;
    return set[(s_voice_rng >> 8) % count];
}

/* The voice function (0x80168788(id, side, index, 0)) is about to load the pointer to the fighter's lines (`lw a0,($at)`,
 * $at = 0x801B4DE0 + 4 * id). For Ryu's id on a Sagat side, $at points to a cell with the pointer to Sagat's lines. His own
 * code (the recipes) already asks in EX2 indices and passes unchanged; what the alpha's code still asks for is looked up in
 * sv_remap by the return address and the Ryu index (a miss is silent: index SV_SILENT). Overlay returns of side 2 are
 * moved back to side 1. */
static void sagat_voice_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t id = (cpu->gpr[4] >> 2) & 0xFFu;
    const uint32_t side = cpu->gpr[5] & 0xFFu;
    if (id != XC_RYU || side > 1u || !s_voice_bank[side] || !s_voice_lines[side]) return;
    uint32_t ra = cpu->gpr[31];
    const uint32_t shift = es_ovl_base[1] - es_ovl_base[0];
    if (ra >= es_ovl_base[1] && ra - es_ovl_base[1] < ES_OVL_WINDOW) ra -= shift;
    const uint32_t index = cpu->gpr[6] & 0xFFu;
    uint32_t out = SV_SILENT;
    int own = 0;
    for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_own) / sizeof(sv_own[0])); ++k)
        if (ra >= sv_own[k][0] && ra < sv_own[k][1]) own = 1;
    if (own) {
        if (index == SV_FIGHT) out = sv_pick(sv_win_fight, (uint32_t)sizeof(sv_win_fight));   /* the win pose's one voice */
        else if (index < SV_SILENT) out = index;
    } else {
        int found = 0;
        for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_remap) / sizeof(sv_remap[0])); ++k) {
            if (sv_remap[k].ra != ra || sv_remap[k].in != index) continue;
            out = sv_remap[k].out;
            found = 1;
            break;
        }
        if (out == SV_ROUND) out = sv_pick(sv_win_round, (uint32_t)sizeof(sv_win_round));
        else if (out == SV_FIGHT) out = sv_pick(sv_win_fight, (uint32_t)sizeof(sv_win_fight));
        psx_mod_counter_add(found ? "sagat.voice_remapped" : "sagat.voice_unmapped", 1);
    }
    cpu->gpr[6] = out;
    cpu->gpr[1] = sv_data(side) + SV_CELL_OFF;
    psx_mod_counter_add("sagat.voice_played", 1);
}

/* The pain function (0x80168A28(fighter, strength)) indexes 0x801B4E64 + 16 * id + 4 * strength (strength 0..2 by hit, 3 =
 * knockout): the base is moved so that Ryu's id lands on Sagat's four lines. */
static void sagat_pain_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t offset = cpu->gpr[4] - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side > 1u || !s_voice_bank[side] || !s_voice_lines[side]) return;
    if (psx_mod_read_byte(cpu->gpr[4] + 2) != XC_RYU || (psx_mod_read_half(cpu->gpr[4] + 0x70) & 1u) != side) return;
    cpu->gpr[5] = sv_data(side) + SV_PAIN_OFF - 16u * XC_RYU - 0x4E64u;
    psx_mod_counter_add("sagat.pain_played", 1);
}

void sagat_voice_register(const char* id) {
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_BANK, SV_WORD_BANK, sagat_bank_hook);
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_VOICE, SV_WORD_VOICE, sagat_voice_line);
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_PAIN, SV_WORD_PAIN, sagat_pain_line);
}
