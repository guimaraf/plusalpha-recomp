/* Hayate, part 4: effects drawn here, the wind waves of the Kamaitachi and the trail of the swords. Part of the Extra
 * Characters plugin.
 *
 * Waves: in the EX2 the slash leaves four waves on the ground (effect 0x1B, 0x8015EED8: init 0x8015EF64, step 0x8015F0B4, draw
 * 0x8015F2A4): two textured, additive triangles that rise for 10 frames and close in 20. They hit nothing. The alpha has
 * no such effect, so it is drawn here, with the same numbers, from what his translated routine already counts: the number
 * of waves asked for, at +0x13A0 (the EX2's +0x1638).
 *
 *   - picture: the 16x16 cell (48,32) of the EX2's MOG16/GEF2.D and row 8 of MOG16/GAME.PAL, copied by hayate_effects_texture
 *     over the first cell and the first palette of the slot's own effect sheet (PAC section 4, Hokuto's projectile, which
 *     he never uses); the game uploads that sheet per side;
 *   - packets: 2 buffers of 8 triangles at HM_WAVES_AREA, in the room of Hokuto's projectile routine, never reached on his side.
 *
 * Trail (EX2 object 0x24: overlay 0x80035448, init 0x800354D4, step and draw 0x80035840): while bit 0x100 of the sword flags
 * is on, the tip and the base of the blade are kept for 16 frames and joined by 16 additive gouraud quads that fade; when it
 * goes off the ribbon shrinks into its last place. The blades follow the hands (bones 7 and 11), like there.
 *
 * Skirt: its 8 quads are in the pelvis' mesh (ex2_extra_cloth.py). The game sorts whole polygons by their average depth, and
 * the big ones of the trousers came out in front of the skirt that covers them. Right after the pelvis is drawn, the skirt's
 * packets go HW_SKIRT_NEARER entries closer in the ordering table.
 *
 * Only the picture: nothing in the game reads any of this. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "hayate.h"
#include "hayate_moves_recipe.h"

#include <math.h>
#include <stdint.h>
#include <string.h>

#define HW_NCLIP         0x4B400006u
#define HW_RTPS          0x4A180001u
#define HW_AVSZ4         0x4B68002Eu
#define HW_PELVIS        12u
#define HW_SKIRT_PALETTE 11u         /* nothing else of his uses it */
#define HW_SKIRT_NEARER  4u          /* 32 units: enough for the trousers, too little to reach the arms */
#define HW_BODY_OT       0x80u       /* body packets: OT + 0x80 + 4 * (OTZ / 2), below 0x400 */
#define HW_WAVES         4u
#define HW_COUNT         0x13A0u     /* waves asked for by the Kamaitachi routine (EX2 +0x1638) */
#define HW_STRENGTH      0x1518u     /* 0 light, 1 medium, 2 heavy (EX2 +0x17B0) */
#define HW_STATE         0x1517u
#define HW_MODE          0x1512u
#define HW_SPECIAL       0x13u       /* mode of the special moves; state 1 = Kamaitachi */
#define HW_POS_X         0x10u       /* s32 16.16 */
#define HW_POS_Z         0x18u
#define HW_ANGLE         0x4Au
#define HW_PAUSED        0x801C2E22u
#define HW_CAMERA        0x801D19B4u /* world -> camera: 3x3 s16, then 3 x s32 at +0x14 */
#define HW_BUFFER        0x801D7974u /* 0 or 1: the drawing buffer */
#define HW_OT            0x801D78F8u /* pointer to the ordering table being filled */
#define HW_OT_BASE       0x7Cu       /* every effect of the alpha: entry = OT + 0x7C + 4 * (depth / 8), depth / 8 in */
#define HW_OT_FIRST      0x31u       /* 0x31..0x3FF */
#define HW_OT_COUNT      0x3CFu
#define HW_PACKET        0x20u       /* POLY_FT3 */
#define HW_TPAGE         0x2Du       /* (832, 0), 4 bpp, additive */
#define HW_CLUT(side)    ((0x1F0u << 6) | ((side) ? 0x12u : 0x11u))
#define HW_V(side)       ((side) ? 0x80u : 0u)
#define HW_RTPT          0x4A280030u
#define HW_FLAGS         0x145Cu     /* sword flags: 1 and 0x10 the blades, 0x100 their trail */
#define HW_COSTUME       0x03u
#define HW_LINKS         16u
#define HW_TRAIL_PACKET  0x2Cu       /* draw mode + POLY_G4 */
#define HW_TRAIL_BYTES   (2u * 2u * HW_LINKS * HW_TRAIL_PACKET)
#define HW_WAVE_BYTES    (2u * 2u * HW_WAVES * HW_PACKET)
_Static_assert(HW_TRAIL_BYTES + HW_WAVE_BYTES <= HM_WAVES_BYTES, "packet area");

