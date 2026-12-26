/* Blanka, part 4: effects drawn by the plugin. Picture only: nothing in the game reads any of this.
 *
 * Sources in the EX2:
 *  - bolts  : EXE object 0x3D (0x80187B64 init, 0x80187158 step, 0x801878B0 draw), created by 0x80187008(f, life) and
 *             0x80187064(f, life, spread): 4 polylines of 4 segments that jump to random limbs + up to 3 branches,
 *             each segment 3 LINE_G2 (core and two 1 px offsets), additive; colors 0x801D471C.
 *  - halo   : overlay object 0x74 (0x80032EBC): 16 additive triangles around bone 2 (Super Electricity).
 *  - streaks: overlay object 0x75 (0x8003376C): 12 random walks of 6 short lines around bone 2 (Super Electricity).
 *  - waves  : effect 0x1B (0x8015EF64/0x8015F0B4), the same as Hayate's, left by the Ground Shave.
 *  - shock  : reaction code 0x801AF068: attacker 0x10 and record flags & 0x400 -> bolts on the victim for 120 frames.
 *
 * Elsewhere: the light (0x8019B7B4 = alpha 0x80150470), the super flash and the sounds are in his translated moves; the
 * hit boxes of the Super Electricity in blanka_model.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "gpu.h"                     /* gpu_vram_peek */
#include "blanka.h"
#include "../ex2/ex2_texture.h"
#include "blanka_moves_recipe.h"

#include <math.h>
#include <stdint.h>
#include <string.h>

#define BE_POS_X        0x10u
#define BE_POS_Z        0x18u
#define BE_ANGLE        0x4Au
#define BE_OPPONENT     0x68u
#define BE_ATTACKER     0x6Cu
#define BE_FLAGS        0x70u
#define BE_RECORD       0x72u
#define BE_FRAME        0x1DAu
#define BE_BONES        0x1FCu       /* + 0xC0 * bone; matrix +0x48, translation +0x5C */
#define BE_STEP         0x05u        /* step inside the routine */
#define BE_COUNT_LOOPS  0x13A0u      /* EX2 +0x1638: anim loops of the Electricity */
#define BE_COUNT_SHAVE2 0x139Cu      /* EX2 +0x1634: waves of the Shave in step 2 */
#define BE_COUNT_SHAVE3 0x13B0u      /* EX2 +0x1648: in step 3 */
#define BE_COUNT_BITES  0x13ACu      /* EX2 +0x1644 */
#define BE_MODE         0x1512u
#define BE_STATE        0x1517u
#define BE_SPECIAL      0x13u
#define BE_THROW        0x19u        /* mode of a throw; the Jungle Beat's is number 2 */
#define BE_TH_JUNGLE    2u
#define BE_ST_ELECTRIC  2u
#define BE_ST_SHAVE     5u
#define BE_ST_SUPER     14u
#define BE_PAUSED       0x801C2E22u
#define BE_CAMERA       0x801D19B4u
#define BE_BUFFER       0x801D7974u
#define BE_OT           0x801D78F8u
#define BE_OT_BASE      0x7Cu
#define BE_OT_FIRST     0x31u
#define BE_OT_COUNT     0x3CFu
#define BE_RECORDS      0x801D1FC8u  /* [side] -> hit record table */
#define BE_REACT_SITE   0x8015F63Cu  /* alpha twin of EX2 0x801AEE08: the victim's reaction starts */
#define BE_REACT_WORD   0x27BDFFE0u
#define BE_FRONT        (-15)        /* 120 units in front of the body (EX2 0x80187310: z / 4 - 30; here a slot is 8 units) */
#define BE_RTPT         0x4A280030u
/* The shocked victim (EX2 +0x17FE): unlit body (0x80133EF8), palette swapped 2 frames in 4 with its inverted gray
 * (0x801BB768, rows 0x1F0/0x1FE built at 0x801BAF6C). */
#define BE_LIGHT_SITE   0x8010C2A4u  /* body draw, right after the CTC2 of the light colors and back color; s1 = fighter */
#define BE_LIGHT_WORD   0x3C02801Du
#define BE_BODY_OT      0x80u        /* body packets: OT + 0x80 + 4 * (0 .. 0x3FF) */
#define BE_SFX          0x801690D4u  /* (fighter, index) */
#define BE_SHOCK_SFX    0x0Cu        /* closest of the alpha to EX2 sound 0x17: judged by spectrum only, hear it */
#define BE_CLUT_Y       480u         /* side 1's palette row; side 2 = +2 */
#define BE_CLUT_WORDS   128u         /* 256 colors */
#define BE_UP_WORDS     (1u + 4u + BE_CLUT_WORDS)            /* tag, flush, A0, xy, wh, data */
#define BE_UP_BYTES     (4u * BE_UP_WORDS)
#define BE_SHOCK_BYTES  (4u * BE_UP_BYTES)                   /* {invert, restore} x buffer, on Blanka's side */
_Static_assert(BE_SHOCK_BYTES <= BM_SHOCK_BYTES, "palette packets");
#define BE_SHOCK_MAX    180u         /* safety cap, frames */
enum { BE_SHOCK_OFF, BE_SHOCK_HIT, BE_SHOCK_BITE };
/* The shock face: KAO +0x8000, strip of 2 cells of 64 x 64 (EX2 0x801AB560 copies cell k to the top left of his page).
 * Cell 0 is the face of the page. Here it comes from the page of his PAC, with the owner's repaint, and cell 1 is that same
 * painted face where the two are equal in the EX2, and the EX2's texel in the new palette in the rest (the eyes). */
#define BE_FACE_SCRATCH 0x80020800u  /* borrowed and put back, as fighter_names does */
#define BE_FACE_BYTES   2048u
#define BE_FACE_X(side) (512u + 128u * (side))   /* the bodies' pages: 8 and 10; page 9 is the hit sparks' */

