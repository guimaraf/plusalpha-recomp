/* The EX2 Kairi, part 4: the flames in his hands while he has a full bar, and the red sparks of his eye. Part of the Extra
 * Characters plugin.
 *
 * In the EX2 they are an object of his overlay (0x800355AC; 3,484 bytes, more than what is left of the alpha's overlay window), so
 * they are drawn here, with its numbers (kairi_hands.h). Each flame is one textured, additive quad.
 *
 *   - picture: 7 cells of 18x24 of the EX2's common effects page (MOG16/GEF2.D) and row 9 of MOG16/GAME.PAL. They go to an empty
 *     strip of his own body page, which no polygon of his maps, and to an unused palette row of his effect sheet: both come with
 *     his PAC, so neither the opponent nor the stage matters;
 *   - packets: 2 buffers of 2 x 5 quads at KM_HANDS_AREA (tools/kairi_moves_recipe.py).
 *
 * In the EX2 the aura (Shouki-Hatsudou) puts them out for the rest of the round, because it can be used only once. Here it can be
 * repeated, so they go out during the aura and come back with the next full bar (owner's choice, 2027-01-01).
 *
 * The sparks of the eye (kairi_eye.h) come from another object of his overlay (0x80032D50) and are drawn the same way: one 8x8 cell
 * of the same page and row 5 of GAME.PAL, in another empty corner of each; packets at KM_EYE_AREA, 2 buffers of 16 quads.
 *
 * Only the picture: nothing in the game reads any of this. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "kairi.h"
#include "kairi_eye.h"
#include "kairi_hands.h"
#include "kairi_moves_recipe.h"
#include "../ex2/ex2_texture.h"

#include <stdint.h>
#include <string.h>

#define KH_BONES       0x1FCu        /* + 0xC0 * bone; matrix +0x48 (3x3 s16), translation +0x5C */
#define KH_REACH       0x23          /* the centre of the fist, along the bone */
#define KH_HIDDEN      0x01u         /* not 0: the body is not drawn (Kyouja-Renbu) */
#define KH_MODE        0x1512u
#define KH_MODES_OUT   0x34000000u   /* modes 0x1A, 0x1C and 0x1D, as in the EX2 */
#define KH_GAUGE       0x1515u
#define KH_PAUSED      0x801C2E22u
#define KH_CAMERA      0x801D19B4u   /* world -> camera: 3x3 s16, then 3 x s32 at +0x14 */
#define KH_FACING      0x801D1A04u   /* the rotation that turns a flat picture to the camera (EX2 0x801E5F74) */
#define KH_BUFFER      0x801D7974u
#define KH_OT          0x801D78F8u
#define KH_OT_BASE     0x7Cu         /* as the other effects: entry = OT + 0x7C + 4 * (depth / 8) */
#define KH_OT_FIRST    0x31u
#define KH_OT_COUNT    0x3CFu
#define KH_NEARER      5             /* the EX2's 10 entries of 4 units */
#define KH_RTPT        0x4A280030u
#define KH_PACKET      0x28u         /* POLY_FT4 */
#define KH_BYTES       (2u * KH_HANDS * KH_FLAMES * KH_PACKET)
_Static_assert(KH_BYTES <= KM_HANDS_BYTES, "packet area");
#define KE_NEARER      4             /* the EX2's 8 entries of 4 units */
#define KE_BYTES       (2u * KE_SPARKS * KH_PACKET)
_Static_assert(KE_BYTES <= KM_EYE_BYTES, "packet area of the eye");

#define KH_BALLS       0x801DF158u   /* side * 0x2188 + index * 0x10C4, two per side; +2 = type */
#define KH_SIDE_STEP   0x2188u
#define KH_BALL_STEP   0x10C4u
#define KH_AURA        4u

/* picture: body page (512 + 128 * side, 0), texels (0, 226) to (125, 249); palette: row 125 of the sheet at (832, 128 * side) */
#define KH_CELL_W      18u
#define KH_CELL_H      24u
#define KH_STRIP_V     226u
#define KH_STRIP_BYTES (KH_PICTURES * KH_CELL_W / 2u)
#define KH_TPAGE(side) (0x28u + 2u * (side))      /* 4 bpp, additive */
#define KH_CLUT_ROW    125u
#define KH_SRC_STRIP   0x5080u       /* GEF2.D, 256 bytes per row */
#define KH_SRC_STRIDE  256u
#define KH_SRC_PALETTE 0x1200u       /* GAME.PAL row 9 */
#define KH_PAGE_STRIDE 128u