#define HW_CELL_U        48u
#define HW_CELL_V        32u
#define HW_SHEET_STRIDE  256u        /* GEF2.D: 128 halfwords wide */
#define HW_PALETTE_ROW   8u

typedef struct Wave {
    uint8_t phase;                   /* 0 = free, 1 rising, 2 closing */
    int32_t timer, goal, height, width;     /* height in 16.16 */
    int32_t x, z, angle;
} Wave;

typedef struct Trail {
    uint8_t phase;                   /* 0 = off, 1 following the blade, 2 shrinking */
    int32_t left;
    int16_t point[HW_LINKS + 1][2][3];      /* newest first: tip, base (world) */
} Trail;

static Trail s_trail[2][2];
static Wave s_wave[2][HW_WAVES];
static uint32_t s_seen[2], s_frame[2];
static uint8_t s_drawn[2];


void hayate_effects_clear(uint32_t side) {
    memset(s_wave[side], 0, sizeof(s_wave[side]));
    memset(s_trail[side], 0, sizeof(s_trail[side]));
    s_seen[side] = 0;
    s_drawn[side] = 0;
}

static uint32_t hw_rd32(const uint8_t* p) { uint32_t v; memcpy(&v, p, 4); return v; }
static uint32_t hw_rd16(const uint8_t* p) { uint16_t v; memcpy(&v, p, 2); return v; }

/* Once per PAC built: the wave's picture and palette into the slot's effect sheet. */
void hayate_effects_texture(Ex2Pac* pac) {
    Ex2Disc disc;
    const uint8_t *sheet, *pal;
    uint32_t sheet_size, pal_size;
    const uint32_t sec = hw_rd32(pac->data + 16), end = hw_rd32(pac->data + 20);
    if (!xc_ex2_disc(&disc) || !ex2_find_file(&disc, "MOG16/GEF2.D", &sheet, &sheet_size) ||
        !ex2_find_file(&disc, "MOG16/GAME.PAL", &pal, &pal_size) || sheet_size < 0x10000u ||
        pal_size < (HW_PALETTE_ROW + 1) * 512 || end > pac->size || sec + 64 > end) {
        psx_mod_counter_add("hayate.waves_no_texture", 1);
        return;
    }
    uint8_t* tim = pac->data + sec;
    const uint32_t clut = hw_rd32(tim + 8), img = 8 + clut;
    if (hw_rd32(tim) != 0x10 || hw_rd32(tim + 4) != 8 || clut != 12 + 3 * 32 || sec + img + 12 > end ||
        hw_rd16(tim + img + 8) != 64 || hw_rd16(tim + img + 10) < 16 || sec + img + 12 + 16 * 128 > end) {
        psx_mod_counter_add("hayate.waves_no_texture", 1);
        return;
    }
    memcpy(tim + 20, pal + HW_PALETTE_ROW * 512, 32);
    for (uint32_t row = 0; row < 16; ++row)
        memcpy(tim + img + 12 + row * 128, sheet + (HW_CELL_V + row) * HW_SHEET_STRIDE + HW_CELL_U / 2, 8);
}

static void hw_step(Wave* w) {
    if (w->phase == 1) {
        w->height += ((w->goal << 16) - w->height) >> 2;
        if (--w->timer == 0) { w->timer = 20; w->phase = 2; }
    } else if (w->phase == 2) {
        w->height += (0x10000 - w->height) >> 2;
        w->width += -w->width >> 3;
        if (--w->timer == 0) w->phase = 0;
    }
}