#define BE_BOLTS        7u           /* 4 main + 3 branches */
#define BE_NODES        5u
#define BE_STREAKS      12u
#define BE_LINKS        6u
#define BE_HALO         16u
#define BE_WAVES        8u
#define BE_HALO_GAIN    2            /* the EX2 modulates one texel; assumed near white. Check on screen. */

/* --- packet memory, per side, two drawing buffers ------------------------- */
#define BE_LINE_BYTES   20u                                  /* LINE_G2 */
#define BE_TPAGE_BYTES  8u                                   /* DR_MODE: additive */
#define BE_BOLT_BYTES   (BE_BOLTS * (BE_NODES - 1u) * 3u * BE_LINE_BYTES + BE_TPAGE_BYTES)     /* 1688 */
#define BE_STREAK_BYTES (BE_STREAKS * BE_LINKS * BE_LINE_BYTES + BE_TPAGE_BYTES)               /* 1448 */
#define BE_HALO_BYTES   (BE_HALO * 32u)                      /* draw mode + POLY_G3 */
#define BE_WAVE_BYTES   (BE_WAVES * 2u * 32u)                /* 2 POLY_FT3 each */
/* BM_WAVES_AREA: C. Jack's special moves, which the translated ones do not reach nor fill (blanka_moves_recipe.py). */
#define BE_AT_BOLTS     0u
#define BE_AT_HALO      (4u * BE_BOLT_BYTES)
#define BE_AT_WAVES     (BE_AT_HALO + 2u * BE_HALO_BYTES)
#define BE_AT_STREAKS   (BE_AT_WAVES + 2u * BE_WAVE_BYTES)
#define BE_BYTES        (BE_AT_STREAKS + 2u * BE_STREAK_BYTES)
_Static_assert(BE_BYTES <= BM_WAVES_BYTES, "packet area");

#define BE_WAVE_TPAGE   0x2Du                                /* as Hayate: (832, 0), 4 bpp, additive */
#define BE_WAVE_CLUT(s) ((0x1F0u << 6) | ((s) ? 0x12u : 0x11u))   /* NOT verified for C. Jack's sheet */
#define BE_WAVE_V(s)    ((s) ? 0x80u : 0u)
#define BE_SHEET_STRIDE 256u

typedef struct Bolts {
    int32_t life;                    /* 0 = free */
    int32_t spread;                  /* 0: walk of +-48; else +-spread */
    uint32_t branches;
    int16_t p[BE_BOLTS][BE_NODES][3];
} Bolts;

typedef struct Streak {
    uint8_t dead;
    uint32_t count;                  /* nodes pushed */
    int16_t p[BE_LINKS][2][3];       /* ring: P, Q */
} Streak;

typedef struct Wave {
    uint8_t phase;
    int32_t timer, goal, height, width, x, z, angle;
} Wave;

typedef struct Shock {
    uint8_t kind, captured, inverted, vside;
    uint32_t victim, mode, left, clock;                      /* mode: the victim's, 0x100 = not read yet */
} Shock;

typedef struct Side {
    uint8_t face;                                            /* face in VRAM: 2 * costume + cell; 0xFF = unknown */
    Shock shock;
    uint32_t fighter, frame, rng;
    uint8_t drawn, prev_step, prev_state;
    uint32_t prev_loops, prev_bites, wave_next, wave_clock;
    uint32_t prev_frame;
    uint8_t bite_done, aura_started;
    Bolts self, victim;
    int32_t halo_life, halo_radius, halo_fade, streak_life;     /* halo_life 0 = off */
    Streak streak[BE_STREAKS];
    Wave wave[BE_WAVES];
} Side;

static Side s_side[2];
static uint8_t s_face[3][2][BE_FACE_BYTES];
static uint8_t s_face_ready[3];

void blanka_effects_clear(uint32_t side) {
    memset(&s_side[side], 0, sizeof(s_side[side]));
    s_side[side].rng = 0x9E3779B9u + side;
    s_side[side].face = 0xFFu;
}

static uint32_t be_rand(Side* s) {                      /* own generator: the game's is not touched */
    uint32_t x = s->rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    s->rng = x ? x : 1u;
    return (x >> 8) & 0x7FFFu;
}

static int32_t be_jitter(Side* s, int32_t half) { return (int32_t)(be_rand(s) % (uint32_t)(2 * half)) - half; }

static uint32_t be_rd32(const uint8_t* p) { uint32_t v; memcpy(&v, p, 4); return v; }
static uint32_t be_rd16(const uint8_t* p) { uint16_t v; memcpy(&v, p, 2); return v; }

/* The wave's picture and palette into C. Jack's effect sheet (PAC section 4: 64 x 128 halfwords, 2 palettes). */
void blanka_effects_texture(Ex2Pac* pac) {
    Ex2Disc disc;
    const uint8_t *sheet, *pal;
    uint32_t sheet_size, pal_size;
    const uint32_t sec = be_rd32(pac->data + 16), end = be_rd32(pac->data + 20);
    if (!xc_ex2_disc(&disc) || !ex2_find_file(&disc, "MOG16/GEF2.D", &sheet, &sheet_size) ||
        !ex2_find_file(&disc, "MOG16/GAME.PAL", &pal, &pal_size) || sheet_size < 0x10000u ||
        pal_size < 9u * 512u || end > pac->size || sec + 64 > end) {
        psx_mod_counter_add("blanka.waves_no_texture", 1);
        return;
    }
    uint8_t* tim = pac->data + sec;
    const uint32_t clut = be_rd32(tim + 8), img = 8 + clut;
    if (be_rd32(tim) != 0x10 || be_rd32(tim + 4) != 8 || clut != 12 + 2 * 32 || sec + img + 12 > end ||
        be_rd16(tim + img + 8) != 64 || be_rd16(tim + img + 10) < 16 || sec + img + 12 + 16 * 128 > end) {
        psx_mod_counter_add("blanka.waves_no_texture", 1);
        return;
    }
    memcpy(tim + 20, pal + 8 * 512, 32);                                        /* GAME.PAL row 8 */
    for (uint32_t row = 0; row < 16; ++row)                                     /* cell (48, 32) */
        memcpy(tim + img + 12 + row * 128, sheet + (32 + row) * BE_SHEET_STRIDE + 24, 8);
}

