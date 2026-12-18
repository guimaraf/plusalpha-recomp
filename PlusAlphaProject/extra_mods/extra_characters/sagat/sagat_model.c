/* Sagat, part 1: the model (Select on Ryu, id 0x0C). Part of the Extra Characters plugin.
 *
 * First fighter imported from Street Fighter EX2 Plus (docs/IMPORTAR_LUTADOR_EX2.md).
 * Needs the player's own EX2 disc, the feature's optional verified resource
 * "ex2-disc"; without it Ryu offers no variant. Right after Ryu's PAC is read, the
 * side's PAC is replaced by one built from Ryu's (animations, boxes, effects) with
 * Sagat's mesh, texture and bone lengths (ex2/ex2_fighter.c); when the fighter is
 * set up, the skeleton pointer of that side is moved to Sagat's bone lengths. His
 * texture is the EX2's with the owner's repaint on top (sagat_texture.c). This
 * file also holds the joint skin, the draw hook, the removal of Ryu's cloth, the
 * animation bank lookup (ids redirected to Sagat's animations) and the pose
 * server. His moves are sagat_moves.c; his voices, sagat_voice.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "sagat.h"
#include "sagat_texture.h"

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define XC_BONE_PARTS    0x801B4368u /* alpha bone -> mesh part */
#define XC_SKELETONS     0x801B4230u /* alpha: 12 bytes per fighter (offsets, children, count) */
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
#define XC_BONES         0x1FCu      /* fighter + this: one 0xC0-byte record per bone */
#define XC_BONE_STEP     0xC0u
#define XC_BONE_MATRIX   0x08u       /* 3x3 s16 drawn this frame (camera included) */
#define XC_BONE_TRANS    0x1Cu       /* 3 x s32 */

Ex2Pac sagat_pacs[3];   /* Sagat's PAC per costume, built on first use */
uint8_t sagat_failed;
uint8_t sagat_side_live[2]; /* the side's PAC in RAM is Sagat's */
static uint8_t s_parent[32];     /* slot skeleton parents, 0xFF = root */
static uint32_t s_bones;

void sagat_reset(void) {
    memset(sagat_side_live, 0, sizeof(sagat_side_live));
    for (int c = 0; c < 3; ++c) ex2_pac_free(&sagat_pacs[c]);   /* the donor may have changed */
    sagat_failed = 0;
}

/* --- Sagat: fighter PAC and skeleton ------------------------------------- */

static int sagat_slot(Ex2Slot* slot) {
    memset(slot, 0, sizeof(*slot));
    slot->id = XC_RYU;
    if (!es_ryu_pac(&slot->pac, &slot->pac_size)) return 0;
    const uint32_t entry = XC_SKELETONS + 12 * XC_RYU;
    const uint32_t kids = psx_mod_read_word(entry + 4);
    slot->bones = psx_mod_read_byte(entry + 8);
    if (slot->bones < 19 || slot->bones > 23) return 0;
    memset(slot->parent, 0xFF, sizeof(slot->parent));
    for (uint32_t b = 0; b < slot->bones; ++b) {
        const uint32_t n = psx_mod_read_byte(kids + 8 * b);
        for (uint32_t k = 0; k < n && k < 7; ++k) {
            const uint32_t c = psx_mod_read_byte(kids + 8 * b + 1 + k);
            if (c < slot->bones) slot->parent[c] = (uint8_t)b;
        }
        slot->bone_part[b] = psx_mod_read_byte(XC_BONE_PARTS + b);
    }
    memcpy(s_parent, slot->parent, sizeof(s_parent));
    s_bones = slot->bones;
    return 1;
}