/* The routine asks for one wave every three ticks; the position is the EX2's: ahead of him by 0x1800 + n * step. */
static void hw_spawn(uint32_t side, uint32_t fighter, uint32_t n) {
    static const int32_t step[3] = {0x400, 0x580, 0x700};
    uint32_t strength = psx_mod_read_byte(fighter + HW_STRENGTH);
    if (strength > 2) strength = 2;
    Wave* w = &s_wave[side][n % HW_WAVES];
    const int32_t angle = (int16_t)psx_mod_read_half(fighter + HW_ANGLE);
    const float turn = (float)angle * 6.28318530718f / 4096.0f;
    const float ahead = (float)(0x1800 + (int32_t)n * step[strength]) / 16.0f;
    w->x = ((int32_t)psx_mod_read_word(fighter + HW_POS_X) >> 16) - (int32_t)(sinf(turn) * ahead);
    w->z = ((int32_t)psx_mod_read_word(fighter + HW_POS_Z) >> 16) - (int32_t)(cosf(turn) * ahead);
    w->angle = angle;
    w->goal = 60 + 30 * (int32_t)n + 50 * (int32_t)strength;
    w->height = 0x5C << 16;
    w->width = 100;
    w->timer = 10;
    w->phase = 1;
    psx_mod_counter_add("hayate.waves", 1);
}

/* --- drawing -------------------------------------------------------------- */

typedef struct Scene {
    struct CPUState gte;             /* a copy with the game's projection: its own GTE registers are not touched */
    int32_t cam[3][3], tr[3];        /* world -> camera */
    uint32_t buffer, ot, area;
} Scene;

static void hw_scene(Scene* s, const struct CPUState* cpu, uint32_t side) {
    s->gte = *cpu;
    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) s->cam[r][c] = (int16_t)psx_mod_read_half(HW_CAMERA + 2 * (3 * r + c));
        s->tr[r] = (int32_t)psx_mod_read_word(HW_CAMERA + 0x14 + 4 * r);
    }
    s->buffer = psx_mod_read_word(HW_BUFFER) & 1u;
    s->ot = psx_mod_read_word(HW_OT);
    s->area = HM_WAVES_AREA + (es_ovl_base[side] - es_ovl_base[0]);
}

/* GTE matrix of a model turned by `angle` around the vertical and put at (x, 0, z). */
static void hw_place(Scene* s, int32_t angle, int32_t x, int32_t z) {
    const float turn = (float)angle * 6.28318530718f / 4096.0f, sn = sinf(turn), cs = cosf(turn);
    int32_t m[9];
    for (int r = 0; r < 3; ++r) {
        m[3 * r] = (int32_t)lrintf((float)s->cam[r][0] * cs - (float)s->cam[r][2] * sn);
        m[3 * r + 1] = s->cam[r][1];
        m[3 * r + 2] = (int32_t)lrintf((float)s->cam[r][0] * sn + (float)s->cam[r][2] * cs);
        s->gte.gte_ctrl[5 + r] = (uint32_t)(s->tr[r] + ((s->cam[r][0] * x + s->cam[r][2] * z) >> 12));
    }
    for (int k = 0; k < 4; ++k) s->gte.gte_ctrl[k] = ((uint32_t)m[2 * k] & 0xFFFFu) | ((uint32_t)m[2 * k + 1] << 16);
    s->gte.gte_ctrl[4] = (uint32_t)m[8];
}

/* Three points through the GTE; returns their depth, 0 = behind the camera. */
static uint32_t hw_project(Scene* s, const int32_t v[3][3], uint32_t xy[3]) {
    for (int i = 0; i < 3; ++i) {
        s->gte.gte_data[2 * i] = ((uint32_t)v[i][0] & 0xFFFFu) | ((uint32_t)v[i][1] << 16);
        s->gte.gte_data[2 * i + 1] = (uint32_t)v[i][2] & 0xFFFFu;
    }
    gte_execute(&s->gte, HW_RTPT);
    uint32_t depth = 0;
    for (int i = 0; i < 3; ++i) {
        const uint32_t sz = s->gte.gte_data[17 + i] & 0xFFFFu;
        if (!sz) return 0;
        depth += sz;
        xy[i] = s->gte.gte_data[12 + i];
    }
    return depth / 3;
}

