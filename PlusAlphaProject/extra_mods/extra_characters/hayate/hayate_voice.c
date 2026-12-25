/* Hayate, part 3: voices. Part of the Extra Characters plugin; the same three sites as Sagat's (sagat_voice.c), each
 * fighter acting on his side only.
 *
 * His EX2 sound bank (PLSND/P1ES.PAC) replaces Hokuto's in the loader's buffer, and his voice and pain lines, read from
 * the EX2 executable, go to the end of the overlay window. His own code asks in EX2 indices; what is left of Hokuto's
 * code or of the executable asks in hers: the victory routine gets the lines the EX2 draws for each pose and the rest
 * is silent. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "hayate.h"
#include "hayate_moves_recipe.h"

#include <stdint.h>
#include <string.h>

#define HV_SITE_BANK     0x801683D8u /* lui s2,0x8008 right after the bank file is read; s1 = slot, s3 = id */
#define HV_WORD_BANK     0x3C128008u
#define HV_SITE_VOICE    0x801687A8u /* lw a0,($at): pointer to the fighter's lines */
#define HV_WORD_VOICE    0x8C240000u
#define HV_SITE_PAIN     0x80168A4Cu /* addiu a1,a1,0x4E64 */
#define HV_WORD_PAIN     0x24A54E64u
#define HV_SND_BUFFER    0x8008CA00u
#define HV_CELL_OFF      0x00u
#define HV_PAIN_OFF      0x10u
#define HV_LINES_OFF     0x20u
#define HV_LINES         21u         /* the EX2's 20 and a silent one */
#define HV_SILENT        20u
#define HV_BYTES         (HV_LINES_OFF + 4u * HV_LINES)
#define HV_VICTORY       0x8004778Cu /* Hokuto's victory routine, side 1 */
#define HV_VICTORY_END   0x800479CCu

static Ex2Voice s_voice;
static uint8_t s_failed;
static uint8_t s_bank[2], s_lines[2];
static uint32_t s_rng = 0x2545F491u;

static uint32_t hv_data(uint32_t side) { return HM_VOICE_AREA + (es_ovl_base[side] - es_ovl_base[0]); }

static void hayate_bank_hook(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t slot = cpu->gpr[17];
    if (slot != 2u && slot != 3u) return;
    const uint32_t side = slot - 2u;
    s_bank[side] = s_lines[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_HOKUTO || !xc_loading(side, XC_HAYATE) || s_failed) return;
    Ex2Disc disc;
    const char* why = "";
    if (!xc_ex2_disc(&disc)) return;
    if (!ex2_voice(&disc, XC_HAYATE_EX2_ID, &s_voice, &why) || s_voice.nlines > HV_SILENT) {
        s_failed = 1;                                    /* Hokuto's voices stay */
        psx_mod_counter_add("hayate.voice_failed", 1);
        return;
    }
    if (!psx_mod_host_write_ram(HV_SND_BUFFER, s_voice.bank, s_voice.bank_size)) {
        psx_mod_counter_add("hayate.voice_write_failed", 1);
        return;
    }
    s_bank[side] = 1;
    psx_mod_counter_add("hayate.voice_bank", 1);
}

void hayate_apply_voice(uint32_t side) {
    s_lines[side] = 0;
    if (!s_bank[side] || !hayate_moves_live(side)) return;
    const uint32_t data = hv_data(side);
    uint8_t bytes[HV_BYTES];
    memset(bytes, 0, sizeof(bytes));
    const uint32_t cell = data + HV_LINES_OFF, silent = 0x003C0000u;     /* {0, 0, note 0x3C, volume 0} */
    memcpy(bytes + HV_CELL_OFF, &cell, 4);
    memcpy(bytes + HV_PAIN_OFF, s_voice.pain, sizeof(s_voice.pain));
    for (uint32_t i = 0; i < HV_LINES; ++i)
        memcpy(bytes + HV_LINES_OFF + 4u * i, i < s_voice.nlines ? (const void*)s_voice.line[i] : (const void*)&silent, 4);
    for (uint32_t k = 0; k < HV_BYTES; k += 4) {
        uint32_t word;
        memcpy(&word, bytes + k, 4);
        es_store(side, data + k, word);
    }
    s_lines[side] = 1;
    psx_mod_counter_add("hayate.voice_lines", 1);
}

static uint32_t hv_pick(const uint8_t set[4]) {
    s_rng ^= s_rng << 13;
    s_rng ^= s_rng >> 17;
    s_rng ^= s_rng << 5;
    return set[(s_rng >> 8) & 3u];
}

static void hayate_voice_line(struct CPUState* cpu, uint32_t address) {
    static const uint8_t pose_a[4] = {4, 0, 1, 2}, pose_b[4] = {1, 2, 3, 4};     /* EX2 0x80031948: 0x32A and 0x328 */
    (void)address;
    const uint32_t id = (cpu->gpr[4] >> 2) & 0xFFu, side = cpu->gpr[5] & 0xFFu;
    if (id != XC_HOKUTO || side > 1u || !s_bank[side] || !s_lines[side]) return;
    uint32_t ra = cpu->gpr[31];
    const uint32_t shift = es_ovl_base[1] - es_ovl_base[0], index = cpu->gpr[6] & 0xFFu;
    if (ra - es_ovl_base[1] < ES_OVL_WINDOW) ra -= shift;
    uint32_t out = HV_SILENT;
    if (hayate_own_code(ra)) {
        if (index < s_voice.nlines) out = index;
    } else if (ra >= HV_VICTORY && ra < HV_VICTORY_END) {
        if (index == 0x12u || index == 0x13u) out = hv_pick(pose_a);
        else if (index == 0x11u) out = hv_pick(pose_b);
    } else {
        psx_mod_counter_add("hayate.voice_unmapped", 1);
    }
    cpu->gpr[6] = out;
    cpu->gpr[1] = hv_data(side) + HV_CELL_OFF;
    psx_mod_counter_add("hayate.voice_played", 1);
}

static void hayate_pain_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t offset = cpu->gpr[4] - ES_PLAYER, side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side > 1u || !s_bank[side] || !s_lines[side]) return;
    if (psx_mod_read_byte(cpu->gpr[4] + 2) != XC_HOKUTO) return;
    cpu->gpr[5] = hv_data(side) + HV_PAIN_OFF - 16u * XC_HOKUTO - 0x4E64u;
    psx_mod_counter_add("hayate.pain_played", 1);
}

/* After a state load: the sound memory came back with the state; his lines are in RAM when their pointer is. */
void hayate_voice_sync(uint32_t side) {
    const uint32_t data = hv_data(side);
    s_bank[side] = s_lines[side] = s_voice.nlines && hayate_moves_live(side) &&
                                   psx_mod_read_word(data + HV_CELL_OFF) == data + HV_LINES_OFF;
}

void hayate_voice_reset(void) {
    s_failed = 0;
    memset(s_bank, 0, sizeof(s_bank));
    memset(s_lines, 0, sizeof(s_lines));
}

void hayate_voice_register(const char* id) {
    xc_site(id, HV_SITE_BANK, HV_WORD_BANK, hayate_bank_hook);
    xc_site(id, HV_SITE_VOICE, HV_WORD_VOICE, hayate_voice_line);
    xc_site(id, HV_SITE_PAIN, HV_WORD_PAIN, hayate_pain_line);
}
