/* Shared runtime of the imported EX2 fighters; see ex2_side.h. The format decisions are in ex2_fighter.c and
 * docs/IMPORTAR_LUTADOR_EX2.md. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "../extra_characters.h"
#include "ex2_side.h"

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define XC_BONE_PARTS    0x801B4368u /* alpha bone -> mesh part */
#define XC_PART_COUNTS   0x801B3510u /* alpha: parts of the main mesh per fighter */
#define XC_SKELETONS     0x801B4230u /* alpha: 12 bytes per fighter (offsets, children, count) */
#define XC_SITE_ANIM_A   0x8011562Cu /* addu v0,v0,v1 in the animation switch (0x80115574): v0 = index * 4, */
                                     /* v1 = bank; s0 = fighter, bank table in s2 (A) or s4 (B, 0x80115870) */
#define XC_SITE_POSE_1   0x80115A5Cu /* pose pointer in a3 here and at 0x80115BD8, in s1 at the other two readers */
#define XC_SITE_POSE_2   0x80115BD8u
#define XC_BONES         0x1FCu      /* fighter + this: one 0xC0-byte record per bone */
#define XC_BONE_STEP     0xC0u
#define XC_BONE_MATRIX   0x08u       /* 3x3 s16 drawn this frame (camera included) */
#define XC_BONE_TRANS    0x1Cu       /* 3 x s32 */

static uint32_t side_index(uint32_t fighter) {
    const uint32_t offset = fighter - ES_PLAYER;
    return offset % ES_PLAYER_STEP ? 2u : offset / ES_PLAYER_STEP;
}

int ex2_side_of(const Ex2Side* s, uint32_t fighter) {
    const uint32_t side = side_index(fighter);
    if (side >= 2 || !s->live[side] || psx_mod_read_byte(fighter + 2) != s->slot_id) return -1;
    return (int)side;
}

void ex2_side_reset(Ex2Side* s) {
    s->live[0] = s->live[1] = 0;
    for (int c = 0; c < 3; ++c) ex2_pac_free(&s->pacs[c]);      /* the donor may have changed */
    *s->failed = 0;
}

/* --- fighter PAC and skeleton --------------------------------------------- */

static int side_slot(Ex2Side* s, Ex2Slot* slot) {
    memset(slot, 0, sizeof(*slot));
    slot->id = s->slot_id;
    if (!s->slot_pac(&slot->pac, &slot->pac_size)) return 0;
    const uint32_t entry = XC_SKELETONS + 12 * s->slot_id;
    const uint32_t kids = psx_mod_read_word(entry + 4);
    slot->bones = psx_mod_read_byte(entry + 8);
    slot->parts = psx_mod_read_byte(XC_PART_COUNTS + s->slot_id);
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
    s->bones = slot->bones;
    return 1;
}

void ex2_side_apply_pac(Ex2Side* s, uint32_t side) {
    const uint32_t costume = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 3);
    const uint32_t c = costume < 3 ? costume : 0;  /* the loader uses section 3 for anything but 1 and 2 */
    if (!s->pacs[c].data) {
        Ex2Disc disc;
        Ex2Slot slot;
        const char* why = "";
        if (!xc_ex2_disc(&disc) || !side_slot(s, &slot) ||
            !ex2_build_pac(&disc, s->ex2_id, c, &slot, &s->pacs[c], &why)) {
            *s->failed = 1;                          /* the slot's fighter stays; the variant is withdrawn */
            psx_mod_counter_add(s->count.build_failed, 1);
            return;
        }
        psx_mod_counter_add(s->count.built, 1);
        if (s->finish) s->finish(&s->pacs[c], c);
    }
    if (!psx_mod_host_write_ram(es_pac_base[side], s->pacs[c].data, s->pacs[c].size)) {
        psx_mod_counter_add(s->count.write_failed, 1);
        return;
    }
    s->live[side] = 1;
    psx_mod_counter_add(s->count.pac_applied, 1);
}

/* The PAC in RAM still is the one this plugin wrote (the first three section
 * offsets differ from every stock PAC, whose section 2 follows the mesh). */