/* Writes a packet and links it where the alpha's effects of that depth go. */
static void hw_emit(const Scene* s, uint32_t side, uint32_t at, uint32_t depth, uint32_t* packet, uint32_t words) {
    const uint32_t slot = depth >> 3;
    if (slot - HW_OT_FIRST >= HW_OT_COUNT) return;
    const uint32_t entry = s->ot + HW_OT_BASE + 4 * slot, link = psx_mod_read_word(entry);
    packet[0] = (link & 0x00FFFFFFu) | ((words - 1) << 24);
    for (uint32_t k = 0; k < words; ++k) es_store(side, at + 4 * k, packet[k]);
    psx_mod_write_word(entry, (link & 0xFF000000u) | (at & 0x00FFFFFFu));
}

static void hw_draw_wave(Scene* s, uint32_t side, uint32_t index) {
    const Wave* w = &s_wave[side][index];
    const int32_t h = w->height >> 16;
    hw_place(s, w->angle + 0x400, w->x, w->z);
    for (uint32_t half = 0; half < 2; ++half) {
        const int32_t k = half ? 1 : -1;
        const int32_t v[3][3] = {{-350, -h, 3 * k * w->width}, {-300, 0, k * w->width}, {0, 0, 0}};
        uint32_t xy[3];
        const uint32_t depth = hw_project(s, v, xy), v0 = HW_V(side);
        if (!depth) continue;
        uint32_t packet[8] = {0, 0x26606060u, xy[0], (HW_CLUT(side) << 16) | (v0 << 8), xy[1],
                              (HW_TPAGE << 16) | (v0 << 8) | 15u, xy[2], (v0 + 15u) << 8};
        hw_emit(s, side, s->area + HW_TRAIL_BYTES + HW_PACKET * (s->buffer * 2 * HW_WAVES + 2 * index + half), depth, packet, 8);
    }
}

/* --- trail ---------------------------------------------------------------- */

static void hw_blade(uint32_t fighter, uint32_t blade, int16_t out[2][3]) {
    static const int32_t at[2][3] = {{-13, 313, 0}, {-7, 33, 3}};     /* tip and base in the hand's space */
    const uint32_t rec = fighter + 0x1FCu + 0xC0u * (blade ? 11u : 7u);
    for (int p = 0; p < 2; ++p)
        for (int r = 0; r < 3; ++r) {
            int32_t sum = 0;
            for (int c = 0; c < 3; ++c) sum += (int16_t)psx_mod_read_half(rec + 0x48u + 2u * (uint32_t)(3 * r + c)) * at[p][c];
            out[p][r] = (int16_t)((int32_t)psx_mod_read_word(rec + 0x5Cu + 4u * (uint32_t)r) + (sum >> 12));
        }
}

static void hw_trail_step(Trail* t, uint32_t fighter, uint32_t blade, int on, uint32_t passed) {
    if (on && t->phase != 1) {
        hw_blade(fighter, blade, t->point[0]);
        for (uint32_t i = 1; i <= HW_LINKS; ++i) memcpy(t->point[i], t->point[0], sizeof(t->point[0]));
        t->phase = 1;
        return;
    }
    if (!on && t->phase == 1) {
        t->phase = 2;
        t->left = HW_LINKS;
    }
    if (!t->phase || !passed) return;
    memmove(t->point[1], t->point[0], HW_LINKS * sizeof(t->point[0]));
    if (t->phase == 1) hw_blade(fighter, blade, t->point[0]);
    else if ((t->left -= (int32_t)passed) <= 0) t->phase = 0;
}

