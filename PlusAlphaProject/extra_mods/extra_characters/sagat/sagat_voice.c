/* Sagat, part 3: voices (sagat_voice_recipe.h, tools/sagat_voice_recipe.py; counters sagat.voice_*). Part of
 * the Extra Characters plugin.
 *
 * Right after the sound bank loader (0x80168348) reads the side's file, his EX2 bank (PLSND/P16S.PAC) replaces
 * Ryu's; his voice and pain lines (read from the EX2 executable) go after the supers' block and
 * three instruction hooks use them only on his side: the bank itself (0x801683D8), the voice
 * function's lines pointer (0x801687A8) and the pain function's table base (0x80168A4C). The
 * recipes ask in EX2 indices; what Ryu's code still asks (the victory routine and three executable
 * routines) is mapped by return address and index, and the standing HP/HK and jumping MK get the
 * EX2 voice from one more block and one overlay word.
 *
 * What he says when he wins is not in that bank: the EX2 is silent at the end of a round and, at the end of the match, plays
 * the lines of a second bank (ex2_victory). It has no room in the sound memory next to the fight's, so the plugin plays it on
 * private voices of the SPU, like the launch sound of his shots, which the alpha does not have. */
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
static Ex2Victory s_victory;      /* what he says at the end of the match (nlines = 0: nothing, he stays silent) */
static Ex2Sample s_launch;        /* the sound of a shot leaving his hand (size = 0: none) */
static uint8_t s_launch_wait[2];  /* the shot was announced and has not left yet: state of the move + 1 */

/* --- Sagat: voices (docs/IMPORTAR_LUTADOR_EX2.md, stage 6) --------------------------------------------------------- */

#define XC_SND_BUFFER    0x8008CA00u /* scratch the bank loader (0x80168348) reads the fighter's sound file into */
#define XC_SPEECH_SILENT_LINE 0x003C0000u /* {program 0, tone 0, note 0x3C, volume 0}: bytes 00 00 3C 00 as a word */

#define SV_PHASE         0x801D39B9u /* phase of the match (EX2 0x801E6671): 7 = end of the round, 8 = end of the match */
#define SV_PHASE_MATCH   8u
#define SV_LEVEL         0x801D78F3u /* the game's volume of voices and effects, low nibble */
#define SV_BANK_VICTORY  1u          /* private sample banks of the SPU */
#define SV_BANK_LAUNCH   2u
#define SV_LAUNCH_EFFECT 0x2Au       /* EX2 0x8002F058 (Tiger Shot, substate 3) and 0x8002F884 (Tiger Cannon, substate 2) */
#define SV_MODE_SPECIAL  0x13u
#define SV_STATE_CANNON  5u

/* Sagat's lines and the two private banks; needs the EX2 disc. The banks are optional: without one its sounds are left out. */
static int sagat_voice_load(void) {
    Ex2Disc disc;
    const char* why = "";
    if (s_voice_failed || !xc_ex2_disc(&disc)) return 0;
    if (!ex2_voice(&disc, XC_SAGAT_EX2_ID, &s_voice, &why) || s_voice.nlines > SV_SILENT) {
        s_voice_failed = 1;                              /* Ryu's voices stay */
        psx_mod_counter_add("sagat.voice_failed", 1);
        return 0;
    }
    const uint8_t* effects = NULL;
    if (!ex2_victory(&disc, XC_SAGAT_EX2_ID, &s_victory, &why) ||
        !psx_mod_spu_sample_bank(SV_BANK_VICTORY, s_victory.body, s_victory.body_size)) {
        s_victory.nlines = 0;
        psx_mod_counter_add("sagat.victory_failed", 1);
    }
    if (!ex2_effect(&disc, SV_LAUNCH_EFFECT, &effects, &s_launch, &why) ||
        !psx_mod_spu_sample_bank(SV_BANK_LAUNCH, effects + s_launch.offset, s_launch.size)) {
        s_launch.size = 0;
        psx_mod_counter_add("sagat.launch_failed", 1);
    }
    s_launch.offset = 0;                                 /* the bank holds that sample alone */
    return 1;
}

/* A sample on a private voice, as loud as the game's own voice function would play the same line (0x80168844: the volume in
 * steps of 16 times the level of the options; then the library's program and tone volumes and its square law). */
