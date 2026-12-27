/* Sagat, part 1: the model (Select on Ryu, id 0x0C). Part of the Extra Characters plugin.
 *
 * First fighter imported from Street Fighter EX2 Plus (docs/IMPORTAR_LUTADOR_EX2.md).
 * Needs the player's own EX2 disc, the feature's optional verified resource
 * "ex2-disc"; without it Ryu offers no variant. Right after Ryu's PAC is read, the
 * side's PAC is replaced by one built from Ryu's (animations, boxes, effects) with
 * Sagat's mesh, texture and bone lengths (ex2/ex2_fighter.c); when the fighter is
 * set up, the skeleton pointer of that side is moved to Sagat's bone lengths. His
 * texture is the EX2's with the owner's repaint on top (ex2/ex2_texture.c). The
 * joint skin, the animation bank lookup and the pose server are shared by every EX2
 * fighter (ex2/ex2_side.c); this file holds his Ex2Side, the hooks and the removal of
 * Ryu's cloth. His moves are sagat_moves.c; his voices, sagat_voice.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "sagat.h"
#include "sagat_texture_recipe.h"
#include "../ex2/ex2_side.h"

#include <stdint.h>
#include <string.h>

#define XC_SITE_SKELETON 0x80163DDCu /* lui at,0x801B after `lw fp` (bone offsets); s4 = fighter */
#define XC_WORD_SKELETON 0x3C01801Bu
#define XC_SITE_DRAW     0x8010C1E0u /* fighter body draw entry (addiu sp,-0x28); a0 = fighter */
#define XC_WORD_DRAW     0x27BDFFD8u
#define XC_SITE_OBJECT   0x80167E58u /* fighter object loop: lbu v0,(s0) reads the slot's active byte */
#define XC_WORD_OBJECT   0x92020000u
#define XC_SITE_ANIM_A   0x8011562Cu /* addu v0,v0,v1 in the animation switch (0x80115574): v0 = index * 4, */
#define XC_SITE_ANIM_B   0x80115870u /* v1 = bank; s0 = fighter, bank table in s2 (A) or s4 (B, 0x801157A4) */
#define XC_WORD_ANIM     0x00431021u
#define XC_SITE_POSE_1   0x80115A5Cu /* lh v1,0x1DA(s0): pose pointer in a3 (0x801157A4, position only) */
#define XC_SITE_POSE_2   0x80115BD8u /* same, interpolated: position and bones */
#define XC_WORD_POSE_A3  0x860301DAu
#define XC_SITE_POSE_3   0x80116334u /* lbu v0,0x1D5(s0): pose pointer in s1 (0x8011618C) */
#define XC_SITE_POSE_4   0x801168F4u /* same in 0x80116764, interpolated */
#define XC_WORD_POSE_S1  0x920201D5u
#define XC_OBJECTS       0x801D2040u /* 4 slots of 0x514: +0 active, +2 type, +0x10 fighter */
#define XC_OBJECT_STEP   0x514u

Ex2Pac sagat_pacs[3];   /* Sagat's PAC per costume, built on first use */
uint8_t sagat_failed;
uint8_t sagat_side_live[2]; /* the side's PAC in RAM is Sagat's */

/* Own texture (tools/ex2_texture_recipe.py): repainted palettes and indices over the EX2 page, only when the
 * page and palettes just built are the expected original ones; otherwise Sagat keeps the EX2 texture. */
static void sagat_finish(Ex2Pac* pac, uint32_t costume) {
    psx_mod_counter_add(ex2_texture_apply(pac->data, pac->size, costume, &sagat_texture) ? "sagat.texture_applied"
                                                                           : "sagat.texture_guard_fail", 1);
}

static Ex2Side s_sagat = {
    .ex2_id = XC_SAGAT_EX2_ID, .slot_id = XC_RYU, .pacs = sagat_pacs, .live = sagat_side_live, .failed = &sagat_failed,
    .slot_pac = es_ryu_pac, .finish = sagat_finish, .count = EX2_SIDE_COUNTERS("sagat"),
};

void sagat_reset(void) {
    ex2_side_reset(&s_sagat);
    sagat_voice_reset();
}

void sagat_apply_pac(uint32_t side) { ex2_side_apply_pac(&s_sagat, side); }

void sagat_sync(uint32_t side) {
    ex2_side_sync(&s_sagat, side);
    sagat_voice_sync(side);
}

int sagat_pac_live(uint32_t side) { return ex2_side_pac_live(&s_sagat, side); }

static void sagat_skeleton(struct CPUState* cpu, uint32_t address) {
    (void)address;
    (void)ex2_side_skeleton(&s_sagat, cpu);
}

static void sagat_draw(struct CPUState* cpu, uint32_t address) {
    (void)address;
    (void)ex2_side_draw(&s_sagat, cpu);
}

/* Ryu's cloth: two fighter objects whose handlers move a chain and draw it.
 * Type 0 is the belt's tail (entry 10 of the overlay table, 0x8004922C on
 * side 1), type 1 the headband's tails (entry 11, 0x80049500). Sagat has
 * neither: his slots are switched off before the loop (0x80167E34) reads
 * them, so the overlay stays as compiled and nothing is drawn. */
static void sagat_object(struct CPUState* cpu, uint32_t address) {
    const uint32_t slot = cpu->gpr[16];
    (void)address;
    if (slot - XC_OBJECTS >= 4 * XC_OBJECT_STEP || (slot - XC_OBJECTS) % XC_OBJECT_STEP ||
        !psx_mod_read_byte(slot))
        return;
    const uint8_t type = psx_mod_read_byte(slot + 2);
    const uint32_t fighter = psx_mod_read_word(slot + 0x10);
    const uint32_t offset = fighter - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side >= 2 || !sagat_side_live[side] ||
        psx_mod_read_byte(fighter + 2) != XC_RYU)
        return;
    psx_mod_write_byte(slot, 0);
    psx_mod_counter_add(type ? "sagat.headband_removed" : "sagat.belt_removed", 1);
}

static void sagat_anim_lookup(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_anim_lookup(&s_sagat, cpu, address);
}

static void sagat_pose(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_pose(&s_sagat, cpu, address);
}

void sagat_register(const char* id) {
    xc_site(id, XC_SITE_SKELETON, XC_WORD_SKELETON, sagat_skeleton);
    xc_site(id, XC_SITE_DRAW, XC_WORD_DRAW, sagat_draw);
    xc_site(id, XC_SITE_OBJECT, XC_WORD_OBJECT, sagat_object);
    xc_site(id, XC_SITE_ANIM_A, XC_WORD_ANIM, sagat_anim_lookup);
    xc_site(id, XC_SITE_ANIM_B, XC_WORD_ANIM, sagat_anim_lookup);
    xc_site(id, XC_SITE_POSE_1, XC_WORD_POSE_A3, sagat_pose);
    xc_site(id, XC_SITE_POSE_2, XC_WORD_POSE_A3, sagat_pose);
    xc_site(id, XC_SITE_POSE_3, XC_WORD_POSE_S1, sagat_pose);
    xc_site(id, XC_SITE_POSE_4, XC_WORD_POSE_S1, sagat_pose);
    sagat_voice_register(id);
    sagat_moves_register(id);
}