/* the sparks' picture: texels (186, 228) to (193, 235) of the same page; palette: row 126 of the sheet */
#define KE_CELL        8u
#define KE_U           186u
#define KE_V           228u
#define KE_CLUT_ROW    126u
#define KE_SRC_CELL    0xE8u         /* GEF2.D */
#define KE_SRC_PALETTE 0xB20u        /* GAME.PAL row 5, color 144 */
#define KH_CLUT_OF(row, side) ((((row) + 128u * (side)) << 6) | (832u >> 4))

static KhState s_state[2];
static KeState s_eye[2];
static uint32_t s_frame[2];
static uint8_t s_drawn[2];

void kairi_hands_clear(uint32_t side) {
    kh_clear(&s_state[side], side);
    ke_clear(&s_eye[side]);
    s_drawn[side] = 0;
}

/* `sheet` = the 256x128 image of the PAC's effect sheet, where the palettes of his projectiles are. */
int kairi_hands_texture(Ex2Pac* pac, uint8_t* sheet) {
    Ex2Disc disc;
    const uint8_t *common, *pal;
    uint32_t common_size, pal_size;
    uint8_t* const page = ex2_texture_page(pac->data, pac->size);
    if (!page || !xc_ex2_disc(&disc) || !ex2_find_file(&disc, "MOG16/GEF2.D", &common, &common_size) ||
        !ex2_find_file(&disc, "MOG16/GAME.PAL", &pal, &pal_size) ||
        common_size < KH_SRC_STRIP + KH_CELL_H * KH_SRC_STRIDE || pal_size < KH_SRC_PALETTE + 32u) return 0;
    for (uint32_t y = 0; y < KH_CELL_H; ++y)                 /* the strip must be as empty as it was measured */
        for (uint32_t x = 0; x < KH_STRIP_BYTES; ++x)
            if (page[(KH_STRIP_V + y) * KH_PAGE_STRIDE + x]) return 0;
    for (uint32_t y = 0; y < KE_CELL; ++y)
        for (uint32_t x = 0; x < KE_CELL / 2u; ++x)
            if (page[(KE_V + y) * KH_PAGE_STRIDE + KE_U / 2u + x]) return 0;
    for (uint32_t x = 0; x < 32u; ++x)
        if (sheet[KH_CLUT_ROW * KH_PAGE_STRIDE + x] || sheet[KE_CLUT_ROW * KH_PAGE_STRIDE + x]) return 0;
    for (uint32_t y = 0; y < KH_CELL_H; ++y)
        memcpy(page + (KH_STRIP_V + y) * KH_PAGE_STRIDE, common + KH_SRC_STRIP + y * KH_SRC_STRIDE, KH_STRIP_BYTES);
    memcpy(sheet + KH_CLUT_ROW * KH_PAGE_STRIDE, pal + KH_SRC_PALETTE, 32);
    for (uint32_t y = 0; y < KE_CELL; ++y)
        memcpy(page + (KE_V + y) * KH_PAGE_STRIDE + KE_U / 2u, common + KE_SRC_CELL + y * KH_SRC_STRIDE, KE_CELL / 2u);
    memcpy(sheet + KE_CLUT_ROW * KH_PAGE_STRIDE, pal + KE_SRC_PALETTE, 32);
    return 1;
}

static void kh_matrix(uint32_t at, int32_t m[3][3]) {
    for (uint32_t k = 0; k < 9u; ++k) m[k / 3u][k % 3u] = (int16_t)psx_mod_read_half(at + 2u * k);
}

static void kh_hand(uint32_t fighter, uint32_t bone, int16_t out[3]) {
    const uint32_t rec = fighter + KH_BONES + 0xC0u * bone;
    for (uint32_t r = 0; r < 3u; ++r)
        out[r] = (int16_t)((int32_t)psx_mod_read_word(rec + 0x5Cu + 4u * r) +
                           (((int16_t)psx_mod_read_half(rec + 0x48u + 6u * r) * KH_REACH) >> 12));
}

static void kh_eye(uint32_t fighter, int16_t out[3]) {
    const uint32_t rec = fighter + KH_BONES + 0xC0u * KE_BONE;
    for (uint32_t r = 0; r < 3u; ++r) {
        const uint32_t row = rec + 0x48u + 6u * r;
        out[r] = (int16_t)((int32_t)psx_mod_read_word(rec + 0x5Cu + 4u * r) +
                           (((int16_t)psx_mod_read_half(row) * KE_EYE_X + (int16_t)psx_mod_read_half(row + 2u) * KE_EYE_Y +
                             (int16_t)psx_mod_read_half(row + 4u) * KE_EYE_Z) >> 12));
    }
}