void sagat_apply_pac(uint32_t side) {
    const uint32_t costume = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 3);
    const uint32_t c = costume < 3 ? costume : 0;  /* the loader uses section 3 for anything but 1 and 2 */
    if (!sagat_pacs[c].data) {
        Ex2Disc disc;
        Ex2Slot slot;
        const char* why = "";
        if (!xc_ex2_disc(&disc) || !sagat_slot(&slot) ||
            !ex2_build_pac(&disc, XC_SAGAT_EX2_ID, c, &slot, &sagat_pacs[c], &why)) {
            sagat_failed = 1;                        /* Ryu stays; the variant is withdrawn */
            psx_mod_counter_add("sagat.build_failed", 1);
            return;
        }
        psx_mod_counter_add("sagat.built", 1);
        /* Own texture (tools/sagat_texture_recipe.py): repainted palettes and indices over the EX2 page, only when the
         * page and palettes just built are the expected original ones; otherwise Sagat keeps the EX2 texture. */
        psx_mod_counter_add(sagat_texture_apply(sagat_pacs[c].data, sagat_pacs[c].size, c) ? "sagat.texture_applied"
                                                                                        : "sagat.texture_guard_fail", 1);
    }
    if (!psx_mod_host_write_ram(es_pac_base[side], sagat_pacs[c].data, sagat_pacs[c].size)) {
        psx_mod_counter_add("sagat.write_failed", 1);
        return;
    }
    sagat_side_live[side] = 1;
    psx_mod_counter_add("sagat.pac_applied", 1);
}

/* Joint skin, every frame (the EX2 draws it from two bones; the alpha only
 * has rigid parts): before the body is drawn, each moving skin vertex is put
 * back in its part's bone space with the bone matrices of this draw. */
typedef struct XcMat { float m[3][4]; } XcMat;

static void xc_mul(const XcMat* a, const XcMat* b, XcMat* o) {
    XcMat r;
    for (int i = 0; i < 3; ++i) {
        for (int c = 0; c < 3; ++c) r.m[i][c] = a->m[i][0] * b->m[0][c] + a->m[i][1] * b->m[1][c] + a->m[i][2] * b->m[2][c];
        r.m[i][3] = a->m[i][0] * b->m[0][3] + a->m[i][1] * b->m[1][3] + a->m[i][2] * b->m[2][3] + a->m[i][3];
    }
    *o = r;
}

static int16_t xc_s16(float v) {
    const float r = v < 0 ? v - 0.5f : v + 0.5f;
    return (int16_t)(r < -32768.0f ? -32768 : r > 32767.0f ? 32767 : (int)r);
}


/* The draw (0x8010C1E0) loads, per bone record, a ready matrix: rotation
 * (3x3 s16, 4096 = 1) at +0x08 and translation (3 x s32) at +0x1C, camera
 * included. Using the very matrices drawn this frame keeps the skin exactly on
 * the parts; the camera cancels out in inverse(G_target) * G_src. */
static int xc_game_mat(uint32_t rec, XcMat* o) {
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c)
            o->m[r][c] = (int16_t)psx_mod_read_half(rec + XC_BONE_MATRIX + 2 * (3 * r + c)) / 4096.0f;
        o->m[r][3] = (float)(int32_t)psx_mod_read_word(rec + XC_BONE_TRANS + 4 * r);
    }
    return 1;
}

static int xc_general_inverse(const XcMat* a, XcMat* o) {
    const float (*m)[4] = a->m;
    const float c00 = m[1][1] * m[2][2] - m[1][2] * m[2][1];
    const float c01 = m[1][2] * m[2][0] - m[1][0] * m[2][2];
    const float c02 = m[1][0] * m[2][1] - m[1][1] * m[2][0];
    const float det = m[0][0] * c00 + m[0][1] * c01 + m[0][2] * c02;
    if (det > -1e-6f && det < 1e-6f) return 0;
    const float id = 1.0f / det;
    XcMat r;
    r.m[0][0] = c00 * id; r.m[0][1] = (m[0][2] * m[2][1] - m[0][1] * m[2][2]) * id; r.m[0][2] = (m[0][1] * m[1][2] - m[0][2] * m[1][1]) * id;
    r.m[1][0] = c01 * id; r.m[1][1] = (m[0][0] * m[2][2] - m[0][2] * m[2][0]) * id; r.m[1][2] = (m[0][2] * m[1][0] - m[0][0] * m[1][2]) * id;
    r.m[2][0] = c02 * id; r.m[2][1] = (m[0][1] * m[2][0] - m[0][0] * m[2][1]) * id; r.m[2][2] = (m[0][0] * m[1][1] - m[0][1] * m[1][0]) * id;
    for (int i = 0; i < 3; ++i) r.m[i][3] = -(r.m[i][0] * m[0][3] + r.m[i][1] * m[1][3] + r.m[i][2] * m[2][3]);
    *o = r;
    return 1;
}