int ex2_side_pac_live(const Ex2Side* s, uint32_t side) {
    for (int c = 0; c < 3; ++c) {
        const Ex2Pac* pac = &s->pacs[c];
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

void ex2_side_sync(Ex2Side* s, uint32_t side) {
    s->live[side] = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == s->slot_id && ex2_side_pac_live(s, side);
}

/* Fighter setup (0x80163348) just loaded the bone offsets pointer for the
 * fighter id into fp; for his side it points at his bone lengths,
 * stored in the resident part of the side's PAC. A fighter with extra bones of his own
 * (weapons) also brings his children table: the pointer to it is already on the
 * stack (sw t2,0x18(sp) at 0x80163DD8) and is read back at 0x80164310. */
int ex2_side_skeleton(Ex2Side* s, struct CPUState* cpu) {
    const int side = ex2_side_of(s, cpu->gpr[20]);
    if (side < 0) return 0;
    const int live = ex2_side_pac_live(s, (uint32_t)side);
    if (!live) {
        s->live[side] = 0;
        return 0;
    }
    const Ex2Pac* pac = &s->pacs[live - 1];
    cpu->gpr[30] = es_pac_base[side] + pac->skeleton;
    if (pac->tree) psx_mod_write_word(cpu->gpr[29] + 0x18, es_pac_base[side] + pac->tree);
    psx_mod_counter_add(s->count.skeleton_applied, 1);
    return 1;
}

/* --- joint skin ------------------------------------------------------------ */

/* Joint skin, every frame (the EX2 draws it from two bones; the alpha only
 * has rigid parts): before the body is drawn, each moving skin vertex is put
 * back in its part's bone space with the bone matrices of this draw. */
void ex2_mat_mul(const Ex2Mat* a, const Ex2Mat* b, Ex2Mat* o) {
    Ex2Mat r;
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
static int xc_game_mat(uint32_t rec, Ex2Mat* o) {
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c)
            o->m[r][c] = (int16_t)psx_mod_read_half(rec + XC_BONE_MATRIX + 2 * (3 * r + c)) / 4096.0f;
        o->m[r][3] = (float)(int32_t)psx_mod_read_word(rec + XC_BONE_TRANS + 4 * r);
    }
    return 1;
}

int ex2_mat_inverse(const Ex2Mat* a, Ex2Mat* o) {
    const float (*m)[4] = a->m;
    const float c00 = m[1][1] * m[2][2] - m[1][2] * m[2][1];
    const float c01 = m[1][2] * m[2][0] - m[1][0] * m[2][2];
    const float c02 = m[1][0] * m[2][1] - m[1][1] * m[2][0];
    const float det = m[0][0] * c00 + m[0][1] * c01 + m[0][2] * c02;
    if (det > -1e-6f && det < 1e-6f) return 0;
    const float id = 1.0f / det;
    Ex2Mat r;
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

/* The GTE matrix of a frame the game does not have (Ex2Side.links). */
static void side_gte_of(const Ex2Mat* m, XcGte* o) {
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) o->r[r][c] = xc_s16(m->m[r][c] * 4096.0f);
        o->t[r] = (int32_t)lrintf(m->m[r][3]);
    }
}