static int kh_aura(uint32_t side) {
    for (uint32_t i = 0; i < 2u; ++i) {
        const uint32_t obj = KH_BALLS + side * KH_SIDE_STEP + i * KH_BALL_STEP;
        if (psx_mod_read_byte(obj) && psx_mod_read_byte(obj + 2u) == KH_AURA) return 1;
    }
    return 0;
}

static void kh_gte(struct CPUState* gte, const int32_t m[3][3], const int32_t t[3]) {
    const int32_t* v = &m[0][0];
    for (int k = 0; k < 4; ++k) gte->gte_ctrl[k] = ((uint32_t)v[2 * k] & 0xFFFFu) | ((uint32_t)v[2 * k + 1] << 16);
    gte->gte_ctrl[4] = (uint32_t)v[8];
    for (int r = 0; r < 3; ++r) gte->gte_ctrl[5 + r] = (uint32_t)t[r];
}

/* Two points; returns the depth of the first (0 = behind the camera). */
static uint32_t kh_project(struct CPUState* gte, const int16_t a[3], const int16_t b[3], uint32_t* xa, uint32_t* xb) {
    const int16_t* p[3] = {a, b, b};
    for (int i = 0; i < 3; ++i) {
        gte->gte_data[2 * i] = (uint16_t)p[i][0] | ((uint32_t)(uint16_t)p[i][1] << 16);
        gte->gte_data[2 * i + 1] = (uint16_t)p[i][2];
    }
    gte_execute(gte, KH_RTPT);
    *xa = gte->gte_data[12];
    *xb = gte->gte_data[14];
    return gte->gte_data[17] & 0xFFFFu;
}

typedef struct KhView {
    struct CPUState gte;             /* a copy with the game's projection */
    int32_t cam[3][3], flat[3][3], tr[3];
} KhView;

static void kh_view(KhView* v, const struct CPUState* cpu) {
    int32_t face[3][3];
    v->gte = *cpu;
    kh_matrix(KH_CAMERA, v->cam);
    kh_matrix(KH_FACING, face);
    for (uint32_t r = 0; r < 3u; ++r) {
        v->tr[r] = (int32_t)psx_mod_read_word(KH_CAMERA + 0x14u + 4u * r);
        for (int c = 0; c < 3; ++c)
            v->flat[r][c] = (v->cam[r][0] * face[0][c] + v->cam[r][1] * face[1][c] + v->cam[r][2] * face[2][c]) >> 12;
    }
}

/* The corners `top` and `low` of a picture that faces the camera, around a point of the world; returns its depth. */
static uint32_t kh_flat(KhView* v, const int32_t world[3], const int16_t top[3], const int16_t low[3], uint32_t* xy0, uint32_t* xy1) {
    int32_t t[3];
    for (int r = 0; r < 3; ++r)
        t[r] = v->tr[r] + ((v->cam[r][0] * world[0] + v->cam[r][1] * world[1] + v->cam[r][2] * world[2]) >> 12);
    kh_gte(&v->gte, (const int32_t (*)[3])v->flat, t);
    return kh_project(&v->gte, top, low, xy0, xy1);
}

/* An upright additive quad of his body page: `uv0` and `uv1` = first and last texel (u | v << 8). */
static void kh_quad(uint32_t side, uint32_t at, uint32_t entry, uint32_t color, uint32_t xy0, uint32_t xy1, uint32_t uv0, uint32_t uv1,
                    uint32_t clut) {
    const uint32_t link = psx_mod_read_word(entry);
    const uint32_t packet[10] = {(link & 0x00FFFFFFu) | 9u << 24, 0x2E000000u | color,
                                 xy0, clut << 16 | uv0,
                                 (xy1 & 0xFFFFu) | (xy0 & 0xFFFF0000u), KH_TPAGE(side) << 16 | (uv0 & 0xFF00u) | (uv1 & 0xFFu),
                                 (xy0 & 0xFFFFu) | (xy1 & 0xFFFF0000u), (uv1 & 0xFF00u) | (uv0 & 0xFFu), xy1, uv1};
    for (uint32_t k = 0; k < 10u; ++k) es_store(side, at + 4u * k, packet[k]);
    psx_mod_write_word(entry, (link & 0xFF000000u) | (at & 0x00FFFFFFu));
}