/* The integer matrix the GTE loads for a bone: R (s16, 4096 = 1) and TR. */
typedef struct XcGte { int32_t r[3][3]; int32_t t[3]; } XcGte;

static void xc_game_gte(uint32_t rec, XcGte* o) {
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) o->r[r][c] = (int16_t)psx_mod_read_half(rec + XC_BONE_MATRIX + 2 * (3 * r + c));
        o->t[r] = (int32_t)psx_mod_read_word(rec + XC_BONE_TRANS + 4 * r);
    }
}

/* RTPS with sf = 1: IR = (TR * 0x1000 + R * V) >> 12. Equal IR1..3 give equal SX, SY and SZ. */
static void xc_rtps_ir(const XcGte* g, const int32_t v[3], int64_t ir[3]) {
    for (int r = 0; r < 3; ++r)
        ir[r] = ((int64_t)g->t[r] * 4096 + (int64_t)g->r[r][0] * v[0] + (int64_t)g->r[r][1] * v[1] +
                 (int64_t)g->r[r][2] * v[2]) >> 12;
}

/* A moving skin vertex is drawn with its part's matrix, the rigid vertex it joins with
 * its own bone's: rounding the exact position left them one unit apart in camera space
 * about half the time, a one-pixel crack along the seam. Among the integer points around
 * the exact position, take the one the GTE puts on the very IR of the rigid vertex
 * (screen x and y first, then depth). */
static int xc_seam_vertex(const XcGte* gt, const XcGte* gs, const float p[3], const float exact[3],
                          int16_t out[3]) {
    int32_t ps[3], base[3], q[3], best[3];
    int64_t want[3], got[3];
    for (int c = 0; c < 3; ++c) {
        ps[c] = (int32_t)lrintf(p[c]);
        base[c] = (int32_t)lrintf(exact[c]);
        best[c] = base[c];
    }
    xc_rtps_ir(gs, ps, want);
    xc_rtps_ir(gt, base, got);
    int64_t best_cost = got[0] == want[0] && got[1] == want[1] && got[2] == want[2] ? 0 : INT64_MAX;
    for (int reach = 1; reach <= 2 && best_cost; ++reach)
        for (int dx = -reach; dx <= reach && best_cost; ++dx)
            for (int dy = -reach; dy <= reach && best_cost; ++dy)
                for (int dz = -reach; dz <= reach && best_cost; ++dz) {
                    q[0] = base[0] + dx; q[1] = base[1] + dy; q[2] = base[2] + dz;
                    xc_rtps_ir(gt, q, got);
                    const int64_t ex = llabs(got[0] - want[0]), ey = llabs(got[1] - want[1]), ez = llabs(got[2] - want[2]);
                    const int64_t cost = (ex + ey) * 16 + ez * 4 + abs(dx) + abs(dy) + abs(dz);
                    if (ex + ey + ez == 0) { memcpy(best, q, sizeof(best)); best_cost = 0; break; }
                    if (cost < best_cost) { best_cost = cost; memcpy(best, q, sizeof(best)); }
                }
    for (int c = 0; c < 3; ++c) out[c] = (int16_t)(best[c] < -32768 ? -32768 : best[c] > 32767 ? 32767 : best[c]);
    return best_cost == 0;
}

