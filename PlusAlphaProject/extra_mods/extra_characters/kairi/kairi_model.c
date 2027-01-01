/* The EX2 Kairi, part 1: the model (Select on Kairi, id 0x00). Part of the Extra Characters plugin.
 *
 * Fourth fighter imported from Street Fighter EX2 Plus, on the same ground as Blanka: it needs the player's own EX2 disc (the
 * "ex2-disc" resource); without it Kairi offers no variant. Everything common to the imported fighters is in ex2/ex2_side.c.
 * His moves are kairi_moves.c, his voices kairi_voice.c and the flames in his hands kairi_hands.c. He is the same fighter in both games: same skeleton, and every
 * animation of the alpha has the EX2 one of the same id. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "kairi.h"
#include "kairi_texture_recipe.h"
#include "../ex2/ex2_side.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define KA_SITE_SKELETON 0x80163DDCu /* the same sites as Sagat's and Hayate's: each fighter acts on his side only */
#define KA_WORD_SKELETON 0x3C01801Bu
#define KA_SITE_DRAW     0x8010C1E0u
#define KA_WORD_DRAW     0x27BDFFD8u
#define KA_SITE_ANIM_A   0x8011562Cu
#define KA_SITE_ANIM_B   0x80115870u
#define KA_WORD_ANIM     0x00431021u
#define KA_SITE_POSE_1   0x80115A5Cu
#define KA_SITE_POSE_2   0x80115BD8u
#define KA_WORD_POSE_A3  0x860301DAu
#define KA_SITE_POSE_3   0x80116334u
#define KA_SITE_POSE_4   0x801168F4u
#define KA_WORD_POSE_S1  0x920201D5u
#define KA_SITE_ROOM_A   0x801640ACu
#define KA_WORD_ROOM_A   0x02C2B821u
#define KA_SITE_ROOM_B   0x801640B8u
#define KA_WORD_ROOM_B   0x8FB20028u
#define KA_SITE_ROOM_C   0x80164184u
#define KA_WORD_ROOM_C   0x0262B821u

Ex2Pac kairi_pacs[3];
uint8_t kairi_failed;
uint8_t kairi_side_live[2];

/* Kairi's stock PAC, read from the player's disc: the template his PAC is built from. */
static int kairi_slot_pac(const uint8_t** data, uint32_t* size) {
    static uint8_t* s_pac;
    static uint32_t s_size;
    if (!s_pac) {
        uint32_t want = 0, got = 0;
        if (!psx_mod_read_disc_file("PL/P00.PAC", NULL, 0, &want) || !want || want > 0x80000u) return 0;
        uint8_t* p = (uint8_t*)malloc(want);
        if (!p) return 0;
        if (!psx_mod_read_disc_file("PL/P00.PAC", p, want, &got) || got != want) {
            free(p);
            return 0;
        }
        s_pac = p;
        s_size = want;
    }
    *data = s_pac;
    *size = s_size;
    return 1;
}

/* His projectiles' texture. Section 4 of the PAC is a TIM the game sends to (832, 128 * side): 256x128 pixels, 4bpp. The lower half
 * of the EX2's own sheet (PLTEX/KAO_00.DP) takes its place whole; the 32x32 tile the spheres use from the EX2's common page
 * (MOG16/GEF2.D) goes to an empty corner, and the 32 palettes to one of its empty rows each, from line 96 on. The numbers match
 * CLUT_ROW and make_in in tools/kairi_moves_recipe.py. */
#define KA_SHEET_SECTION 4u
#define KA_SHEET_SIZE    0x4220u
#define KA_SHEET_IMAGE   0x220u
#define KA_KAO_IMAGE     0x4000u
#define KA_KAO_PALETTES  0xA600u