/* --- world ---------------------------------------------------------------- */

static void be_bone(uint32_t fighter, uint32_t bone, int16_t out[3]) {
    const uint32_t rec = fighter + BE_BONES + 0xC0u * bone;
    for (int r = 0; r < 3; ++r) out[r] = (int16_t)psx_mod_read_word(rec + 0x5Cu + 4u * (uint32_t)r);
}

/* a point given in the space of bone 2 */
static void be_chest(uint32_t fighter, int32_t lx, int16_t out[3]) {
    const uint32_t rec = fighter + BE_BONES + 0xC0u * 2u;
    be_bone(fighter, 2, out);
    for (int r = 0; r < 3; ++r)
        out[r] = (int16_t)(out[r] + (((int16_t)psx_mod_read_half(rec + 0x48u + 6u * (uint32_t)r) * lx) >> 12));
}

static uint32_t be_limb(Side* s) {
    static const uint8_t limb[9] = {3, 6, 7, 10, 11, 14, 15, 17, 18};      /* 0x801D46F8 */
    return limb[be_rand(s) % 9u];
}

/* --- bolts ---------------------------------------------------------------- */

static void be_bolt_to_limb(Side* s, Bolts* b, uint32_t i, uint32_t fighter) {
    be_bone(fighter, be_limb(s), b->p[i][0]);
    for (uint32_t n = 1; n < BE_NODES; ++n) memcpy(b->p[i][n], b->p[i][0], sizeof(b->p[i][0]));
}

static void be_bolts_start(Side* s, Bolts* b, uint32_t fighter, int32_t life, int32_t spread) {
    b->life = life;
    b->spread = spread;
    b->branches = 0;
    for (uint32_t i = 0; i < 4; ++i) be_bolt_to_limb(s, b, i, fighter);
}

static void be_bolts_step(Side* s, Bolts* b, uint32_t fighter) {
    if (b->life <= 0 || --b->life == 0) return;
    uint32_t spawn = 0;
    if (!(b->life & 7)) { b->branches = 0; spawn = 3; }
    for (uint32_t i = 0; i < 4; ++i) {
        memmove(b->p[i][1], b->p[i][0], (BE_NODES - 1) * sizeof(b->p[i][0]));
        const int32_t half = b->spread ? b->spread : 48;
        for (int k = 0; k < 3; ++k) b->p[i][0][k] = (int16_t)(b->p[i][0][k] + be_jitter(s, half));
        if (b->p[i][0][1] > 0) b->p[i][0][1] = 0;
        if (!(b->life & 15)) be_bolt_to_limb(s, b, i, fighter);
        if (spawn && b->branches < 3) {
            const uint32_t j = 4 + b->branches++;
            for (uint32_t n = 0; n < BE_NODES; ++n) memcpy(b->p[j][n], b->p[i][1], sizeof(b->p[j][n]));
            --spawn;
        }
    }
    for (uint32_t j = 4; j < 4 + b->branches; ++j) {
        memmove(b->p[j][1], b->p[j][0], (BE_NODES - 1) * sizeof(b->p[j][0]));
        for (int k = 0; k < 3; ++k) b->p[j][0][k] = (int16_t)(b->p[j][0][k] + be_jitter(s, 24));
        if (b->p[j][0][1] > 0) b->p[j][0][1] = 0;
    }
}

/* --- aura of the Super Electricity ---------------------------------------- */

static void be_random_dir(Side* s, int32_t length, int32_t out[3]) {
    const float a = (float)(be_rand(s) & 0xFFFu) * 6.28318530718f / 4096.0f;
    const float b = (float)(be_rand(s) & 0xFFFu) * 6.28318530718f / 4096.0f;
    out[0] = (int32_t)(cosf(a) * sinf(b) * (float)length);
    out[1] = (int32_t)(sinf(a) * sinf(b) * (float)length);
    out[2] = (int32_t)(cosf(b) * (float)length);
}

static void be_streak_step(Side* s, Streak* t, const int16_t centre[3], int stop) {
    int16_t node[2][3];
    int32_t d[3];
    if (t->dead) return;
    if (t->count >= BE_LINKS && !(be_rand(s) & 7)) {
        if (stop) { t->dead = 1; return; }
        t->count = 0;
    }
    if (!t->count) {
        be_random_dir(s, be_jitter(s, 700), d);
        for (int k = 0; k < 3; ++k) node[0][k] = (int16_t)(centre[k] + d[k]);
    } else {
        const int16_t (*last)[3] = (const int16_t (*)[3])t->p[(t->count - 1) % BE_LINKS];
        for (int k = 0; k < 3; ++k) node[0][k] = (int16_t)(last[0][k] + (((last[1][k] - last[0][k]) * 90) >> 7));
    }
    be_random_dir(s, 40 + (int32_t)(be_rand(s) % 80u), d);
    for (int k = 0; k < 3; ++k) node[1][k] = (int16_t)(node[0][k] + d[k]);
    memcpy(t->p[t->count % BE_LINKS], node, sizeof(node));
    ++t->count;
}

static void be_aura_start(Side* s) {
    s->halo_life = 100;
    s->halo_radius = 0;
    s->halo_fade = 0;
    s->streak_life = 90;
    memset(s->streak, 0, sizeof(s->streak));
}