static void sagat_skin(uint32_t side, uint32_t fighter) {
    const int live = sagat_pac_live(side);
    if (!live || s_bones < 19 || s_bones > 32) return;
    const Ex2Pac* pac = &sagat_pacs[live - 1];
    XcMat game[32], inv[32];
    XcGte gte[32];
    uint8_t ok[32];
    for (uint32_t b = 0; b < s_bones; ++b) {
        xc_game_mat(fighter + XC_BONES + XC_BONE_STEP * b, &game[b]);
        xc_game_gte(fighter + XC_BONES + XC_BONE_STEP * b, &gte[b]);
        ok[b] = (uint8_t)xc_general_inverse(&game[b], &inv[b]);
    }
    const uint32_t base = es_pac_base[side];
    uint32_t exact_hits = 0;
    for (uint32_t i = 0; i < pac->nskin; ++i) {
        const Ex2SkinVertex* v = &pac->skin[i];
        if (v->target >= s_bones || v->src >= s_bones || !ok[v->target]) continue;
        XcMat rel;
        xc_mul(&inv[v->target], &game[v->src], &rel);
        float n[3], len, exact[3];
        int16_t pos[3];
        for (int c = 0; c < 3; ++c) {
            const float* r = rel.m[c];
            n[c] = r[0] * v->n[0] + r[1] * v->n[1] + r[2] * v->n[2];
            exact[c] = r[0] * v->p[0] + r[1] * v->p[1] + r[2] * v->p[2] + r[3];
        }
        exact_hits += (uint32_t)xc_seam_vertex(&gte[v->target], &gte[v->src], v->p, exact, pos);
        for (int c = 0; c < 3; ++c) psx_mod_write_half(base + v->pos + 2 * c, (uint16_t)pos[c]);
        len = sqrtf(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);     /* fixed-point drift: keep 4096 = 1 */
        for (int c = 0; c < 3; ++c)
            psx_mod_write_half(base + v->norm + 2 * c, (uint16_t)xc_s16(len > 1.0f ? n[c] * 4096.0f / len : 0.0f));
    }
    psx_mod_counter_add("sagat.skin_frames", 1);
    psx_mod_counter_add("sagat.seam_vertices", pac->nskin);
    psx_mod_counter_add("sagat.seam_exact", exact_hits);
}

static void sagat_draw(struct CPUState* cpu, uint32_t address) {
    const uint32_t fighter = cpu->gpr[4];
    const uint32_t offset = fighter - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    (void)address;
    if (offset % ES_PLAYER_STEP || side >= 2 || !sagat_side_live[side] ||
        psx_mod_read_byte(fighter + 2) != XC_RYU)
        return;
    sagat_skin(side, fighter);
}

/* The PAC in RAM still is the one this plugin wrote (the first three section
 * offsets differ from every stock PAC, whose section 2 follows the mesh). */
int sagat_pac_live(uint32_t side) {
    for (int c = 0; c < 3; ++c) {
        const Ex2Pac* pac = &sagat_pacs[c];
        if (!pac->data) continue;
        int same = 1;
        for (uint32_t i = 0; i < 12 && same; i += 4) {
            uint32_t want;
            memcpy(&want, pac->data + i, 4);
            same = psx_mod_read_word(es_pac_base[side] + i) == want;
        }
        if (same) return (int)c + 1;
    }
    return 0;
}

/* Fighter setup (0x80163348) just loaded the bone offsets pointer for the
 * fighter id into fp; for a Sagat side it points at Sagat's bone lengths,
 * stored in the resident part of the side's PAC. */
