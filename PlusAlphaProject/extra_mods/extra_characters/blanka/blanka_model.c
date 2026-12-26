/* Blanka, part 1: the model (Select on C. Jack, id 0x08). Part of the Extra Characters plugin.
 *
 * Third fighter imported from Street Fighter EX2 Plus, on the same ground as Hayate: it needs the player's own EX2 disc
 * (the "ex2-disc" resource); without it C. Jack offers no variant. Everything common to the imported fighters is in
 * ex2/ex2_side.c. His moves are blanka_moves.c and his voices blanka_voice.c. What is his alone here:
 *
 *   - skeleton: 19 bones, where C. Jack has a 20th one, the bat (bone 19, child of 7). His PAC brings his own children
 *     table, so the bone is never reached; its mesh pointer is also cleared so the stale matrix draws nothing;
 *   - mesh: the two constants of the fighter setup (0xF180, 0xF1C0 in 0x80163CB0) grow on his side by what his PAC asks
 *     for (packet_extra);
 *   - C. Jack's two fighter objects (overlay table entries 10 and 11: 0x80047A80, quads hung from bone 2 in his costume's
 *     colors, and 0x80049550, the counters of +0x1460/+0x1464 with their sounds) are switched off on his side.
 * The code-drawn parts of the executable (0x80164F00) cover only ids 1, 0x13 and 0x19: nothing of C. Jack's there. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "blanka.h"
#include "blanka_texture_recipe.h"
#include "../ex2/ex2_side.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define BK_SITE_SKELETON 0x80163DDCu /* the same sites as Sagat's and Hayate's: each fighter acts on his side only */
#define BK_WORD_SKELETON 0x3C01801Bu
#define BK_SITE_DRAW     0x8010C1E0u
#define BK_WORD_DRAW     0x27BDFFD8u
#define BK_SITE_OBJECT   0x80167E58u
#define BK_WORD_OBJECT   0x92020000u
#define BK_SITE_ANIM_A   0x8011562Cu
#define BK_SITE_ANIM_B   0x80115870u
#define BK_WORD_ANIM     0x00431021u
#define BK_SITE_POSE_1   0x80115A5Cu
#define BK_SITE_POSE_2   0x80115BD8u
#define BK_WORD_POSE_A3  0x860301DAu
#define BK_SITE_POSE_3   0x80116334u
#define BK_SITE_POSE_4   0x801168F4u
#define BK_WORD_POSE_S1  0x920201D5u
#define BK_SITE_ROOM_A   0x801640ACu
#define BK_WORD_ROOM_A   0x02C2B821u
#define BK_SITE_ROOM_B   0x801640B8u
#define BK_WORD_ROOM_B   0x8FB20028u
#define BK_SITE_ROOM_C   0x80164184u
#define BK_WORD_ROOM_C   0x0262B821u
#define BK_OBJECTS       0x801D2040u /* 4 slots of 0x514: +0 active, +2 type, +0x10 fighter */
#define BK_OBJECT_STEP   0x514u
#define BK_OVL_TABLE     0x1524u     /* fighter: pointer to its overlay's entry table */
#define BK_ENTRY_TYPE0   0x28u       /* entry 10: handler of an object of type 0 */
#define BK_ENTRY_TYPE1   0x2Cu       /* entry 11: any other type */
#define BK_CJACK_OBJ0    0x80047A80u /* C. Jack's stock handlers, side 1 */
#define BK_CJACK_OBJ1    0x80049550u
#define BK_BONE_MESH     0x2ACu      /* fighter + this + 0xC0 * bone: the bone's mesh, 0 = not drawn */
#define BK_BONE_STEP     0xC0u
#define BK_BAT_BONE      19u

Ex2Pac blanka_pacs[3];
uint8_t blanka_failed;
uint8_t blanka_side_live[2];