static void be_aura_step(Side* s, uint32_t fighter, int special) {
    if (!special) s->halo_life = 0;
    if (s->halo_life > 0) {
        --s->halo_life;
        if (s->halo_life >= 12) {
            if (s->halo_radius < 0x200) s->halo_radius += 0x80;
            else s->halo_radius = 0x1F8 + (int32_t)(be_rand(s) & 15);
        } else {
            s->halo_fade += 0x800;
            s->halo_radius += 0x40;
        }
    }
    if (s->streak_life > 0) {
        int16_t centre[3];
        int alive = 0;
        be_chest(fighter, 30, centre);                                  /* 0x801D43F4[0x10] = (30, 0, 0) */
        if (--s->streak_life == 0) return;
        for (uint32_t i = 0; i < BE_STREAKS; ++i) {
            be_streak_step(s, &s->streak[i], centre, !special || s->streak_life < 12);
            alive |= !s->streak[i].dead;
        }
        if (!alive) s->streak_life = 0;
    }
}

/* --- waves (as Hayate's) -------------------------------------------------- */

static void be_wave_step(Wave* w) {
    if (w->phase == 1) {
        w->height += ((w->goal << 16) - w->height) >> 2;
        if (--w->timer == 0) { w->timer = 20; w->phase = 2; }
    } else if (w->phase == 2) {
        w->height += (0x10000 - w->height) >> 2;
        w->width += -w->width >> 3;
        if (--w->timer == 0) w->phase = 0;
    }
}

static void be_wave_spawn(Side* s, uint32_t fighter, uint32_t n) {
    Wave* w = &s->wave[s->wave_next++ % BE_WAVES];
    const int32_t angle = (int16_t)psx_mod_read_half(fighter + BE_ANGLE);
    const float turn = (float)angle * 6.28318530718f / 4096.0f;
    w->x = ((int32_t)psx_mod_read_word(fighter + BE_POS_X) >> 16) - (int32_t)(sinf(turn) * 64.0f);
    w->z = ((int32_t)psx_mod_read_word(fighter + BE_POS_Z) >> 16) - (int32_t)(cosf(turn) * 64.0f);
    w->angle = angle;
    w->goal = 0xC8 + 4 * (int32_t)n;
    w->height = 0x5C << 16;
    w->width = 100;
    w->timer = 10;
    w->phase = 1;
}

/* --- the victim's color and his face -------------------------------------- */

/* EX2 0x801BAF7C: 31 - (3r + 6g + b) / 10, low two bits set. EX2 also turns 0x0000 into white; kept transparent. */
static uint16_t be_inverted(uint16_t c) {
    const uint32_t r = c & 31u, g = (c >> 5) & 31u, b = (c >> 10) & 31u;
    const uint32_t v = (31u - (3u * r + 6u * g + b) / 10u) | 3u;
    return c ? (uint16_t)(v | (v << 5) | (v << 10)) : 0;
}

static uint32_t be_up_node(uint32_t side, uint32_t restore, uint32_t buffer) {
    return BM_SHOCK_AREA + (es_ovl_base[side] - es_ovl_base[0]) + (2u * restore + buffer) * BE_UP_BYTES;
}

/* The row as it is now (the GPU is done with the last frame) into the four upload packets. */
static void be_capture(uint32_t side, uint32_t vside) {
    const int y = (int)(BE_CLUT_Y + 2u * vside);
    for (uint32_t i = 0; i < BE_CLUT_WORDS; ++i) {
        const uint16_t a = gpu_vram_peek((int)(2u * i), y), b = gpu_vram_peek((int)(2u * i + 1u), y);
        const uint32_t plain = a | ((uint32_t)b << 16);
        const uint32_t inverted = be_inverted(a) | ((uint32_t)be_inverted(b) << 16);
        for (uint32_t buffer = 0; buffer < 2; ++buffer) {
            es_store(side, be_up_node(side, 0, buffer) + 20u + 4u * i, inverted);
            es_store(side, be_up_node(side, 1, buffer) + 20u + 4u * i, plain);
        }
    }
    for (uint32_t k = 0; k < 4; ++k) {
        const uint32_t node = be_up_node(side, k >> 1, k & 1u);
        es_store(side, node + 4u, 0x01000000u);                             /* texture cache */
        es_store(side, node + 8u, 0xA0000000u);                             /* CPU -> VRAM */
        es_store(side, node + 12u, (uint32_t)y << 16);
        es_store(side, node + 16u, (1u << 16) | 256u);
    }
}

static void be_link_upload(uint32_t side, uint32_t entry, uint32_t node) {
    const uint32_t link = psx_mod_read_word(entry);
    es_store(side, node, (link & 0x00FFFFFFu) | ((BE_UP_WORDS - 1u) << 24));
    psx_mod_write_word(entry, (link & 0xFF000000u) | (node & 0x00FFFFFFu));
}

static void be_shock_start(Side* s, uint32_t victim, uint8_t kind) {
    Shock* k = &s->shock;
    const uint8_t vside = (uint8_t)(psx_mod_read_half(victim + BE_FLAGS) & 1u);
    if (!k->kind || k->victim != victim) { k->captured = 0; k->clock = 0; }
    k->kind = kind;
    k->victim = victim;
    k->vside = vside;
    k->mode = 0x100u;
    k->left = BE_SHOCK_MAX;
}

/* One frame of the game. A hit's shock lasts while the victim stays in the same mode (EX2 0x801AD984 clears it on any
 * change of mode). */
static void be_shock_step(Shock* k) {
    if (!k->kind) return;
    ++k->clock;
    if (k->kind != BE_SHOCK_HIT) return;
    const uint32_t mode = psx_mod_read_byte(k->victim + BE_MODE);
    if (k->mode == 0x100u) k->mode = mode;
    else if (mode != k->mode || !--k->left) k->kind = BE_SHOCK_OFF;
}

/* The victim's body without lighting: no light color, back color 1.0 (EX2 0x80133F00..0x80134034). The next fighter
 * drawn loads its own, so there is nothing to restore. */