static void side_skin(Ex2Side* s, uint32_t side, uint32_t fighter) {
    const int live = ex2_side_pac_live(s, side);
    if (!live || s->bones < 19 || s->bones > EX2_LINK_FIRST) return;
    const Ex2Pac* pac = &s->pacs[live - 1];
    Ex2Mat game[32], inv[32];
    XcGte gte[32];
    uint8_t ok[32];
    memset(ok, 0, sizeof(ok));
    for (uint32_t b = 0; b < s->bones; ++b) {
        xc_game_mat(fighter + XC_BONES + XC_BONE_STEP * b, &game[b]);
        xc_game_gte(fighter + XC_BONES + XC_BONE_STEP * b, &gte[b]);
        ok[b] = (uint8_t)ex2_mat_inverse(&game[b], &inv[b]);
    }
    if (s->links) {
        s->links(side, fighter, game, &game[EX2_LINK_FIRST]);
        for (uint32_t b = EX2_LINK_FIRST; b < EX2_LINK_FIRST + s->nlinks; ++b) side_gte_of(&game[b], &gte[b]);
    }
    const uint32_t base = es_pac_base[side];
    uint32_t exact_hits = 0;
    for (uint32_t i = 0; i < pac->nskin; ++i) {
        const Ex2SkinVertex* v = &pac->skin[i];
        if (v->target >= s->bones || !ok[v->target]) continue;
        if (v->src >= s->bones && (!s->links || v->src < EX2_LINK_FIRST || v->src >= EX2_LINK_FIRST + s->nlinks)) continue;
        Ex2Mat rel;
        ex2_mat_mul(&inv[v->target], &game[v->src], &rel);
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
    psx_mod_counter_add(s->count.skin_frames, 1);
    psx_mod_counter_add(s->count.seam_vertices, pac->nskin);
    psx_mod_counter_add(s->count.seam_exact, exact_hits);
}

int ex2_side_draw(Ex2Side* s, struct CPUState* cpu) {
    const int side = ex2_side_of(s, cpu->gpr[4]);
    if (side < 0) return 0;
    side_skin(s, (uint32_t)side, cpu->gpr[4]);
    return 1;
}

/* --- animations: bank lookup and poses ------------------------------------ */

/* Section 0 (bank 3) address of his live PAC on `side`, or 0. */
static uint32_t side_bank(const Ex2Side* s, uint32_t side, const Ex2Pac** pac) {
    if (!s->live[side]) return 0;
    const int live = ex2_side_pac_live(s, side);
    if (!live || !s->pacs[live - 1].npose) return 0;
    uint32_t sec0;
    memcpy(&sec0, s->pacs[live - 1].data, 4);
    *pac = &s->pacs[live - 1];
    return es_pac_base[side] + sec0;
}

/* The animation switch resolved a bank (v1) and an index (v0 = index * 4)
 * from the id it just stored at +0x1D6. When the bank table is his, ids
 * of the common banks that the slot's code uses and he replaces (Sagat: his own walk,
 * far punches and kicks, jump attacks) are served from another id; +0x1D6
 * keeps the id the slot's code compares. A thrown opponent reads the thrower's
 * table, so this follows the table, not the fighter. */
int ex2_side_anim_lookup(Ex2Side* s, struct CPUState* cpu, uint32_t address) {
    const uint32_t table = cpu->gpr[address == XC_SITE_ANIM_A ? 18 : 20];
    const uint32_t id = psx_mod_read_half(cpu->gpr[16] + 0x1D6);
    for (uint32_t side = 0; side < 2; ++side) {
        const Ex2Pac* pac = NULL;
        const uint32_t bank = side_bank(s, side, &pac);
        if (!bank || psx_mod_read_word(table + 12) != bank) continue;
        for (uint32_t i = 0; i < pac->nredir; ++i) {
            if (pac->redir_from[i] != id) continue;
            const uint32_t to = pac->redir_to[i];
            cpu->gpr[3] = psx_mod_read_word(table + 4 * (to >> 8));
            cpu->gpr[2] = (to & 0xFFu) << 2;
            psx_mod_counter_add(s->count.anim_redirects, 1);
            return 1;
        }
        return 1;
    }
    return 0;
}

/* A pose is about to be read through a3 or s1. All four readers build that
 * pointer as table[bank byte of +0x1D6] + the pose word of the frame at
 * +0x1F8, so for an id served from another bank (a redirected common id) the
 * base is not his bank: the token is taken from the frame record itself,
 * when that record lies in his bank. His poses live here; the one asked
 * for is copied to the stage in his PAC and the reader pointed there. The
 * reader consumes it right away, so one stage per side does. */
int ex2_side_pose(Ex2Side* s, struct CPUState* cpu, uint32_t address) {
    const int reg = address == XC_SITE_POSE_1 || address == XC_SITE_POSE_2 ? 7 : 17;
    const uint32_t frame = psx_mod_read_word(cpu->gpr[16] + 0x1F8);
    for (uint32_t side = 0; side < 2; ++side) {
        const Ex2Pac* pac = NULL;
        const uint32_t bank = side_bank(s, side, &pac);
        if (!bank || frame < bank || frame >= es_pac_base[side] + pac->stage) continue;   /* records only */
        const uint32_t word = psx_mod_read_word(frame + 4);
        if ((word & 0xFFFF0000u) != EX2_POSE_TOKEN) continue;
        const uint32_t ix = word & 0xFFFFu;
        if (ix >= pac->npose) {
            psx_mod_counter_add(s->count.pose_missing, 1);
            return 1;
        }
        const uint32_t stage = es_pac_base[side] + pac->stage;
        psx_mod_host_write_ram(stage, pac->poses + pac->pose_off[ix], pac->pose_off[ix + 1] - pac->pose_off[ix]);
        cpu->gpr[reg] = stage;
        psx_mod_counter_add(s->count.poses_served, 1);
        return 1;
    }
    return 0;
}

/* The game's own voice function (0x80168844): the volume in steps of 16 times the level of the options; then the library's
 * program and tone volumes and its square law. */
int ex2_private_play(unsigned slot, uint32_t bank, const Ex2Sample* sample) {
    const uint32_t steps = ((uint32_t)(sample->volume & 0x7Fu) >> 4) * (psx_mod_read_byte(0x801D78F3u) & 0xFu);
    uint32_t level = steps * 0x3FFFu / 127u * sample->tone_volume / 127u;
    level = level * level / 0x3FFFu;
    const uint16_t start = (uint16_t)(sample->offset >> 3);
    const uint16_t regs[8] = {(uint16_t)level, (uint16_t)level, sample->pitch, start, sample->adsr_lo, sample->adsr_hi, 0, start};
    return psx_mod_spu_private_voice_play(slot, bank, regs, 0);
}
