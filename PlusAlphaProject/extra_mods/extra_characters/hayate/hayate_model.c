/* Hayate, part 1: the model (Select on Hokuto, id 0x01). Part of the Extra Characters plugin.
 *
 * Second fighter imported from Street Fighter EX2 Plus. Like Sagat he needs the player's own EX2 disc (the "ex2-disc"
 * resource); without it Hokuto offers no variant. Everything common to the imported fighters is in ex2/ex2_side.c.
 * His moves are hayate_moves.c and his voices hayate_voice.c. What is his alone here:
 *
 *   - skeleton: 21 bones, a sword on each hand (bones 19 and 20), where Hokuto has a three-bone lock of hair. His PAC
 *     brings his own children table;
 *   - mesh: the two swords make it bigger than the stock packet area; the two constants of the fighter setup
 *     (0xF180, 0xF1C0 in 0x80163CB0) grow on his side only;
 *   - Hokuto's hair object and her code-drawn trousers are switched off on his side;
 *   - his skirt and ponytail, which the EX2 builds by code, are joint skin (ex2_extra_cloth.py). */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "hayate.h"
#include "hayate_texture_recipe.h"
#include "../ex2/ex2_side.h"

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define HY_SITE_SKELETON 0x80163DDCu /* the same sites as Sagat's (sagat_model.c): each fighter acts on his side only */
#define HY_WORD_SKELETON 0x3C01801Bu
#define HY_SITE_DRAW     0x8010C1E0u
#define HY_WORD_DRAW     0x27BDFFD8u
#define HY_SITE_BONE     0x8010C3BCu /* body draw, after each bone: s1 = fighter, s2 = bone, s0 -> its {mesh, packets} + 4 */
#define HY_WORD_BONE     0x261000C0u
#define HY_SITE_OBJECT   0x80167E58u
#define HY_WORD_OBJECT   0x92020000u
#define HY_SITE_ANIM_A   0x8011562Cu
#define HY_SITE_ANIM_B   0x80115870u
#define HY_WORD_ANIM     0x00431021u
#define HY_SITE_POSE_1   0x80115A5Cu
#define HY_SITE_POSE_2   0x80115BD8u
#define HY_WORD_POSE_A3  0x860301DAu
#define HY_SITE_POSE_3   0x80116334u
#define HY_SITE_POSE_4   0x801168F4u
#define HY_WORD_POSE_S1  0x920201D5u
#define HY_SITE_ROOM_A   0x801640ACu /* addu s7,s6,v0 after `ori v0,zero,0xF1C0`; s4 = fighter in the whole routine */
#define HY_WORD_ROOM_A   0x02C2B821u
#define HY_SITE_ROOM_B   0x801640B8u /* lw s2,0x28(sp) after `ori s3,zero,0xF180` */
#define HY_WORD_ROOM_B   0x8FB20028u
#define HY_SITE_ROOM_C   0x80164184u /* addu s7,s3,v0 after `ori v0,zero,0xF180` */
#define HY_WORD_ROOM_C   0x0262B821u
#define HY_SITE_TROUSERS 0x80165038u /* beq v1,v0 (id 1): the call that draws Hokuto's trousers; s1 = fighter */
#define HY_WORD_TROUSERS 0x10620009u
#define HY_OBJECTS       0x801D2040u /* 4 slots of 0x514: +0 active, +2 type, +0x10 fighter */
#define HY_OBJECT_STEP   0x514u
#define HY_MODE          0x1512u
#define HY_STATE         0x1517u
#define HY_SWORD_FLAGS   0x145Cu     /* the EX2's +0x16F4 */
#define HY_PHASE         0x801D39B9u /* phase of the match (EX2 0x801E6671): 7 and 8 = after the round */
#define HY_BONE_MESH     0x2ACu      /* fighter + this + 0xC0 * bone: the bone's mesh, 0 = not drawn */
#define HY_BONE_STEP     0xC0u
#define HY_SWORD_A       19u         /* child of bone 7; 20, of bone 11, holds the other one */

Ex2Pac hayate_pacs[3];
uint8_t hayate_failed;
uint8_t hayate_side_live[2];