static void kh_draw(KhView* v, uint32_t side, uint32_t gauge) {
    const KhState* s = &s_state[side];
    const uint32_t buffer = psx_mod_read_word(KH_BUFFER) & 1u, ot = psx_mod_read_word(KH_OT);
    const uint32_t area = KM_HANDS_AREA + (es_ovl_base[side] - es_ovl_base[0]) + buffer * (KH_BYTES / 2u);
    for (uint32_t h = 0; h < KH_HANDS; ++h) {
        uint32_t xy0, xy1;
        kh_gte(&v->gte, (const int32_t (*)[3])v->cam, v->tr);
        const uint32_t depth = kh_project(&v->gte, s->hand[h].at, s->hand[h].at, &xy0, &xy1);
        const uint32_t slot = (depth >> 3) - KH_NEARER;
        if (!depth || slot - KH_OT_FIRST >= KH_OT_COUNT) continue;
        for (uint32_t i = 0; i < KH_FLAMES; ++i) {
            const KhFlame* f = &s->hand[h].flame[i];
            if (!f->age) continue;
            int32_t world[3];
            for (int k = 0; k < 3; ++k) world[k] = s->hand[h].at[k] + (f->pos[k] >> 16);
            const int16_t top[3] = {-KH_HALF, (int16_t)(-f->height / 100), 0}, low[3] = {KH_HALF, KH_HALF, 0};
            if (!kh_flat(v, world, top, low, &xy0, &xy1)) continue;
            const uint32_t u = f->picture * KH_CELL_W;
            kh_quad(side, area + KH_PACKET * (KH_FLAMES * h + i), ot + KH_OT_BASE + 4u * slot, kh_color(f, gauge), xy0, xy1,
                    KH_STRIP_V << 8 | u, (KH_STRIP_V + KH_CELL_H - 1u) << 8 | (u + KH_CELL_W - 1u), KH_CLUT_OF(KH_CLUT_ROW, side));
        }
    }
}

static void ke_draw(KhView* v, uint32_t side) {
    static const int16_t top[3] = {-KE_HALF, -KE_HALF, 0}, low[3] = {KE_HALF, KE_HALF, 0};
    const KeState* s = &s_eye[side];
    const uint32_t buffer = psx_mod_read_word(KH_BUFFER) & 1u, ot = psx_mod_read_word(KH_OT);
    const uint32_t area = KM_EYE_AREA + (es_ovl_base[side] - es_ovl_base[0]) + buffer * (KE_BYTES / 2u);
    for (uint32_t i = 0; i < KE_SPARKS; ++i) {
        const KeSpark* k = &s->spark[i];
        if (!k->life) continue;
        const int32_t world[3] = {k->at[0], k->at[1], k->at[2]};
        uint32_t xy0, xy1;
        const uint32_t depth = kh_flat(v, world, top, low, &xy0, &xy1), slot = (depth >> 3) - KE_NEARER;
        if (!depth || slot - KH_OT_FIRST >= KH_OT_COUNT) continue;
        kh_quad(side, area + KH_PACKET * i, ot + KH_OT_BASE + 4u * slot, ke_color(s, k), xy0, xy1, KE_V << 8 | KE_U,
                (KE_V + KE_CELL - 1u) << 8 | (KE_U + KE_CELL - 1u), KH_CLUT_OF(KE_CLUT_ROW, side));
    }
}

/* Before his body is drawn. `now` counts vblanks. */
void kairi_hands_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now) {
    KhState* s = &s_state[side];
    uint32_t passed = now - s_frame[side];
    if (!passed && s_drawn[side]) return;               /* a packet can be linked only once per frame */
    if (passed > 30u) {                                 /* new fight */
        kairi_hands_clear(side);
        passed = 1;
    }
    s_frame[side] = now;
    s_drawn[side] = 1;
    const uint32_t gauge = psx_mod_read_byte(fighter + KH_GAUGE), mode = psx_mod_read_byte(fighter + KH_MODE);
    const int hidden = psx_mod_read_byte(fighter + KH_HIDDEN) != 0;
    if (!psx_mod_read_byte(KH_PAUSED)) {
        int16_t hands[KH_HANDS][3];
        kh_hand(fighter, 7, hands[0]);
        kh_hand(fighter, 11, hands[1]);
        const int burn = gauge >= KH_BAR && !(mode < 32u && (KH_MODES_OUT >> mode & 1u)) && !kh_aura(side);
        int16_t eye[3];
        kh_eye(fighter, eye);
        for (uint32_t n = 0; n < passed; ++n) {
            kh_step(s, hands, burn);
            if (!hidden) ke_step(&s_eye[side], eye);       /* in the EX2 the sparks wait while he is out of sight */
        }
    }
    if (hidden) return;
    static KhView view;
    kh_view(&view, cpu);
    ke_draw(&view, side);
    if (kh_any(s)) kh_draw(&view, side, gauge);
}