static void hw_draw_trail(Scene* s, uint32_t side, uint32_t fighter, uint32_t blade) {
    static const uint8_t shift[3][3] = {{0, 2, 3}, {3, 3, 0}, {0, 0, 3}};     /* r, g, b per costume */
    const Trail* t = &s_trail[side][blade];
    const uint32_t costume = psx_mod_read_byte(fighter + HW_COSTUME);
    const uint8_t* sh = shift[costume < 3 ? costume : 0];
    hw_place(s, 0, 0, 0);
    for (uint32_t i = 0; i < HW_LINKS; ++i) {
        const int16_t (*p)[2][3] = &t->point[i];
        if (!memcmp(p[0], p[1], sizeof(p[0]))) continue;
        const int32_t a[3][3] = {{p[0][0][0], p[0][0][1], p[0][0][2]}, {p[0][1][0], p[0][1][1], p[0][1][2]},
                                 {p[1][0][0], p[1][0][1], p[1][0][2]}};
        const int32_t b[3][3] = {{p[1][1][0], p[1][1][1], p[1][1][2]}, {p[1][1][0], p[1][1][1], p[1][1][2]},
                                 {p[1][1][0], p[1][1][1], p[1][1][2]}};
        uint32_t xy[3], last[3], rgb[4];
        const uint32_t depth = hw_project(s, a, xy);
        if (!depth || !hw_project(s, b, last)) continue;
        for (uint32_t v = 0; v < 4; ++v) {          /* tip bright, base half; the second buffer half of that, like the EX2 */
            const uint32_t level = 15u * (HW_LINKS - i - (v >> 1)), down = (v & 1u) + s->buffer;
            rgb[v] = (level >> (sh[0] + down)) | ((level >> (sh[1] + down)) << 8) | ((level >> (sh[2] + down)) << 16);
        }
        uint32_t packet[10] = {0, 0xE1000220u, 0x3A000000u | rgb[0], xy[0], rgb[1], xy[1], rgb[2], xy[2], rgb[3], last[0]};
        hw_emit(s, side, s->area + HW_TRAIL_PACKET * ((s->buffer * 2 + blade) * HW_LINKS + i), depth, packet, 10);
    }
}

/* --- skirt ---------------------------------------------------------------- */

/* The entry where the body draw (0x8010D090) linked a quad of the bone just drawn, by the same steps; 0 = not drawn. */
static uint32_t hw_quad_entry(struct CPUState* gte, uint32_t poly) {
    for (uint32_t i = 0; i < 6; ++i) gte->gte_data[i] = psx_mod_read_word(poly + 0x0Cu + 4u * i);
    gte_execute(gte, HW_RTPT);
    const uint32_t flags = gte->gte_ctrl[31];
    gte_execute(gte, HW_NCLIP);
    if ((int32_t)gte->gte_data[24] <= 0 || (flags & 0x60000u)) return 0;
    gte->gte_data[0] = psx_mod_read_word(poly + 0x24u);
    gte->gte_data[1] = psx_mod_read_word(poly + 0x28u);
    gte_execute(gte, HW_RTPS);
    gte_execute(gte, HW_AVSZ4);
    const uint32_t slot = (gte->gte_data[7] & 0xFFFFu) >> 1;
    return slot < 0x400u ? psx_mod_read_word(HW_OT) + HW_BODY_OT + 4u * slot : 0;
}

static void hw_nearer(uint32_t entry, uint32_t packet) {
    const uint32_t first = psx_mod_read_word(HW_OT) + HW_BODY_OT;
    uint32_t at = entry;
    packet &= 0x00FFFFFFu;
    for (uint32_t n = 0; n < 256u; ++n) {                /* who points to it: the entry, or a packet linked after it */
        const uint32_t link = psx_mod_read_word(at);
        if ((link & 0x00FFFFFFu) == packet) {
            const uint32_t tag = psx_mod_read_word(packet | 0x80000000u);
            const uint32_t to = entry - first >= 4u * HW_SKIRT_NEARER ? entry - 4u * HW_SKIRT_NEARER : first;
            psx_mod_write_word(at, (link & 0xFF000000u) | (tag & 0x00FFFFFFu));
            const uint32_t head = psx_mod_read_word(to);
            psx_mod_write_word(packet | 0x80000000u, (tag & 0xFF000000u) | (head & 0x00FFFFFFu));
            psx_mod_write_word(to, (head & 0xFF000000u) | packet);
            return;
        }
        if ((link & 0x00FFFFFFu) >= 0x00200000u) break;                         /* the end of the table */
        at = (link & 0x00FFFFFFu) | 0x80000000u;
    }
    psx_mod_counter_add("hayate.skirt_lost", 1);
}