static void be_shock_light(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t fighter = cpu->gpr[17];
    for (uint32_t side = 0; side < 2; ++side) {
        const Shock* k = &s_side[side].shock;
        if (!blanka_side_live[side] || !k->kind || k->victim != fighter) continue;
        for (int r = 16; r <= 20; ++r) cpu->gte_ctrl[r] = 0;
        for (int r = 13; r <= 15; ++r) cpu->gte_ctrl[r] = 0xFF0u;
        return;
    }
}

void blanka_effects_faces(Ex2Pac* pac, uint32_t costume, const uint8_t* map) {
    Ex2Disc disc;
    const uint8_t* kao;
    uint32_t size;
    const uint8_t* page = ex2_texture_page(pac->data, pac->size);
    if (costume > 2) return;
    s_face_ready[costume] = 0;
    if (!page || !xc_ex2_disc(&disc) || !ex2_find_file(&disc, "PLTEX/KAO_10.DP", &kao, &size) || size < 0xA000u) {
        psx_mod_counter_add("blanka.faces_missing", 1);
        return;
    }
    for (uint32_t row = 0; row < 64; ++row)
        for (uint32_t i = 0; i < 32; ++i) {
            const uint8_t plain = kao[0x8000u + 64u * row + i], shock = kao[0x8000u + 64u * row + 32u + i];
            const uint8_t now = page[128u * row + i];
            const uint8_t lo = (plain ^ shock) & 0x0Fu ? (map ? map[shock & 15u] : shock & 15u) : now & 15u;
            const uint8_t hi = (plain ^ shock) & 0xF0u ? (map ? map[shock >> 4] : shock >> 4) : now >> 4;
            s_face[costume][0][32u * row + i] = now;
            s_face[costume][1][32u * row + i] = (uint8_t)(lo | hi << 4);
        }
    s_face_ready[costume] = 1;
}

static void be_face(Side* s, uint32_t side, uint8_t cell) {
    static uint8_t saved[BE_FACE_BYTES];
    /* not from blanka_pac_live: the three costumes have the same section table */
    const uint32_t chosen = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 3), costume = chosen < 3 ? chosen : 0;
    if (!s_face_ready[costume]) return;
    const uint8_t want = (uint8_t)(2 * costume + cell);
    if (s->face == want) return;
    for (uint32_t i = 0; i < BE_FACE_BYTES; ++i) saved[i] = psx_mod_read_byte(BE_FACE_SCRATCH + i);
    const int ok = psx_mod_host_write_ram(BE_FACE_SCRATCH, s_face[costume][cell], BE_FACE_BYTES) &&
                   psx_mod_psyq_load_image(BE_FACE_X(side), 0, 16, 64, BE_FACE_SCRATCH);
    (void)psx_mod_host_write_ram(BE_FACE_SCRATCH, saved, BE_FACE_BYTES);
    if (ok) s->face = want;
}

/* --- triggers ------------------------------------------------------------- */

static void be_triggers(Side* s, uint32_t fighter, uint32_t passed) {
    const int special = psx_mod_read_byte(fighter + BE_MODE) == BE_SPECIAL;
    const uint32_t state = special ? psx_mod_read_byte(fighter + BE_STATE) : 0xFFu;
    const uint32_t step = psx_mod_read_byte(fighter + BE_STEP);
    const int bite = psx_mod_read_byte(fighter + BE_MODE) == BE_THROW && psx_mod_read_byte(fighter + BE_STATE) == BE_TH_JUNGLE;
    const uint32_t frame = psx_mod_read_half(fighter + BE_FRAME);
    const uint32_t loops = psx_mod_read_word(fighter + BE_COUNT_LOOPS);
    const uint32_t wave2 = psx_mod_read_word(fighter + BE_COUNT_SHAVE2);
    const uint32_t wave3 = psx_mod_read_word(fighter + BE_COUNT_SHAVE3);
    const uint32_t bites = psx_mod_read_word(fighter + BE_COUNT_BITES);
    const int entered = state != s->prev_state;

    if (state == BE_ST_ELECTRIC && step == 2 &&
        (entered || s->prev_step != 2 || loops < s->prev_loops))             /* every 9 anim loops */
        be_bolts_start(s, &s->self, fighter, 30, 0);

    if (state == BE_ST_SHAVE && (step == 2 || step == 3)) {
        const uint32_t period = step == 2 ? 6u : 4u;
        if ((s->wave_clock += passed) >= period) {
            s->wave_clock = 0;
            be_wave_spawn(s, fighter, step == 2 ? wave2 : wave3);
        }
        if (bites != s->prev_bites && (bites & 1u)) be_bolts_start(s, &s->self, fighter, 20, 0);
    }

    if (state == BE_ST_SUPER) {
        if (step == 2 && frame >= 6 && !s->aura_started) { be_aura_start(s); s->aura_started = 1; }
        const uint32_t from = entered || frame < s->prev_frame ? 0 : s->prev_frame;
        static const uint16_t at[9] = {5, 0x18, 0x1E, 0x2E, 0x34, 0x46, 0x4C, 0x5C, 0x62};
        static const uint8_t life[9] = {20, 6, 13, 6, 13, 6, 13, 6, 13};
        static const uint16_t spread[9] = {0x30, 0x100, 0x60, 0x100, 0x60, 0x100, 0x60, 0x100, 0x60};
        for (uint32_t i = 0; i < 9; ++i)
            if (from < at[i] && frame >= at[i]) be_bolts_start(s, &s->self, fighter, life[i], spread[i]);
    } else {
        s->aura_started = 0;
        if (s->prev_state == BE_ST_SUPER) be_bolts_start(s, &s->self, fighter, 0x69, 0x20);
    }

    /* the bites of the Jungle Beat (EX2 0x80032154): frame 15 of each, bolts on both */
    if (bite && step == 1 && frame >= 15 && !s->bite_done) {
        s->bite_done = 1;
        be_bolts_start(s, &s->self, fighter, 20, 0);
        const uint32_t other = psx_mod_read_word(fighter + BE_OPPONENT);
        if (other) be_bolts_start(s, &s->victim, other, 20, 0);
    }
    if (!bite || frame < 15) s->bite_done = 0;

    /* the victim is shocked from the bite to the frame 27 of each (EX2 0x800323C8, 0x800324B0) */
    const uint32_t biten = psx_mod_read_word(fighter + BE_OPPONENT);
    if (bite && step == 1 && frame >= 15 && frame < 27 && biten) {
        if (s->shock.kind != BE_SHOCK_BITE) be_shock_start(s, biten, BE_SHOCK_BITE);
    } else if (s->shock.kind == BE_SHOCK_BITE) {
        s->shock.kind = BE_SHOCK_OFF;
    }

    s->prev_state = (uint8_t)state;
    s->prev_step = (uint8_t)step;
    s->prev_loops = loops;
    s->prev_bites = bites;
    s->prev_frame = frame;
}