/* C. Jack's stock PAC, read from the player's disc: the template his PAC is built from. */
static int blanka_slot_pac(const uint8_t** data, uint32_t* size) {
    static uint8_t* s_pac;
    static uint32_t s_size;
    if (!s_pac) {
        uint32_t want = 0, got = 0;
        if (!psx_mod_read_disc_file("PL/P08.PAC", NULL, 0, &want) || !want || want > 0x80000u) return 0;
        uint8_t* p = (uint8_t*)malloc(want);
        if (!p) return 0;
        if (!psx_mod_read_disc_file("PL/P08.PAC", p, want, &got) || got != want) {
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

/* The Super Electricity hits with an object of its own in the EX2 (overlay 0x8003281C): two points that sweep from his chest
 * to 0x280 on each side, 0x180 up and down, for 100 frames and up to 25 hits of the records 3 to 8. Here its animation
 * does it: six spheres on bone 0, which faces the way he does (z forward), with the record 3. His moves re-arm the hit
 * (super_tick in blanka_moves_recipe.py). The object did not stop him at each hit and struck so often that the victim hung
 * in the air; so the record gets no pause for him, one frame for the victim, and a small lift, straight up. The entry has room for one span: {first frame, frames, all six | record 0}. */
#define BK_SUPER_ANIM    0x36Du
#define BK_RECORDS       0xA0u
#define BK_ATTACK_BALLS  0x20A0u
#define BK_FIRST_BALL    0xF0u       /* free in his table */
#define BK_SUPER_RECORD  3u

static void blanka_super_hits(Ex2Pac* pac) {
    static const int16_t ball[6][2] = {{100, 200}, {-100, 200}, {330, 170}, {-330, 170}, {520, 140}, {-520, 140}};
    static const uint8_t span[6] = {6, 0x64, 0x3F, 0xFF, 0xFF, 0xFF};
    uint32_t sec6, sec7, id = 0, entry;
    memcpy(&sec6, pac->data + 4 * 6, 4);
    memcpy(&sec7, pac->data + 4 * 7, 4);
    while (id < 0x100 && pac->ex2_of[id] != BK_SUPER_ANIM) ++id;
    if (id == 0x100) return;
    memcpy(&entry, pac->data + sec7 + 4 * (0x300 + id), 4);
    uint8_t* e = pac->data + sec7 + entry;
    if (!entry || e[13] != 0 || e[16] != 0xFF) {                /* {0, 9, 0}, end, end, end */
        psx_mod_counter_add("blanka.super_no_hits", 1);
        return;
    }
    e[0] = BK_SUPER_RECORD;
    for (uint32_t k = 0; k < 6; ++k) {
        const int16_t at[3] = {0, 0, ball[k][0]};
        uint8_t* b = pac->data + sec6 + BK_ATTACK_BALLS + 8 * (BK_FIRST_BALL + k);
        e[3 + k] = (uint8_t)(BK_FIRST_BALL + k);
        b[0] = 0;
        b[1] = (uint8_t)ball[k][1];
        memcpy(b + 2, at, sizeof(at));
    }
    memcpy(e + 13, span, sizeof(span));
    uint8_t* r = pac->data + sec6 + BK_RECORDS + 32 * BK_SUPER_RECORD;
    r[3] = r[3] & 0x0F;                                         /* air lift, class 0 (27 a frame), whoever the victim is: */
    r[0xD] |= 0x08;                                             /* flag 0x800 */
    r[5] = 8;
    r[8] = 0xAD;                                                /* pause classes: attacker 10 (none), victim 13 (1) */
}

/* Ground Shave Rolling: the EX2 damage row 0x26 (12 to 15 points) becomes the alpha's 3, the nearest one. But the EX2 fades
 * a combo faster, and its six hits took 81 points here against 51 there. The row 2 takes 56, and 11 at the first hit, as there. */
#define BK_SHAVE_RECORD  0x41u
#define BK_SHAVE_DAMAGE  2u

static void blanka_shave_damage(Ex2Pac* pac) {
    uint32_t sec6;
    memcpy(&sec6, pac->data + 4 * 6, 4);
    pac->data[sec6 + BK_RECORDS + 32 * BK_SHAVE_RECORD + 1] = BK_SHAVE_DAMAGE;
}

/* The victims of his throws leave with the reactions 0x55 (bite, record 1) and 0x54 (Jungle Beat, record 2), which the alpha
 * does not have. The general rule made them 8, a blow on the ground: nobody looked for the floor, and the opponent fell
 * through it until Blanka's animation was over. The alpha's 0x45 (Ryu's throw) is the same as they are: it keeps the speed the
 * throw gave, lands, bounces and gets up. It also hurts at the landing, as 0x54 does and 0x55 does not (blanka_damage in blanka_moves.c). */
#define BK_THROW_RELEASE  0x45u
#define BK_NO_REACTION    0x08u      /* what the converter puts for a reaction the alpha does not have */

static void blanka_throw_release(Ex2Pac* pac) {
    uint32_t sec6;
    memcpy(&sec6, pac->data + 4 * 6, 4);
    for (uint32_t k = 1; k <= 2; ++k) {
        uint8_t* reaction = pac->data + sec6 + BK_RECORDS + 32 * k;
        if (*reaction == BK_NO_REACTION) *reaction = BK_THROW_RELEASE;
    }
}

static void blanka_finish(Ex2Pac* pac, uint32_t costume) {
    /* the owner's repaint over the EX2 page (tools/ex2_texture_recipe.py) */
    const int painted = ex2_texture_apply(pac->data, pac->size, costume, &blanka_texture);
    psx_mod_counter_add(painted ? "blanka.texture_applied" : "blanka.texture_guard_fail", 1);
    blanka_effects_faces(pac, costume, painted ? blanka_tex_face[costume] : NULL);
    blanka_effects_texture(pac);
    blanka_super_hits(pac);
    blanka_shave_damage(pac);
    blanka_throw_release(pac);
}

static Ex2Side s_blanka = {
    .ex2_id = XC_BLANKA_EX2_ID, .slot_id = XC_CJACK, .pacs = blanka_pacs, .live = blanka_side_live,
    .failed = &blanka_failed, .slot_pac = blanka_slot_pac, .finish = blanka_finish, .count = EX2_SIDE_COUNTERS("blanka"),
};

void blanka_reset(void) {
    ex2_side_reset(&s_blanka);
    blanka_moves_reset();
    blanka_voice_reset();
    blanka_effects_clear(0);
    blanka_effects_clear(1);
}

/* After a state load the RAM decides who is on each side. */
void blanka_sync(uint32_t side) {
    ex2_side_sync(&s_blanka, side);
    blanka_moves_sync(side);
    blanka_voice_sync(side);
    blanka_effects_clear(side);
}

void blanka_apply_pac(uint32_t side) { ex2_side_apply_pac(&s_blanka, side); }

int blanka_pac_live(uint32_t side) { return ex2_side_pac_live(&s_blanka, side); }

static void blanka_skeleton(struct CPUState* cpu, uint32_t address) {
    (void)address;
    (void)ex2_side_skeleton(&s_blanka, cpu);
}

static void blanka_draw(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t fighter = cpu->gpr[4];
    const int side = ex2_side_of(&s_blanka, fighter);
    if (side >= 0) {
        const uint32_t bat = fighter + BK_BONE_MESH + BK_BONE_STEP * BK_BAT_BONE;
        if (psx_mod_read_word(bat)) psx_mod_write_word(bat, 0);
    }
    (void)ex2_side_draw(&s_blanka, cpu);
    if (side >= 0 && blanka_moves_live((uint32_t)side)) blanka_effects_draw(cpu, (uint32_t)side, fighter, xc_vblanks);
}

static void blanka_anim_lookup(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_anim_lookup(&s_blanka, cpu, address);
}

static void blanka_pose(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_pose(&s_blanka, cpu, address);
}

/* Fighter setup: more room for the main mesh's packets; the shadow boxes' table and packets move down with it. */
static void blanka_packet_room(struct CPUState* cpu, uint32_t address) {
    const int side = ex2_side_of(&s_blanka, cpu->gpr[20]);
    const int live = side < 0 ? 0 : blanka_pac_live((uint32_t)side);
    if (!live) return;
    cpu->gpr[address == BK_SITE_ROOM_B ? 19 : 2] += blanka_pacs[live - 1].packet_extra;
}

/* C. Jack's fighter objects, switched off before the loop (0x80167E34) reads them, like Ryu's cloth on Sagat's side.
 * Only while the overlay table still leads to C. Jack's own handlers: a handler installed by his moves is kept. */
static void blanka_object(struct CPUState* cpu, uint32_t address) {
    const uint32_t slot = cpu->gpr[16];
    (void)address;
    if (slot - BK_OBJECTS >= 4 * BK_OBJECT_STEP || (slot - BK_OBJECTS) % BK_OBJECT_STEP || !psx_mod_read_byte(slot))
        return;                                             /* not a slot, or free */
    const uint32_t fighter = psx_mod_read_word(slot + 0x10);
    const int side = ex2_side_of(&s_blanka, fighter);
    if (side < 0) return;
    const int first = psx_mod_read_byte(slot + 2) == 0;
    const uint32_t handler = psx_mod_read_word(psx_mod_read_word(fighter + BK_OVL_TABLE) +
                                               (first ? BK_ENTRY_TYPE0 : BK_ENTRY_TYPE1));
    if (handler != (first ? BK_CJACK_OBJ0 : BK_CJACK_OBJ1) + (es_ovl_base[side] - es_ovl_base[0])) return;
    psx_mod_write_byte(slot, 0);
    psx_mod_counter_add("blanka.objects_removed", 1);
}

void blanka_register(const char* id) {
    xc_site(id, BK_SITE_SKELETON, BK_WORD_SKELETON, blanka_skeleton);
    xc_site(id, BK_SITE_DRAW, BK_WORD_DRAW, blanka_draw);
    xc_site(id, BK_SITE_OBJECT, BK_WORD_OBJECT, blanka_object);
    xc_site(id, BK_SITE_ANIM_A, BK_WORD_ANIM, blanka_anim_lookup);
    xc_site(id, BK_SITE_ANIM_B, BK_WORD_ANIM, blanka_anim_lookup);
    xc_site(id, BK_SITE_POSE_1, BK_WORD_POSE_A3, blanka_pose);
    xc_site(id, BK_SITE_POSE_2, BK_WORD_POSE_A3, blanka_pose);
    xc_site(id, BK_SITE_POSE_3, BK_WORD_POSE_S1, blanka_pose);
    xc_site(id, BK_SITE_POSE_4, BK_WORD_POSE_S1, blanka_pose);
    xc_site(id, BK_SITE_ROOM_A, BK_WORD_ROOM_A, blanka_packet_room);
    xc_site(id, BK_SITE_ROOM_B, BK_WORD_ROOM_B, blanka_packet_room);
    xc_site(id, BK_SITE_ROOM_C, BK_WORD_ROOM_C, blanka_packet_room);
    blanka_moves_register(id);
    blanka_effects_register(id);
    blanka_voice_register(id);
}