/* After the draw of a bone (`bone`: its index, `mesh`: its polygons, `packets`: their packets); its matrix is still in the GTE. */
void hayate_effects_skirt(struct CPUState* cpu, uint32_t bone, uint32_t mesh, uint32_t packets) {
    static struct CPUState gte;
    static const uint16_t group[4][3] = {{0x24, 0x2C, 64}, {0x2C, 0x34, 80}, {0x34, 0x3C, 80}, {0x3C, 0x4C, 104}};
    if (bone != HW_PELVIS || !mesh) return;
    for (uint32_t g = 0; g < 4; ++g) {                   /* the codes the converter writes: bytes per polygon and of its two packets */
        const uint32_t head = psx_mod_read_word(mesh), count = head & 0xFFFFu;
        if (head >> 16 != group[g][0]) continue;
        mesh += 4;
        if (group[g][0] == 0x3Cu) {
            const uint32_t half = psx_mod_read_word(HW_BUFFER) ? 0x34u : 0u;
            gte = *cpu;
            for (uint32_t i = 0; i < count; ++i) {
                const uint32_t poly = mesh + 0x4Cu * i;
                if (((psx_mod_read_word(poly) >> 16) & 0x3Fu) != HW_SKIRT_PALETTE) continue;
                const uint32_t entry = hw_quad_entry(&gte, poly);
                if (entry) hw_nearer(entry, packets + 104u * i + half);
            }
            return;
        }
        mesh += count * group[g][1];
        packets += count * group[g][2];
    }
}

/* Before his body is drawn. `now` counts vblanks. */
void hayate_effects_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now) {
    static Scene scene;
    Wave* waves = s_wave[side];
    uint32_t passed = now - s_frame[side];
    if (!passed && s_drawn[side]) return;                /* drawn twice in a frame: a packet can be linked only once */
    s_frame[side] = now;
    if (passed > 30) {                                   /* new fight */
        hayate_effects_clear(side);
        passed = 0;
    }
    s_drawn[side] = 1;
    if (psx_mod_read_byte(HW_PAUSED)) passed = 0;
    for (uint32_t n = 0; n < passed; ++n)
        for (uint32_t i = 0; i < HW_WAVES; ++i) hw_step(&waves[i]);
    const int slashing = psx_mod_read_byte(fighter + HW_MODE) == HW_SPECIAL && psx_mod_read_byte(fighter + HW_STATE) == 1;
    const uint32_t asked = slashing ? psx_mod_read_word(fighter + HW_COUNT) : 0;
    if (asked < s_seen[side] || asked > HW_WAVES) s_seen[side] = 0;
    if (asked <= HW_WAVES)
        for (; s_seen[side] < asked; ++s_seen[side]) hw_spawn(side, fighter, s_seen[side]);
    const uint32_t flags = psx_mod_read_word(fighter + HW_FLAGS);
    int any = 0;
    for (uint32_t b = 0; b < 2; ++b) {
        hw_trail_step(&s_trail[side][b], fighter, b, (flags & 0x100u) && (flags & (b ? 0x10u : 1u)), passed);
        any |= s_trail[side][b].phase;
    }
    for (uint32_t i = 0; i < HW_WAVES; ++i) any |= waves[i].phase;
    if (!any) return;
    hw_scene(&scene, cpu, side);
    for (uint32_t i = 0; i < HW_WAVES; ++i)
        if (waves[i].phase) hw_draw_wave(&scene, side, i);
    for (uint32_t b = 0; b < 2; ++b)
        if (s_trail[side][b].phase) hw_draw_trail(&scene, side, fighter, b);
}