void blanka_effects_shock(uint32_t side) {
    Side* s = &s_side[side];
    if (!s->fighter) return;
    const uint32_t other = psx_mod_read_word(s->fighter + BE_OPPONENT);
    if (!other) return;
    be_bolts_start(s, &s->victim, other, 0x78, 0);
    be_shock_start(s, other, BE_SHOCK_HIT);
    psx_mod_counter_add("blanka.shocks", 1);
}

static void be_reaction(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t victim = cpu->gpr[4];
    const uint32_t attacker = psx_mod_read_word(victim + BE_ATTACKER);
    for (uint32_t side = 0; side < 2; ++side)                   /* any new hit ends the shock (EX2 0x801AF0DC) */
        if (s_side[side].shock.victim == victim) s_side[side].shock.kind = BE_SHOCK_OFF;
    for (uint32_t side = 0; side < 2; ++side) {
        if (!blanka_side_live[side] || !attacker || attacker != s_side[side].fighter) continue;
        const uint32_t table = psx_mod_read_word(BE_RECORDS + 4u * (psx_mod_read_half(attacker + BE_FLAGS) & 1u));
        const uint32_t record = table + 32u * psx_mod_read_byte(attacker + BE_RECORD);
        if (psx_mod_read_half(record + 0xCu) & 0x400u) {
            blanka_effects_shock(side);
            (void)psx_mod_call_guest(cpu, BE_SFX, BE_REACT_SITE, victim, BE_SHOCK_SFX, 0, 0);
        }
    }
}

void blanka_effects_register(const char* id) {
    xc_site(id, BE_REACT_SITE, BE_REACT_WORD, be_reaction);
    xc_site(id, BE_LIGHT_SITE, BE_LIGHT_WORD, be_shock_light);
}

/* --- drawing -------------------------------------------------------------- */

typedef struct Scene {
    struct CPUState gte;             /* a copy with the game's projection */
    int32_t cam[3][3], tr[3];
    uint32_t buffer, ot, area;
} Scene;

/* rotation = `m` (4.12), translation = t */
static void be_gte(Scene* s, const int32_t m[3][3], const int32_t t[3]) {
    const int32_t* v = &m[0][0];
    for (int k = 0; k < 4; ++k) s->gte.gte_ctrl[k] = ((uint32_t)v[2 * k] & 0xFFFFu) | ((uint32_t)v[2 * k + 1] << 16);
    s->gte.gte_ctrl[4] = (uint32_t)v[8];
    for (int r = 0; r < 3; ++r) s->gte.gte_ctrl[5 + r] = (uint32_t)t[r];
}

static void be_scene(Scene* s, const struct CPUState* cpu, uint32_t side) {
    s->gte = *cpu;
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) s->cam[r][c] = (int16_t)psx_mod_read_half(BE_CAMERA + 2 * (3 * r + c));
        s->tr[r] = (int32_t)psx_mod_read_word(BE_CAMERA + 0x14 + 4 * r);
    }
    s->buffer = psx_mod_read_word(BE_BUFFER) & 1u;
    s->ot = psx_mod_read_word(BE_OT);
    s->area = BM_WAVES_AREA + (es_ovl_base[side] - es_ovl_base[0]);
    be_gte(s, (const int32_t (*)[3])s->cam, s->tr);
}

/* One point: returns its depth (0 = behind the camera). */
static uint32_t be_project(Scene* s, const int16_t p[3], uint32_t* xy) {
    for (int i = 0; i < 3; ++i) {
        s->gte.gte_data[2 * i] = (uint16_t)p[0] | ((uint32_t)(uint16_t)p[1] << 16);
        s->gte.gte_data[2 * i + 1] = (uint16_t)p[2];
    }
    gte_execute(&s->gte, BE_RTPT);
    *xy = s->gte.gte_data[14];
    return s->gte.gte_data[19] & 0xFFFFu;
}

static uint32_t be_entry(const Scene* s, uint32_t depth, int32_t bias) {
    const uint32_t slot = (uint32_t)((int32_t)(depth >> 3) + bias);
    return depth && slot - BE_OT_FIRST < BE_OT_COUNT ? s->ot + BE_OT_BASE + 4 * slot : 0;
}

static void be_link(uint32_t side, uint32_t entry, uint32_t at, uint32_t* packet, uint32_t words) {
    const uint32_t link = psx_mod_read_word(entry);
    packet[0] = (link & 0x00FFFFFFu) | ((words - 1) << 24);
    for (uint32_t k = 0; k < words; ++k) es_store(side, at + 4 * k, packet[k]);
    psx_mod_write_word(entry, (link & 0xFF000000u) | (at & 0x00FFFFFFu));
}

static void be_line(uint32_t side, uint32_t entry, uint32_t* at, uint32_t c0, uint32_t xy0, uint32_t c1, uint32_t xy1) {
    uint32_t packet[5] = {0, 0x52000000u | c0, xy0, c1, xy1};
    be_link(side, entry, *at, packet, 5);
    *at += BE_LINE_BYTES;
}

/* linked last = drawn first */
static void be_additive(uint32_t side, uint32_t entry, uint32_t at) {
    uint32_t packet[2] = {0, 0xE1000220u};
    be_link(side, entry, at, packet, 2);
}

