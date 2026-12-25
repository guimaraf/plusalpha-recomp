/* Blanka, part 3: voices. Part of the Extra Characters plugin; the same three sites as Sagat's and Hayate's, each
 * fighter acting on his side only.
 *
 * His EX2 sound bank (PLSND/P10S.PAC) replaces C. Jack's in the loader's buffer, and his voice and pain lines, read from
 * the EX2 executable, go to the end of the overlay window. His own code asks in EX2 indices; what is left of C. Jack's
 * code or of the executable asks in his: the victory routine (0x80047808: indices 0x0E and 0x0F with pose 0x34E, 0x10
 * with pose 0x350) gets the lines of the EX2 victory (0x800325D0: line 1 with pose 0x367, line 0 with pose 0x368) and
 * the rest is silent. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "blanka.h"
#include "blanka_moves_recipe.h"

#include <stdint.h>
#include <string.h>

#define BV_SITE_BANK     0x801683D8u /* lui s2,0x8008 right after the bank file is read; s1 = slot, s3 = id */
#define BV_WORD_BANK     0x3C128008u
#define BV_SITE_VOICE    0x801687A8u /* lw a0,($at): pointer to the fighter's lines */
#define BV_WORD_VOICE    0x8C240000u
#define BV_SITE_PAIN     0x80168A4Cu /* addiu a1,a1,0x4E64 */
#define BV_WORD_PAIN     0x24A54E64u
#define BV_SND_BUFFER    0x8008CA00u
#define BV_CELL_OFF      0x00u
#define BV_PAIN_OFF      0x10u
#define BV_LINES_OFF     0x20u
#define BV_LINES         21u         /* the EX2's 20 and a silent one */
#define BV_SILENT        20u
#define BV_BYTES         (BV_LINES_OFF + 4u * BV_LINES)
#define BV_VICTORY       0x80047808u /* C. Jack's victory routine, side 1 */
#define BV_VICTORY_END   0x800479FCu

static Ex2Voice s_voice;
static uint8_t s_failed;
static uint8_t s_bank[2], s_lines[2];

static uint32_t bv_data(uint32_t side) { return BM_VOICE_AREA + (es_ovl_base[side] - es_ovl_base[0]); }

static void blanka_bank_hook(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t slot = cpu->gpr[17];
    if (slot != 2u && slot != 3u) return;
    const uint32_t side = slot - 2u;
    s_bank[side] = s_lines[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_CJACK || !xc_loading(side, XC_BLANKA) || s_failed) return;
    Ex2Disc disc;
    const char* why = "";
    if (!xc_ex2_disc(&disc)) return;
    if (!ex2_voice(&disc, XC_BLANKA_EX2_ID, &s_voice, &why) || s_voice.nlines > BV_SILENT) {
        s_failed = 1;                                    /* C. Jack's voices stay */
        psx_mod_counter_add("blanka.voice_failed", 1);
        return;
    }
    if (!psx_mod_host_write_ram(BV_SND_BUFFER, s_voice.bank, s_voice.bank_size)) {
        psx_mod_counter_add("blanka.voice_write_failed", 1);
        return;
    }
    s_bank[side] = 1;
    psx_mod_counter_add("blanka.voice_bank", 1);
}

void blanka_apply_voice(uint32_t side) {
    s_lines[side] = 0;
    if (!s_bank[side] || !blanka_moves_live(side)) return;
    const uint32_t data = bv_data(side);
    uint8_t bytes[BV_BYTES];
    memset(bytes, 0, sizeof(bytes));
    const uint32_t cell = data + BV_LINES_OFF, silent = 0x003C0000u;     /* {0, 0, note 0x3C, volume 0} */
    memcpy(bytes + BV_CELL_OFF, &cell, 4);
    memcpy(bytes + BV_PAIN_OFF, s_voice.pain, sizeof(s_voice.pain));
    for (uint32_t i = 0; i < BV_LINES; ++i)
        memcpy(bytes + BV_LINES_OFF + 4u * i, i < s_voice.nlines ? (const void*)s_voice.line[i] : (const void*)&silent, 4);
    for (uint32_t k = 0; k < BV_BYTES; k += 4) {
        uint32_t word;
        memcpy(&word, bytes + k, 4);
        es_store(side, data + k, word);
    }
    s_lines[side] = 1;
    psx_mod_counter_add("blanka.voice_lines", 1);
}

static void blanka_voice_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t id = (cpu->gpr[4] >> 2) & 0xFFu, side = cpu->gpr[5] & 0xFFu;
    if (id != XC_CJACK || side > 1u || !s_bank[side] || !s_lines[side]) return;
    uint32_t ra = cpu->gpr[31];
    const uint32_t shift = es_ovl_base[1] - es_ovl_base[0], index = cpu->gpr[6] & 0xFFu;
    if (ra - es_ovl_base[1] < ES_OVL_WINDOW) ra -= shift;
    uint32_t out = BV_SILENT;
    if (blanka_own_code(ra)) {
        if (index < s_voice.nlines) out = index;
    } else if (ra >= BV_VICTORY && ra < BV_VICTORY_END) {
        if (index == 0x0Eu || index == 0x0Fu) out = 1u;      /* his poses 0x34E: the EX2's 0x367 line */
        else if (index == 0x10u) out = 0u;                  /* his pose 0x350: the EX2's 0x368 line */
    } else {
        psx_mod_counter_add("blanka.voice_unmapped", 1);
    }
    cpu->gpr[6] = out;
    cpu->gpr[1] = bv_data(side) + BV_CELL_OFF;
    psx_mod_counter_add("blanka.voice_played", 1);
}

static void blanka_pain_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t offset = cpu->gpr[4] - ES_PLAYER, side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side > 1u || !s_bank[side] || !s_lines[side]) return;
    if (psx_mod_read_byte(cpu->gpr[4] + 2) != XC_CJACK) return;
    cpu->gpr[5] = bv_data(side) + BV_PAIN_OFF - 16u * XC_CJACK - 0x4E64u;
    psx_mod_counter_add("blanka.pain_played", 1);
}

/* After a state load: the sound memory came back with the state; his lines are in RAM when their pointer is. */
void blanka_voice_sync(uint32_t side) {
    const uint32_t data = bv_data(side);
    s_bank[side] = s_lines[side] = s_voice.nlines && blanka_moves_live(side) &&
                                   psx_mod_read_word(data + BV_CELL_OFF) == data + BV_LINES_OFF;
}

void blanka_voice_reset(void) {
    s_failed = 0;
    memset(s_bank, 0, sizeof(s_bank));
    memset(s_lines, 0, sizeof(s_lines));
}

void blanka_voice_register(const char* id) {
    xc_site(id, BV_SITE_BANK, BV_WORD_BANK, blanka_bank_hook);
    xc_site(id, BV_SITE_VOICE, BV_WORD_VOICE, blanka_voice_line);
    xc_site(id, BV_SITE_PAIN, BV_WORD_PAIN, blanka_pain_line);
}