static void sagat_play(unsigned slot, uint32_t bank, const Ex2Sample* sample) {
    const uint32_t steps = ((uint32_t)(sample->volume & 0x7Fu) >> 4) * (psx_mod_read_byte(SV_LEVEL) & 0xFu);
    uint32_t level = steps * 0x3FFFu / 127u * sample->tone_volume / 127u;
    level = level * level / 0x3FFFu;
    const uint16_t start = (uint16_t)(sample->offset >> 3);
    const uint16_t regs[8] = {(uint16_t)level, (uint16_t)level, sample->pitch, start, sample->adsr_lo, sample->adsr_hi, 0, start};
    if (psx_mod_spu_private_voice_play(slot, bank, regs, 0)) psx_mod_counter_add("sagat.private_played", 1);
}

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
    s_launch_wait[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_RYU || !xc_loading(side, XC_SAGAT) || !sagat_voice_load()) return;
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

/* The one line of a victory pose: only at the end of the match, from the victory bank (the EX2 is silent after a round). */
static void sagat_victory_line(uint32_t side, uint32_t index) {
    if (psx_mod_read_byte(SV_PHASE) != SV_PHASE_MATCH || index >= s_victory.nlines) return;
    sagat_play(side, SV_BANK_VICTORY, &s_victory.line[index]);
    psx_mod_counter_add("sagat.victory_played", 1);
}

/* The Tiger Shots and the Tiger Cannon announce themselves a few frames before the ball leaves: the EX2 plays the launch when
 * the substate moves on (Shot past 3, Cannon to 3). A shot interrupted before that makes no sound. */
void sagat_voice_vblank(void) {
    for (uint32_t side = 0; side < 2; ++side) {
        if (!s_launch_wait[side]) continue;
        const uint32_t fighter = ES_PLAYER + side * ES_PLAYER_STEP;
        const uint32_t state = s_launch_wait[side] - 1u;
        if (!s_voice_lines[side] || psx_mod_read_byte(fighter + 0x1512) != SV_MODE_SPECIAL ||
            psx_mod_read_byte(fighter + 0x1517) != state) {
            s_launch_wait[side] = 0;
        } else if (psx_mod_read_byte(fighter + 5) >= (state == SV_STATE_CANNON ? 3u : 4u)) {
            s_launch_wait[side] = 0;
            sagat_play(2u + side, SV_BANK_LAUNCH, &s_launch);
        }
    }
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
        const uint32_t state = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 0x1517);
        if (index == SV_ROUND) sagat_victory_line(side, sv_pick(sv_win_round, (uint32_t)sizeof(sv_win_round)));
        else if (index == SV_FIGHT) sagat_victory_line(side, sv_pick(sv_win_fight, (uint32_t)sizeof(sv_win_fight)));
        else if (index < SV_SILENT) out = index;
        if (s_launch.size && ((index == SV_VOICE_SHOT && (state == 0u || state == 4u)) ||
                              (index == SV_VOICE_CANNON && state == SV_STATE_CANNON)))
            s_launch_wait[side] = (uint8_t)(state + 1u);
    } else {
        int found = 0;
        for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_remap) / sizeof(sv_remap[0])); ++k) {
            if (sv_remap[k].ra != ra || sv_remap[k].in != index) continue;
            out = sv_remap[k].out;
            found = 1;
            break;
        }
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

/* After a state load: the sound memory came back with the state; his lines are in RAM when their pointer is. */
void sagat_voice_sync(uint32_t side) {
    const uint32_t cell = sv_data(side) + SV_CELL_OFF;
    s_launch_wait[side] = 0;
    s_voice_bank[side] = s_voice_lines[side] =
        sagat_side_live[side] && psx_mod_read_word(cell) == sv_data(side) + SV_LINES_OFF && (s_voice.nlines || sagat_voice_load());
}

void sagat_voice_reset(void) {
    s_voice_failed = 0;
    memset(s_voice_bank, 0, sizeof(s_voice_bank));
    memset(s_voice_lines, 0, sizeof(s_voice_lines));
    memset(s_launch_wait, 0, sizeof(s_launch_wait));
}

void sagat_voice_register(const char* id) {
    xc_site(id, SV_SITE_BANK, SV_WORD_BANK, sagat_bank_hook);
    xc_site(id, SV_SITE_VOICE, SV_WORD_VOICE, sagat_voice_line);
    xc_site(id, SV_SITE_PAIN, SV_WORD_PAIN, sagat_pain_line);
}