/* The inverted row goes up first in the frame and the plain one last: VRAM always ends the frame plain, so a savestate,
 * a rollback or a new fight needs no cleanup. */
static void be_draw_shock(const Scene* s, uint32_t side, Shock* k) {
    if (!((k->clock >> 1) & 1u)) return;                        /* 2 frames plain, 2 inverted */
    const uint32_t first = s->ot + BE_BODY_OT + 4u * 0x3FFu;        /* the body's farthest and nearest entries */
    const uint32_t last = s->ot + BE_BODY_OT;                       /* (0x8010D2AC: otz / 2 < 0x400) */
    be_link_upload(side, first, be_up_node(side, 0, s->buffer));
    be_link_upload(side, last, be_up_node(side, 1, s->buffer));
}

static uint32_t be_up(uint32_t xy, int32_t dy) { return (xy & 0xFFFFu) | ((uint32_t)((int32_t)(xy >> 16) + dy) << 16); }

static void be_draw_bolts(Scene* s, uint32_t side, const Bolts* b, uint32_t fighter, uint32_t index) {
    static const uint32_t color[3][BE_NODES] = {                    /* 0x801D471C, BGR */
        {0x200000, 0xF080F0, 0x502040, 0x200000, 0x400000},
        {0x400000, 0xF01040, 0x501010, 0x400000, 0x400000},
        {0x400000, 0xF01040, 0x501010, 0x400000, 0x000000}};
    int16_t centre[3];
    uint32_t xy, at = s->area + BE_AT_BOLTS + BE_BOLT_BYTES * (s->buffer * 2 + index);
    be_bone(fighter, 2, centre);
    const uint32_t entry = be_entry(s, be_project(s, centre, &xy), BE_FRONT);
    if (!entry) return;
    for (uint32_t i = 0; i < 4 + b->branches; ++i) {
        uint32_t p[BE_NODES];
        int ok = 1;
        for (uint32_t n = 0; n < BE_NODES; ++n) ok &= be_project(s, b->p[i][n], &p[n]) != 0;
        if (!ok) continue;
        for (uint32_t n = 0; n + 1 < BE_NODES; ++n) {
            for (int32_t row = 0; row < 3; ++row) {
                const int32_t dy = row == 0 ? 0 : row == 1 ? 1 : -1;
                be_line(side, entry, &at, color[row][n], be_up(p[n], n ? dy : 0),
                        color[row][n + 1], be_up(p[n + 1], n + 2 < BE_NODES ? dy : 0));
            }
        }
    }
    be_additive(side, entry, s->area + BE_AT_BOLTS + BE_BOLT_BYTES * (s->buffer * 2 + index + 1) - BE_TPAGE_BYTES);
}

static uint32_t be_rgb(uint32_t r, uint32_t g, uint32_t b) { return r | (g << 8) | (b << 16); }

static void be_draw_streaks(Scene* s, uint32_t side, const Side* st, uint32_t fighter) {
    const int alt = (psx_mod_read_word(fighter + BE_FLAGS) & 0x8000u) != 0;
    int16_t centre[3];
    uint32_t xy, at = s->area + BE_AT_STREAKS + BE_STREAK_BYTES * s->buffer;
    const uint32_t end = at + BE_STREAK_BYTES - BE_TPAGE_BYTES;
    be_chest(fighter, 30, centre);
    const uint32_t entry = be_entry(s, be_project(s, centre, &xy), BE_FRONT);
    if (!entry) return;
    for (uint32_t i = 0; i < BE_STREAKS; ++i) {
        const Streak* t = &st->streak[i];
        if (t->dead) continue;
        for (uint32_t k = 0; k < BE_LINKS && k < t->count; ++k) {           /* newest first, the dimmest */
            const uint32_t n = (t->count - 1 - k) % BE_LINKS, v = 0x4Bu + 0x1Eu * k;
            const uint32_t hi = alt ? v * 9 / 10 : v, lo = alt ? hi * 85 / 100 : v * 3 / 4;
            const uint32_t c0 = alt ? be_rgb(hi, lo, lo) : be_rgb(lo, lo, v);
            const uint32_t c1 = alt ? be_rgb(lo, lo, lo / 4) : be_rgb(v, v, v / 4);
            uint32_t a, b;
            if (!be_project(s, t->p[n][0], &a) || !be_project(s, t->p[n][1], &b)) continue;
            be_line(side, entry, &at, c0, a, c1, b);
        }
    }
    be_additive(side, entry, end);
}

static void be_draw_halo(Scene* s, uint32_t side, const Side* st, uint32_t fighter) {
    static const int32_t identity[3][3] = {{4096, 0, 0}, {0, 4096, 0}, {0, 0, 4096}};
    int16_t centre[3];
    int32_t view[3];
    be_bone(fighter, 2, centre);
    for (int r = 0; r < 3; ++r)
        view[r] = s->tr[r] + ((s->cam[r][0] * centre[0] + s->cam[r][1] * centre[1] + s->cam[r][2] * centre[2]) >> 12);
    be_gte(s, identity, view);                                  /* a disk facing the camera */
    const uint32_t fade = (uint32_t)st->halo_fade >> 12;
    const uint32_t f = fade > 7 ? 7 : fade;
    uint32_t red = (0x80u >> (f + 2)) * BE_HALO_GAIN, green = (0xA0u >> (f + 1)) * BE_HALO_GAIN;
    uint32_t blue = (0xF0u >> f) * BE_HALO_GAIN;
    const uint32_t core = be_rgb(red > 255 ? 255 : red, green > 255 ? 255 : green, blue > 255 ? 255 : blue);
    const uint32_t rim = be_rgb(0, 0, 4 * BE_HALO_GAIN);
    const int16_t origin[3] = {0, 0, 0};
    uint32_t mid, last = 0;
    const uint32_t entry = be_entry(s, be_project(s, origin, &mid), 0);
    for (uint32_t i = 0; i <= BE_HALO; ++i) {
        const float a = (float)i * 6.28318530718f / (float)BE_HALO;
        const int16_t p[3] = {(int16_t)(sinf(a) * (float)st->halo_radius), (int16_t)(cosf(a) * (float)st->halo_radius), 0};
        uint32_t xy;
        if (!be_project(s, p, &xy)) break;
        if (i && entry) {
            uint32_t packet[8] = {0, 0xE1000220u, 0x32000000u | core, mid, rim, last, rim, xy};
            be_link(side, entry, s->area + BE_AT_HALO + BE_HALO_BYTES * s->buffer + 32u * (i - 1), packet, 8);
        }
        last = xy;
    }
    be_gte(s, (const int32_t (*)[3])s->cam, s->tr);
}