/* Before it, the owner's repaint over the EX2 page of the body (tools/ex2_texture_recipe.py). */
static void kairi_finish(Ex2Pac* pac, uint32_t costume) {
    psx_mod_counter_add(ex2_texture_apply(pac->data, pac->size, costume, &kairi_texture) ? "kairi.texture_applied"
                                                                                         : "kairi.texture_guard_fail", 1);
    Ex2Disc disc;
    const uint8_t *kao, *common;
    uint32_t kao_size, common_size, at;
    memcpy(&at, pac->data + 4u * KA_SHEET_SECTION, 4);
    if (!xc_ex2_disc(&disc) || !ex2_find_file(&disc, "PLTEX/KAO_00.DP", &kao, &kao_size) || kao_size < KA_KAO_PALETTES + 0x400u ||
        !ex2_find_file(&disc, "MOG16/GEF2.D", &common, &common_size) || common_size < 0x10000u ||
        at > pac->size || pac->size - at < KA_SHEET_SIZE || pac->data[at] != 0x10u || pac->data[at + 4] != 8u) {
        psx_mod_counter_add("kairi.sheet_failed", 1);
        return;
    }
    uint8_t* image = pac->data + at + KA_SHEET_IMAGE;
    memcpy(image, kao + KA_KAO_IMAGE, 0x4000);
    for (uint32_t r = 0; r < 32; ++r) {
        memcpy(image + 128u * r + 112u, common + 256u * (64u + r) + 32u, 16);
        memcpy(image + 128u * (96u + r), kao + KA_KAO_PALETTES + 32u * r, 32);
    }
    psx_mod_counter_add("kairi.sheet", 1);
    psx_mod_counter_add(kairi_hands_texture(pac, image) ? "kairi.hands_texture" : "kairi.hands_no_texture", 1);
}

static Ex2Side s_kairi = {
    .ex2_id = XC_KAIRI_EX2_ID, .slot_id = XC_KAIRI_ID, .pacs = kairi_pacs, .live = kairi_side_live,
    .failed = &kairi_failed, .slot_pac = kairi_slot_pac, .finish = kairi_finish, .count = EX2_SIDE_COUNTERS("kairi"),
};

void kairi_reset(void) {
    ex2_side_reset(&s_kairi);
    kairi_moves_reset();
    kairi_voice_reset();
    kairi_hands_clear(0);
    kairi_hands_clear(1);
}

/* After a state load the RAM decides who is on each side. */
void kairi_sync(uint32_t side) {
    ex2_side_sync(&s_kairi, side);
    kairi_moves_sync(side);
    kairi_voice_sync(side);
    kairi_hands_clear(side);
}

void kairi_apply_pac(uint32_t side) { ex2_side_apply_pac(&s_kairi, side); }

int kairi_pac_live(uint32_t side) { return ex2_side_pac_live(&s_kairi, side); }

static void kairi_skeleton(struct CPUState* cpu, uint32_t address) {
    (void)address;
    (void)ex2_side_skeleton(&s_kairi, cpu);
}

static void kairi_draw(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t fighter = cpu->gpr[4];
    const int side = ex2_side_of(&s_kairi, fighter);
    (void)ex2_side_draw(&s_kairi, cpu);
    if (side >= 0 && kairi_moves_live((uint32_t)side)) kairi_hands_draw(cpu, (uint32_t)side, fighter, xc_vblanks);
}

static void kairi_anim_lookup(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_anim_lookup(&s_kairi, cpu, address);
}

static void kairi_pose(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_pose(&s_kairi, cpu, address);
}

/* Fighter setup: more room for the main mesh's packets; the shadow boxes' table and packets move down with it. */
static void kairi_packet_room(struct CPUState* cpu, uint32_t address) {
    const int side = ex2_side_of(&s_kairi, cpu->gpr[20]);
    const int live = side < 0 ? 0 : kairi_pac_live((uint32_t)side);
    if (!live) return;
    cpu->gpr[address == KA_SITE_ROOM_B ? 19 : 2] += kairi_pacs[live - 1].packet_extra;
}

void kairi_register(const char* id) {
    xc_site(id, KA_SITE_SKELETON, KA_WORD_SKELETON, kairi_skeleton);
    xc_site(id, KA_SITE_DRAW, KA_WORD_DRAW, kairi_draw);
    xc_site(id, KA_SITE_ANIM_A, KA_WORD_ANIM, kairi_anim_lookup);
    xc_site(id, KA_SITE_ANIM_B, KA_WORD_ANIM, kairi_anim_lookup);
    xc_site(id, KA_SITE_POSE_1, KA_WORD_POSE_A3, kairi_pose);
    xc_site(id, KA_SITE_POSE_2, KA_WORD_POSE_A3, kairi_pose);
    xc_site(id, KA_SITE_POSE_3, KA_WORD_POSE_S1, kairi_pose);
    xc_site(id, KA_SITE_POSE_4, KA_WORD_POSE_S1, kairi_pose);
    xc_site(id, KA_SITE_ROOM_A, KA_WORD_ROOM_A, kairi_packet_room);
    xc_site(id, KA_SITE_ROOM_B, KA_WORD_ROOM_B, kairi_packet_room);
    xc_site(id, KA_SITE_ROOM_C, KA_WORD_ROOM_C, kairi_packet_room);
    kairi_voice_register(id);
    kairi_moves_register(id);
}