static void sagat_skeleton(struct CPUState* cpu, uint32_t address) {
    const uint32_t offset = cpu->gpr[20] - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    (void)address;
    if (offset % ES_PLAYER_STEP || side >= 2 || !sagat_side_live[side] ||
        psx_mod_read_byte(cpu->gpr[20] + 2) != XC_RYU)
        return;
    const int live = sagat_pac_live(side);
    if (!live) {
        sagat_side_live[side] = 0;
        return;
    }
    cpu->gpr[30] = es_pac_base[side] + sagat_pacs[live - 1].skeleton;
    psx_mod_counter_add("sagat.skeleton_applied", 1);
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

/* --- animations: bank lookup and poses ------------------------------------ */

/* Section 0 (bank 3) address of a live Sagat PAC on `side`, or 0. */
static uint32_t sagat_bank(uint32_t side, const Ex2Pac** pac) {
    if (!sagat_side_live[side]) return 0;
    const int live = sagat_pac_live(side);
    if (!live || !sagat_pacs[live - 1].npose) return 0;
    uint32_t sec0;
    memcpy(&sec0, sagat_pacs[live - 1].data, 4);
    *pac = &sagat_pacs[live - 1];
    return es_pac_base[side] + sec0;
}

/* The animation switch resolved a bank (v1) and an index (v0 = index * 4)
 * from the id it just stored at +0x1D6. When the bank table is Sagat's, ids
 * of the common banks that Ryu's code uses and Sagat replaces (his own walk,
 * far punches and kicks, jump attacks) are served from another id; +0x1D6
 * keeps the id Ryu's code compares. A thrown opponent reads the thrower's
 * table, so this follows the table, not the fighter. */
static void sagat_anim_lookup(struct CPUState* cpu, uint32_t address) {
    const uint32_t table = cpu->gpr[address == XC_SITE_ANIM_A ? 18 : 20];
    const uint32_t id = psx_mod_read_half(cpu->gpr[16] + 0x1D6);
    for (uint32_t side = 0; side < 2; ++side) {
        const Ex2Pac* pac = NULL;
        const uint32_t bank = sagat_bank(side, &pac);
        if (!bank || psx_mod_read_word(table + 12) != bank) continue;
        for (uint32_t i = 0; i < pac->nredir; ++i) {
            if (pac->redir_from[i] != id) continue;
            const uint32_t to = pac->redir_to[i];
            cpu->gpr[3] = psx_mod_read_word(table + 4 * (to >> 8));
            cpu->gpr[2] = (to & 0xFFu) << 2;
            psx_mod_counter_add("sagat.anim_redirects", 1);
            return;
        }
        return;
    }
}

/* A pose is about to be read through a3 or s1. All four readers build that
 * pointer as table[bank byte of +0x1D6] + the pose word of the frame at
 * +0x1F8, so for an id served from another bank (a redirected common id) the
 * base is not Sagat's bank: the token is taken from the frame record itself,
 * when that record lies in a Sagat bank. His poses live here; the one asked
 * for is copied to the stage in his PAC and the reader pointed there. The
 * reader consumes it right away, so one stage per side does. */
static void sagat_pose(struct CPUState* cpu, uint32_t address) {
    const int reg = address == XC_SITE_POSE_1 || address == XC_SITE_POSE_2 ? 7 : 17;
    const uint32_t frame = psx_mod_read_word(cpu->gpr[16] + 0x1F8);
    for (uint32_t side = 0; side < 2; ++side) {
        const Ex2Pac* pac = NULL;
        const uint32_t bank = sagat_bank(side, &pac);
        if (!bank || frame < bank || frame >= es_pac_base[side] + pac->stage) continue;   /* records only */
        const uint32_t word = psx_mod_read_word(frame + 4);
        if ((word & 0xFFFF0000u) != EX2_POSE_TOKEN) continue;
        const uint32_t ix = word & 0xFFFFu;
        if (ix >= pac->npose) {
            psx_mod_counter_add("sagat.pose_missing", 1);
            return;
        }
        const uint32_t stage = es_pac_base[side] + pac->stage;
        psx_mod_host_write_ram(stage, pac->poses + pac->pose_off[ix], pac->pose_off[ix + 1] - pac->pose_off[ix]);
        cpu->gpr[reg] = stage;
        psx_mod_counter_add("sagat.poses_served", 1);
        return;
    }
}

void sagat_register(const char* id) {
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_SKELETON, XC_WORD_SKELETON, sagat_skeleton);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_DRAW, XC_WORD_DRAW, sagat_draw);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_OBJECT, XC_WORD_OBJECT, sagat_object);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_ANIM_A, XC_WORD_ANIM, sagat_anim_lookup);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_ANIM_B, XC_WORD_ANIM, sagat_anim_lookup);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_1, XC_WORD_POSE_A3, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_2, XC_WORD_POSE_A3, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_3, XC_WORD_POSE_S1, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_4, XC_WORD_POSE_S1, sagat_pose);
    sagat_voice_register(id);
    sagat_moves_register(id);
}