static void be_draw_wave(Scene* s, uint32_t side, const Wave* w, uint32_t index) {
    const float turn = (float)(w->angle + 0x400) * 6.28318530718f / 4096.0f, sn = sinf(turn), cs = cosf(turn);
    const int32_t h = w->height >> 16;
    int32_t m[3][3], t[3];
    for (int r = 0; r < 3; ++r) {
        m[r][0] = (int32_t)lrintf((float)s->cam[r][0] * cs - (float)s->cam[r][2] * sn);
        m[r][1] = s->cam[r][1];
        m[r][2] = (int32_t)lrintf((float)s->cam[r][0] * sn + (float)s->cam[r][2] * cs);
        t[r] = s->tr[r] + ((s->cam[r][0] * w->x + s->cam[r][2] * w->z) >> 12);
    }
    be_gte(s, (const int32_t (*)[3])m, t);
    for (uint32_t half = 0; half < 2; ++half) {
        const int32_t k = half ? 1 : -1;
        const int16_t v[3][3] = {{-350, (int16_t)-h, (int16_t)(3 * k * w->width)}, {-300, 0, (int16_t)(k * w->width)}, {0, 0, 0}};
        uint32_t xy[3], depth = 0;
        int ok = 1;
        for (int i = 0; i < 3; ++i) {
            const uint32_t z = be_project(s, v[i], &xy[i]);
            ok &= z != 0;
            depth += z;
        }
        const uint32_t entry = be_entry(s, depth / 3, 0), v0 = BE_WAVE_V(side);
        if (!ok || !entry) continue;
        uint32_t packet[8] = {0, 0x26606060u, xy[0], (BE_WAVE_CLUT(side) << 16) | (v0 << 8), xy[1],
                              (BE_WAVE_TPAGE << 16) | (v0 << 8) | 15u, xy[2], (v0 + 15u) << 8};
        be_link(side, entry, s->area + BE_AT_WAVES + BE_WAVE_BYTES * s->buffer + 32u * (2 * index + half), packet, 8);
    }
    be_gte(s, (const int32_t (*)[3])s->cam, s->tr);
}

/* Before his body is drawn. `now` counts vblanks. */
void blanka_effects_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now) {
    static Scene scene;
    Side* s = &s_side[side];
    uint32_t passed = now - s->frame;
    if (!passed && s->drawn) return;                    /* a packet can be linked only once per frame */
    if (passed > 30) {                                  /* new fight */
        blanka_effects_clear(side);
        passed = 0;
    }
    s->frame = now;
    s->drawn = 1;
    s->fighter = fighter;
    if (psx_mod_read_byte(BE_PAUSED)) passed = 0;
    const uint32_t other = psx_mod_read_word(fighter + BE_OPPONENT);
    const int special = psx_mod_read_byte(fighter + BE_MODE) == BE_SPECIAL;
    for (uint32_t n = 0; n < passed; ++n) {
        be_bolts_step(s, &s->self, fighter);
        if (other) be_bolts_step(s, &s->victim, other);
        be_aura_step(s, fighter, special);
        for (uint32_t i = 0; i < BE_WAVES; ++i) be_wave_step(&s->wave[i]);
    }
    if (passed) {
        be_shock_step(&s->shock);               /* once per drawn frame, as the EX2 counter (0x801E5CA8) */
        be_triggers(s, fighter, passed);
    }
    /* cell 1: in the Electricity, from the end of the startup to the recovery (EX2 0x8002F2C0, 0x8002F450), and in
     * the modes 0x1A, 0x1C and 0x1D (EX2 set-mode, 0x801AD440: mask 0x34000000) */
    const uint32_t mode = psx_mod_read_byte(fighter + BE_MODE);
    const int wide = (special && psx_mod_read_byte(fighter + BE_STATE) == BE_ST_ELECTRIC &&
                      psx_mod_read_byte(fighter + BE_STEP) == 2) || mode == 0x1Au || mode == 0x1Cu || mode == 0x1Du;
    be_face(s, side, (uint8_t)wide);
    if (s->shock.kind && !s->shock.captured) {
        be_capture(side, s->shock.vside);
        s->shock.captured = 1;
    }
    int any = s->self.life > 0 || s->victim.life > 0 || s->halo_life > 0 || s->streak_life > 0;
    for (uint32_t i = 0; i < BE_WAVES; ++i) any |= s->wave[i].phase;
    any |= s->shock.kind;
    if (!any) return;
    be_scene(&scene, cpu, side);
    if (s->shock.kind) be_draw_shock(&scene, side, &s->shock);
    if (s->halo_life > 0) be_draw_halo(&scene, side, s, fighter);
    for (uint32_t i = 0; i < BE_WAVES; ++i)
        if (s->wave[i].phase) be_draw_wave(&scene, side, &s->wave[i], i);
    if (s->streak_life > 0) be_draw_streaks(&scene, side, s, fighter);
    if (s->self.life > 0) be_draw_bolts(&scene, side, &s->self, fighter, 0);
    if (s->victim.life > 0 && other) be_draw_bolts(&scene, side, &s->victim, other, 1);
}