/* Hokuto's stock PAC, read from the player's disc: the template his PAC is built from. */
static int hayate_slot_pac(const uint8_t** data, uint32_t* size) {
    static uint8_t* s_pac;
    static uint32_t s_size;
    if (!s_pac) {
        uint32_t want = 0, got = 0;
        if (!psx_mod_read_disc_file("PL/P01.PAC", NULL, 0, &want) || !want || want > 0x80000u) return 0;
        uint8_t* p = (uint8_t*)malloc(want);
        if (!p) return 0;
        if (!psx_mod_read_disc_file("PL/P01.PAC", p, want, &got) || got != want) {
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

/* --- ponytail ------------------------------------------------------------- */

#define HY_BONES         0x1FCu
#define HY_BONE_WORLD    0x48u       /* bone record: 3x3 s16 without the camera; its translation (s32) at +0x5C */
#define HY_BONE_ORIGIN   0x5Cu
#define HY_PAUSED        0x801C2E22u /* not zero while the game is paused (the hair of the slot fighter stops too) */
#define HY_LINK          56.0f       /* length of a link */

/* The EX2 (0x8003390C) hangs a two-link chain from the back of the head, in world space (y down): each link falls,
 * is pushed out of a sphere on the head and one on the chest, and is put back at its distance from the one before.
 * Same numbers here, once per frame; only for the picture, nothing in the game reads it. */
typedef struct Ponytail {
    float node[3][3];
    uint32_t frame;
    int started;
} Ponytail;

static Ponytail s_tail[2];

static void hy_world(uint32_t fighter, uint32_t bone, Ex2Mat* o) {
    const uint32_t rec = fighter + HY_BONES + HY_BONE_STEP * bone;
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) o->m[r][c] = (int16_t)psx_mod_read_half(rec + HY_BONE_WORLD + 2 * (3 * r + c)) / 4096.0f;
        o->m[r][3] = (float)(int32_t)psx_mod_read_word(rec + HY_BONE_ORIGIN + 4 * r);
    }
}

static void hy_apply(const Ex2Mat* m, float x, float y, float z, float w, float o[3]) {
    for (int r = 0; r < 3; ++r) o[r] = m->m[r][0] * x + m->m[r][1] * y + m->m[r][2] * z + m->m[r][3] * w;
}

static float hy_distance(const float a[3], const float b[3]) {
    const float d[3] = {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
    return sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
}

/* o = from + length * unit(to - from) */
static void hy_toward(const float from[3], const float to[3], float length, float o[3]) {
    const float d = hy_distance(to, from);
    const float k = d > 0.001f ? length / d : 0.0f;
    float r[3];
    for (int c = 0; c < 3; ++c) r[c] = from[c] + (to[c] - from[c]) * k;
    if (d <= 0.001f) r[1] = from[1] + length;
    memcpy(o, r, sizeof(r));
}

static void hy_tail_step(Ponytail* t, const float head[3], const float chest[3], const float push[3]) {
    for (int i = 1; i < 3; ++i) {
        float* p = t->node[i];
        const float* prev = t->node[i - 1];
        float at[3];
        p[1] += (float)(0x7800 - (i << 11)) / 4096.0f;
        if (hy_distance(p, head) < 64.0f) {
            hy_toward(head, prev, 81.0f, at);
            for (int c = 0; c < 3; ++c) p[c] += (at[c] - p[c]) / 4.0f;
        }
        if (hy_distance(p, chest) < 81.0f) {
            const float pushed[3] = {prev[0] + push[0], prev[1] + push[1], prev[2] + push[2]};
            hy_toward(chest, pushed, 81.0f, at);
            for (int c = 0; c < 3; ++c) p[c] += (at[c] - p[c]) / 4.0f;
        }
        hy_toward(prev, p, HY_LINK, p);
        if (p[1] > 0.0f) p[1] = 0.0f;                     /* the floor */
    }
}

/* The two links as matrices with the camera: world -> head bone -> the matrix the game draws the head with. */
static void hayate_links(uint32_t side, uint32_t fighter, const Ex2Mat* bones, Ex2Mat links[EX2_LINKS]) {
    Ponytail* t = &s_tail[side];
    Ex2Mat head, torso, inv, to_camera;
    float root[3], head_ball[3], chest[3], push[3];
    hy_world(fighter, 3, &head);
    hy_world(fighter, 2, &torso);
    hy_apply(&head, -17.0f, 0.0f, -49.0f, 1.0f, root);
    hy_apply(&head, 0.0f, 0.0f, -56.0f, 1.0f, head_ball);
    hy_apply(&torso, 32.0f, 0.0f, 0.0f, 1.0f, chest);
    hy_apply(&torso, -64.0f, 16.0f, 0.0f, 0.0f, push);
    const uint32_t passed = xc_vblanks - t->frame;
    if (!t->started || passed > 30 || hy_distance(root, t->node[0]) > 400.0f) {     /* new fight, scene cut, state load */
        for (int i = 0; i < 3; ++i) memcpy(t->node[i], root, sizeof(root));
        for (int k = 0; k < 60; ++k) hy_tail_step(t, head_ball, chest, push);
        t->started = 1;
    } else if (passed && !psx_mod_read_byte(HY_PAUSED)) {
        memcpy(t->node[0], root, sizeof(root));
        hy_tail_step(t, head_ball, chest, push);
    }
    t->frame = xc_vblanks;
    if (ex2_mat_inverse(&head, &inv)) ex2_mat_mul(&bones[3], &inv, &to_camera);
    else to_camera = bones[3];
    for (int l = 0; l < (int)EX2_LINKS_HAYATE; ++l) {
        const float* p = t->node[l + 1];
        const float d[3] = {p[0] - t->node[l][0], p[1] - t->node[l][1], p[2] - t->node[l][2]};
        const float flat = sqrtf(d[0] * d[0] + d[2] * d[2]), len = sqrtf(flat * flat + d[1] * d[1]);
        const float sx = len > 0.001f ? -d[1] / len : 0.0f, cx = len > 0.001f ? flat / len : 1.0f;
        const float sy = flat > 0.001f ? d[0] / flat : 0.0f, cy = flat > 0.001f ? d[2] / flat : 1.0f;
        const Ex2Mat m = {{{cy, sx * sy, sy * cx, p[0]}, {0.0f, cx, -sx, p[1]}, {-sy, sx * cy, cx * cy, p[2]}}};
        ex2_mat_mul(&to_camera, &m, &links[l]);
    }
}

/* The owner's repaint over the EX2 page (tools/ex2_texture_recipe.py), then the picture of the waves. */
static void hayate_finish(Ex2Pac* pac, uint32_t costume) {
    psx_mod_counter_add(ex2_texture_apply(pac->data, pac->size, costume, &hayate_texture) ? "hayate.texture_applied"
                                                                                          : "hayate.texture_guard_fail", 1);
    hayate_effects_texture(pac);
}

static Ex2Side s_hayate = {
    .ex2_id = XC_HAYATE_EX2_ID, .slot_id = XC_HOKUTO, .pacs = hayate_pacs, .live = hayate_side_live,
    .failed = &hayate_failed, .slot_pac = hayate_slot_pac, .finish = hayate_finish, .links = hayate_links, .nlinks = EX2_LINKS_HAYATE, .count = EX2_SIDE_COUNTERS("hayate"),
};

void hayate_reset(void) {
    ex2_side_reset(&s_hayate);
    hayate_moves_reset();
    hayate_voice_reset();
    hayate_effects_clear(0);
    hayate_effects_clear(1);
    memset(s_tail, 0, sizeof(s_tail));
}

/* After a state load the RAM decides who is on each side. */
void hayate_sync(uint32_t side) {
    ex2_side_sync(&s_hayate, side);
    hayate_moves_sync(side);
    hayate_voice_sync(side);
    hayate_effects_clear(side);
    s_tail[side].started = 0;
}

void hayate_apply_pac(uint32_t side) { ex2_side_apply_pac(&s_hayate, side); }

int hayate_pac_live(uint32_t side) { return ex2_side_pac_live(&s_hayate, side); }

/* The swords (EX2 overlay 0x80034764): his moves set +0x145C, bit 0 for the sword of bone 19 and bit 4 for bone 20's;
 * out of a sword move the flags are cleared. A bone is drawn when its mesh pointer is not zero. */
static void hayate_swords(uint32_t side, uint32_t fighter) {
    static uint32_t mesh[2][2];
    const uint8_t mode = psx_mod_read_byte(fighter + HY_MODE), phase = psx_mod_read_byte(HY_PHASE);
    uint32_t flags = psx_mod_read_word(fighter + HY_SWORD_FLAGS);
    const int keeps = mode == 0x13 || mode == 0x17 || mode == 0x19 ||
                      (mode == 0x12 && psx_mod_read_byte(fighter + HY_STATE) == 0x12) || phase == 7 || phase == 8;
    if (!hayate_moves_live(side) || !keeps) {
        if (flags && hayate_moves_live(side)) psx_mod_write_word(fighter + HY_SWORD_FLAGS, 0);
        flags = 0;
    }
    for (uint32_t k = 0; k < 2; ++k) {
        const uint32_t at = fighter + HY_BONE_MESH + HY_BONE_STEP * (HY_SWORD_A + k);
        const uint32_t now = psx_mod_read_word(at);
        if (now) mesh[side][k] = now;
        const uint32_t want = flags & (k ? 0x10u : 1u) ? mesh[side][k] : 0;
        if (now != want) psx_mod_write_word(at, want);
    }
}

static void hayate_skeleton(struct CPUState* cpu, uint32_t address) {
    (void)address;
    (void)ex2_side_skeleton(&s_hayate, cpu);
}

static void hayate_draw(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const int side = ex2_side_of(&s_hayate, cpu->gpr[4]);
    if (side >= 0) hayate_swords((uint32_t)side, cpu->gpr[4]);
    (void)ex2_side_draw(&s_hayate, cpu);
    if (side >= 0 && hayate_moves_live((uint32_t)side)) hayate_effects_draw(cpu, (uint32_t)side, cpu->gpr[4], xc_vblanks);
}

static void hayate_bone_drawn(struct CPUState* cpu, uint32_t address) {
    (void)address;
    if (ex2_side_of(&s_hayate, cpu->gpr[17]) < 0) return;
    hayate_effects_skirt(cpu, cpu->gpr[18], psx_mod_read_word(cpu->gpr[16] - 4), psx_mod_read_word(cpu->gpr[16]));
}

static void hayate_anim_lookup(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_anim_lookup(&s_hayate, cpu, address);
}

static void hayate_pose(struct CPUState* cpu, uint32_t address) {
    (void)ex2_side_pose(&s_hayate, cpu, address);
}

/* Fighter setup: more room for the main mesh's packets; the shadow boxes' table and packets move down with it. */
static void hayate_packet_room(struct CPUState* cpu, uint32_t address) {
    const int side = ex2_side_of(&s_hayate, cpu->gpr[20]);
    const int live = side < 0 ? 0 : hayate_pac_live((uint32_t)side);
    if (!live) return;
    cpu->gpr[address == HY_SITE_ROOM_B ? 19 : 2] += hayate_pacs[live - 1].packet_extra;
}

static void hayate_trousers(struct CPUState* cpu, uint32_t address) {
    (void)address;
    if (ex2_side_of(&s_hayate, cpu->gpr[17]) >= 0) cpu->gpr[3] = 0;
}

/* Hokuto's hair: one fighter object (type 0, entry 10 of the overlay table, 0x80049A28 on side 1), which also turns
 * her bones 19 to 21. Switched off before the loop (0x80167E34) reads it, like Ryu's cloth on Sagat's side. */
static void hayate_object(struct CPUState* cpu, uint32_t address) {
    const uint32_t slot = cpu->gpr[16];
    (void)address;
    if (slot - HY_OBJECTS >= 4 * HY_OBJECT_STEP || (slot - HY_OBJECTS) % HY_OBJECT_STEP || !psx_mod_read_byte(slot) ||
        psx_mod_read_byte(slot + 2))
        return;                                             /* not a slot, free, or not the hair (type 0) */
    if (ex2_side_of(&s_hayate, psx_mod_read_word(slot + 0x10)) < 0) return;
    psx_mod_write_byte(slot, 0);
    psx_mod_counter_add("hayate.hair_removed", 1);
}

void hayate_register(const char* id) {
    xc_site(id, HY_SITE_SKELETON, HY_WORD_SKELETON, hayate_skeleton);
    xc_site(id, HY_SITE_DRAW, HY_WORD_DRAW, hayate_draw);
    xc_site(id, HY_SITE_BONE, HY_WORD_BONE, hayate_bone_drawn);
    xc_site(id, HY_SITE_OBJECT, HY_WORD_OBJECT, hayate_object);
    xc_site(id, HY_SITE_ANIM_A, HY_WORD_ANIM, hayate_anim_lookup);
    xc_site(id, HY_SITE_ANIM_B, HY_WORD_ANIM, hayate_anim_lookup);
    xc_site(id, HY_SITE_POSE_1, HY_WORD_POSE_A3, hayate_pose);
    xc_site(id, HY_SITE_POSE_2, HY_WORD_POSE_A3, hayate_pose);
    xc_site(id, HY_SITE_POSE_3, HY_WORD_POSE_S1, hayate_pose);
    xc_site(id, HY_SITE_POSE_4, HY_WORD_POSE_S1, hayate_pose);
    xc_site(id, HY_SITE_ROOM_A, HY_WORD_ROOM_A, hayate_packet_room);
    xc_site(id, HY_SITE_ROOM_B, HY_WORD_ROOM_B, hayate_packet_room);
    xc_site(id, HY_SITE_ROOM_C, HY_WORD_ROOM_C, hayate_packet_room);
    xc_site(id, HY_SITE_TROUSERS, HY_WORD_TROUSERS, hayate_trousers);
    hayate_moves_register(id);
    hayate_voice_register(id);
}
