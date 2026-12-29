/* The EX2 Kairi, part 3: voices. Part of the Extra Characters plugin; the same three sites as the other imported fighters, each one
 * acting on his side only.
 *
 * His EX2 sound bank (PLSND/P00S.PAC) replaces the alpha's in the loader's buffer, and his voice and pain lines, read from the EX2
 * executable, go to the end of the overlay window. His own code asks in EX2 indices. The victory routine is still the alpha's, and
 * its poses are the EX2's: like there, he says nothing after a round and one line of a second bank at the end of the match. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "kairi.h"
#include "kairi_moves_recipe.h"
#include "../ex2/ex2_side.h"

#include <stdint.h>
#include <string.h>

#define KV_SITE_BANK     0x801683D8u /* lui s2,0x8008 right after the bank file is read; s1 = slot, s3 = id */
#define KV_WORD_BANK     0x3C128008u
#define KV_SITE_VOICE    0x801687A8u /* lw a0,($at): pointer to the fighter's lines */
#define KV_WORD_VOICE    0x8C240000u
#define KV_SITE_PAIN     0x80168A4Cu /* addiu a1,a1,0x4E64 */
#define KV_WORD_PAIN     0x24A54E64u
#define KV_SND_BUFFER    0x8008CA00u
#define KV_CELL_OFF      0x00u
#define KV_PAIN_OFF      0x10u
#define KV_LINES_OFF     0x20u
#define KV_LINES         21u         /* the EX2's 20 and a silent one */
#define KV_SILENT        20u
#define KV_BYTES         (KV_LINES_OFF + 4u * KV_LINES)

#define KV_BANK_VICTORY  3u          /* private sample bank of the SPU (1 and 2 are Sagat's) */
#define KV_WIN_FIRST     0x80047420u /* the alpha's victory routine */
#define KV_WIN_END       0x80047618u

static Ex2Voice s_voice;
static Ex2Victory s_victory;        /* nlines = 0: he stays silent */
static uint8_t s_failed;
static uint8_t s_bank[2], s_lines[2];
static uint8_t s_loop[2];           /* SPU voice of the side's aura while its line loops; 0 = none */

static uint32_t kv_data(uint32_t side) { return KM_VOICE_AREA + (es_ovl_base[side] - es_ovl_base[0]); }

/* His lines and the victory bank, from the EX2 disc (s_voice.bank is only valid until the disc's files are read again). */
static int kairi_voice_load(void) {
    Ex2Disc disc;
    const char* why = "";
    if (s_failed || !xc_ex2_disc(&disc)) return 0;
    if (!ex2_voice(&disc, XC_KAIRI_EX2_ID, &s_voice, &why) || s_voice.nlines > KV_SILENT) {
        s_voice.nlines = 0;
        s_failed = 1;                                    /* the alpha's voices stay */
        psx_mod_counter_add("kairi.voice_failed", 1);
        return 0;
    }
    if (!s_victory.nlines && (!ex2_victory(&disc, XC_KAIRI_EX2_ID, &s_victory, &why) ||
                              !psx_mod_spu_sample_bank(KV_BANK_VICTORY, s_victory.body, s_victory.body_size))) {
        s_victory.nlines = 0;
        psx_mod_counter_add("kairi.victory_failed", 1);
    }
    return 1;
}

static void kairi_bank_hook(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t slot = cpu->gpr[17];
    if (slot != 2u && slot != 3u) return;
    const uint32_t side = slot - 2u;
    s_bank[side] = s_lines[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_KAIRI_ID || !xc_loading(side, XC_KAIRI) || !kairi_voice_load()) return;
    if (!psx_mod_host_write_ram(KV_SND_BUFFER, s_voice.bank, s_voice.bank_size)) {
        psx_mod_counter_add("kairi.voice_write_failed", 1);
        return;
    }
    s_bank[side] = 1;
    psx_mod_counter_add("kairi.voice_bank", 1);
}

void kairi_apply_voice(uint32_t side) {
    s_lines[side] = 0;
    if (!s_bank[side] || !kairi_moves_live(side)) return;
    const uint32_t data = kv_data(side);
    uint8_t bytes[KV_BYTES];
    memset(bytes, 0, sizeof(bytes));
    const uint32_t cell = data + KV_LINES_OFF, silent = 0x003C0000u;     /* {0, 0, note 0x3C, volume 0} */
    memcpy(bytes + KV_CELL_OFF, &cell, 4);
    memcpy(bytes + KV_PAIN_OFF, s_voice.pain, sizeof(s_voice.pain));
    for (uint32_t i = 0; i < KV_LINES; ++i)
        memcpy(bytes + KV_LINES_OFF + 4u * i, i < s_voice.nlines ? (const void*)s_voice.line[i] : (const void*)&silent, 4);
    for (uint32_t k = 0; k < KV_BYTES; k += 4) {
        uint32_t word;
        memcpy(&word, bytes + k, 4);
        es_store(side, data + k, word);
    }
    s_lines[side] = 1;
    psx_mod_counter_add("kairi.voice_lines", 1);
}

/* The line of a victory pose, by the alpha's index: 0xB is the pose of the EX2's lines 0 to 2 (animation 0x32D, frame 8), 0xC and
 * 0xA the two moments of the 0x32F one (its lines 3 and 4); 9 is the same animation, from the start. */
static void kairi_victory_line(uint32_t side, uint32_t index) {
    uint32_t line;
    if (psx_mod_read_byte(EX2_PHASE) != EX2_PHASE_MATCH) return;
    if (index == 0xBu) line = (psx_mod_read_word(0x801C05D8u) >> 16) % 3u;
    else if (index == 0xCu || index == 9u) line = 3u;
    else if (index == 0xAu) line = 4u;
    else return;
    if (line < s_victory.nlines && ex2_private_play(side, KV_BANK_VICTORY, &s_victory.line[line]))
        psx_mod_counter_add("kairi.victory_played", 1);
}

static void kairi_voice_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t id = (cpu->gpr[4] >> 2) & 0xFFu, side = cpu->gpr[5] & 0xFFu;
    if (id != XC_KAIRI_ID || side > 1u || !s_bank[side] || !s_lines[side]) return;
    uint32_t ra = cpu->gpr[31];
    const uint32_t shift = es_ovl_base[1] - es_ovl_base[0], index = cpu->gpr[6] & 0xFFu;
    if (ra - es_ovl_base[1] < ES_OVL_WINDOW) ra -= shift;
    uint32_t out = KV_SILENT;
    if (kairi_own_code(ra)) {
        if (index < s_voice.nlines) out = index;
    } else if (ra >= KV_WIN_FIRST && ra < KV_WIN_END) {
        kairi_victory_line(side, index);
    } else {
        psx_mod_counter_add("kairi.voice_unmapped", 1);
    }
    cpu->gpr[6] = out;
    cpu->gpr[1] = kv_data(side) + KV_CELL_OFF;
    psx_mod_counter_add("kairi.voice_played", 1);
}

static void kairi_pain_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t offset = cpu->gpr[4] - ES_PLAYER, side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side > 1u || !s_bank[side] || !s_lines[side]) return;
    if (psx_mod_read_byte(cpu->gpr[4] + 2) != XC_KAIRI_ID) return;
    cpu->gpr[5] = kv_data(side) + KV_PAIN_OFF - 16u * XC_KAIRI_ID - 0x4E64u;
    psx_mod_counter_add("kairi.pain_played", 1);
}

/* The aura of his level 3 plays line 0x12, a sample that loops until the aura's own routine keys it off (voice_next in the recipe). When
 * the opponent falls inside it, the game wipes the ball objects at the start of the replay and that routine never runs: the voice
 * went on through the replay and into the next round. Here, an aura that vanished before turning its voice off has it keyed off. */
#define KV_BALLS      0x801DF158u   /* side * 0x2188 + index * 0x10C4, two per side */
#define KV_SIDE_STEP  0x2188u
#define KV_BALL_STEP  0x10C4u
#define KV_AURA       4u            /* its ball type; +4 state (5 on = over), +6 phase, +7 = its voice is off, +0xBE = the voice */
#define KV_SPU_KOFF   0x1F801D8Cu

void kairi_voice_vblank(void) {
    for (uint32_t side = 0; side < 2; ++side) {
        if (!s_loop[side] && !s_lines[side]) continue;
        uint8_t voice = 0, over = 0;
        for (uint32_t i = 0; i < 2 && s_lines[side]; ++i) {
            const uint32_t obj = KV_BALLS + side * KV_SIDE_STEP + i * KV_BALL_STEP;
            if (!psx_mod_read_byte(obj) || psx_mod_read_byte(obj + 2) != KV_AURA || !psx_mod_read_byte(obj + 6)) continue;
            if (psx_mod_read_byte(obj + 4) >= 5u || psx_mod_read_byte(obj + 7)) over = 1;
            else voice = psx_mod_read_byte(obj + 0xBE);
        }
        if (voice < 4u + 4u * side || voice > 7u + 4u * side) voice = 0;
        if (!voice && !over && s_loop[side]) {
            psx_mod_write_half(KV_SPU_KOFF, (uint16_t)(1u << s_loop[side]));
            psx_mod_counter_add("kairi.loop_cut", 1);
        }
        s_loop[side] = voice;
    }
}

/* After a state load: the sound memory came back with the state; his lines are in RAM when their pointer is. */
void kairi_voice_sync(uint32_t side) {
    s_loop[side] = 0;
    const uint32_t data = kv_data(side);
    s_bank[side] = s_lines[side] = kairi_moves_live(side) && psx_mod_read_word(data + KV_CELL_OFF) == data + KV_LINES_OFF &&
                                   (s_voice.nlines || kairi_voice_load());
}

void kairi_voice_reset(void) {
    s_failed = 0;
    memset(s_bank, 0, sizeof(s_bank));
    memset(s_lines, 0, sizeof(s_lines));
    memset(s_loop, 0, sizeof(s_loop));
}

void kairi_voice_register(const char* id) {
    xc_site(id, KV_SITE_BANK, KV_WORD_BANK, kairi_bank_hook);
    xc_site(id, KV_SITE_VOICE, KV_WORD_VOICE, kairi_voice_line);
    xc_site(id, KV_SITE_PAIN, KV_WORD_PAIN, kairi_pain_line);
}
