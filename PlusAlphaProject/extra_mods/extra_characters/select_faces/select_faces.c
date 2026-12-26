/* Versus select screen: face and name of the extra fighters (select_faces_recipe.h, tools/select_faces_recipe.py;
 * counters faces.sent, faces.names_sent, faces.failed). The panel of each side is rebuilt every frame by 0x8017A79C: the
 * face is a 48x30 POLY_FT4 (0x8017AD40) and the name a 20-line one (0x8017AFE0), both of a texture atlas. While the side
 * shows a variant (extra_characters.c) this file sends its face and name to a free corner of the VRAM and points the two
 * packets there; otherwise the packets go back to the stock page. The cell in the grid keeps the stock face.
 * Part of the Extra Characters plugin; registered and reset from extra_characters.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "../extra_characters.h"
#include "select_faces_recipe.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define SF_SITE_NAME     0x8017ACDCu /* lui v1,0x801D: right after the name packet was filled; s2 = panel, s6 = side */
#define SF_WORD_NAME     0x3C03801Du
#define SF_BUFFER        0x801D7974u /* drawing buffer in use, 0 or 1 */
#define SF_PANEL_NAME    0x24u       /* panel: name packets, one per buffer */
#define SF_PANEL_FACE    0x74u       /* panel: face packets */
#define SF_PACKET        40u         /* POLY_FT4 */
#define SF_TPAGE         0x16u

/* A corner of 64x48 halfwords per side, not read by the select screen: (832,464) is below the HUD atlas, which the game
 * does not send again (it ends at 463); (960,464) belongs to section 7 of TEX/EFFT.PAC, sent again before every fight.
 * The face is 15-bit color with one column of padding on each side; the name is 4 bpp in the font's own palette. */
#define SF_VRAM_Y        464u
#define SF_FACE_V        208u        /* SF_VRAM_Y within the texture page */
#define SF_NAME_V        (SF_FACE_V + SF_FACE_H)
#define SF_FACE_PITCH    (SF_FACE_W + 2u)
#define SF_NAME_PITCH    (SF_NAME_W / 2u)
#define SF_PAGE(side)    ((side) ? 15u : 13u)
#define SF_SCRATCH       0x8004E800u /* side 1's fighter PAC: data, not in use here; borrowed for the upload and put back */
_Static_assert(SF_NAME_V + SF_NAME_ROWS <= 255u, "v is a byte");

static uint8_t s_sf_sent[2];         /* variant whose art is in the side's corner */
static uint8_t s_sf_ok[2][2];        /* side: face and name arrived */
static uint32_t s_sf_seen[2];        /* vblank of the last frame with the art */
/* Stock texture page of the face and of the name packets. The initial values are the screen's own: a state saved with an
 * extra on the panel and loaded in a new process brings packets that already point at our corner. */
static uint16_t s_sf_stock[2] = {0x18u, 0x1Bu};

static uint8_t* sf_file(const char* path, uint32_t want) {
    uint32_t got = 0;
    uint8_t* p = (uint8_t*)malloc(want);
    if (p && (!psx_mod_read_disc_file(path, p, want, &got) || got != want)) { free(p); p = NULL; }
    return p;
}

static uint32_t sf_half(const uint8_t* p) { return p[0] | (uint32_t)p[1] << 8; }

/* The starting face, from the player's discs: Sakura's darkened, or the EX2's 36x36 thumbnail resampled. */
static int sf_base(uint32_t who, uint16_t* out) {
    if (who == SF_ESAKU) {
        uint8_t* d = sf_file(SF_SAKURA_FILE, SF_SAKURA_SIZE);
        if (!d) return 0;
        for (uint32_t i = 0; i < SF_FACE_W * SF_FACE_H; ++i) {
            const uint32_t x = i % SF_FACE_W, b = d[SF_SAKURA_CELL + i / SF_FACE_W * SF_SAKURA_STRIDE + x / 2u];
            const uint32_t c = sf_half(d + SF_SAKURA_CLUT + 2u * (x & 1u ? b >> 4 : b & 15u));
            out[i] = (uint16_t)(0x8000u | (c & 31u) * 3u / 4u | ((c >> 5 & 31u) * 5u / 8u) << 5 | ((c >> 10 & 31u) * 3u / 4u) << 10);
        }
        free(d);
        return 1;
    }
    Ex2Disc disc;
    const uint8_t* d = NULL;
    uint32_t size = 0;
    if (!xc_ex2_disc(&disc) || !ex2_find_file(&disc, SF_EX2_FILE, &d, &size) || size != SF_EX2_SIZE) return 0;
    for (uint32_t i = 0; i < SF_FACE_W * SF_FACE_H; ++i) {
        const uint32_t x = i % SF_FACE_W, y = i / SF_FACE_W;
        uint32_t sum[3] = {0, 0, 0};
        for (uint32_t sy = 6u * y; sy < 6u * y + 6u; ++sy)
            for (uint32_t sx = 3u * x; sx < 3u * x + 3u; ++sx) {
                const uint32_t at = (sf_ex2_cell[who][1] + sy / 5u) * SF_EX2_STRIDE + sf_ex2_cell[who][0] + sx / 4u;
                const uint32_t c = sf_half(d + SF_EX2_CLUT + 2u * d[SF_EX2_PIXELS + at]);
                for (uint32_t k = 0; k < 3; ++k) sum[k] += c >> 5u * k & 31u;
            }
        out[i] = (uint16_t)(0x8000u | (sum[0] + 9u) / 18u | (sum[1] + 9u) / 18u << 5 | (sum[2] + 9u) / 18u << 10);
    }
    return 1;
}

static int sf_send(uint32_t x, uint32_t y, uint32_t w, uint32_t h, const void* data) {
    static uint8_t saved[SF_FACE_PITCH * SF_FACE_H * 2u];
    const uint32_t bytes = w * h * 2u;
    if (bytes > sizeof(saved)) return 0;
    for (uint32_t i = 0; i < bytes; ++i) saved[i] = psx_mod_read_byte(SF_SCRATCH + i);
    const int ok = psx_mod_host_write_ram(SF_SCRATCH, data, bytes) && psx_mod_psyq_load_image(x, y, w, h, SF_SCRATCH);
    (void)psx_mod_host_write_ram(SF_SCRATCH, saved, bytes);
    return ok;
}

static int sf_face(uint32_t side, uint32_t who) {
    uint16_t px[SF_FACE_W * SF_FACE_H], out[SF_FACE_PITCH * SF_FACE_H];
    if (!sf_base(who, px)) return 0;
    for (uint32_t i = 0; i < sf_edits[who].count; ++i)
        px[sf_edits[who].edit[i].at] = (uint16_t)(0x8000u | sf_edits[who].edit[i].color);
    for (uint32_t y = 0; y < SF_FACE_H; ++y) {
        uint16_t* row = out + y * SF_FACE_PITCH;
        memcpy(row + 1, px + y * SF_FACE_W, SF_FACE_W * 2u);
        row[0] = row[1];
        row[SF_FACE_W + 1u] = row[SF_FACE_W];
    }
    return sf_send(SF_PAGE(side) * 64u, SF_VRAM_Y, SF_FACE_PITCH, SF_FACE_H, out);
}

/* Color index of a letter's column x, row r: from the font on the player's disc, or from the project's own drawing for
 * the letters that font does not have. */
static uint8_t sf_ink(const uint8_t* font, const SfGlyph* g, uint32_t x, uint32_t r) {
    if (g->art) return g->art[r][x];
    const uint32_t u = g->u + x, b = font[SF_FONT_PIXELS + (g->v + SF_ROW0 + r) * 128u + u / 2u];
    return (uint8_t)(u & 1u ? b >> 4 : b & 15u);
}

/* The name in the letters of the screen's own font. */
static int sf_name(uint32_t side, uint32_t who) {
    uint8_t px[SF_NAME_ROWS][SF_NAME_W], out[SF_NAME_ROWS * SF_NAME_PITCH];
    uint8_t* font = sf_file(SF_FONT_FILE, SF_FONT_SIZE);
    const SfName* name = &sf_names[who];
    if (!font) return 0;
    memset(px, 0, sizeof(px));
    for (uint32_t n = 0; n < name->count; ++n) {
        const SfGlyph* g = &sf_glyphs[name->item[n].glyph];
        for (uint32_t r = 0; r < SF_GLYPH_ROWS; ++r)
            for (int32_t x = g->span[r][0]; x < g->span[r][1]; ++x) {
                const uint8_t k = sf_ink(font, g, (uint32_t)x, r);
                const int32_t to = x + name->item[n].dx;
                if (k >= SF_INK && to >= 0 && to < name->width && k > px[r][to]) px[r][to] = k;
            }
    }
    free(font);
    for (int32_t r = SF_NAME_ROWS - 1; r >= 0; --r)          /* the shadow: 1 left and up, 2 right and down */
        for (int32_t x = 0; x < name->width; ++x) {
            if (px[r][x]) continue;
            for (int32_t q = r - 2; q <= r + 1; ++q)
                for (int32_t s = x - 2; s <= x + 1; ++s)
                    if (q >= 0 && q < SF_NAME_ROWS && s >= 0 && s < name->width && px[q][s] >= SF_INK) px[r][x] = 1;
        }
    for (uint32_t i = 0; i < sizeof(out); ++i) {
        const uint8_t* p = &px[i / SF_NAME_PITCH][i % SF_NAME_PITCH * 2u];
        out[i] = (uint8_t)(p[0] | p[1] << 4);
    }
    return sf_send(SF_PAGE(side) * 64u, SF_VRAM_Y + SF_FACE_H, SF_NAME_W / 4u, SF_NAME_ROWS, out);
}

static void sf_prepare(uint32_t side, uint8_t variant) {
    const uint32_t who = variant - 1u;
    if (s_sf_sent[side] != variant || xc_vblanks - s_sf_seen[side] > 8u) {   /* another fighter, or the screen was left */
        s_sf_ok[side][0] = (uint8_t)sf_face(side, who);
        s_sf_ok[side][1] = (uint8_t)sf_name(side, who);
        s_sf_sent[side] = variant;
        if (s_sf_ok[side][0]) psx_mod_counter_add("faces.sent", 1);
        if (s_sf_ok[side][1]) psx_mod_counter_add("faces.names_sent", 1);
        if (!s_sf_ok[side][0] || !s_sf_ok[side][1]) psx_mod_counter_add("faces.failed", 1);
    }
    s_sf_seen[side] = xc_vblanks;
}

/* Texture page of the packet: ours or, when the side has no variant, the stock one again. */
static void sf_page(uint32_t packet, uint32_t side, uint32_t kind, int ours, uint32_t mode) {
    const uint16_t page = psx_mod_read_half(packet + SF_TPAGE);
    const uint16_t mine = (uint16_t)(mode << 7 | 0x10u | SF_PAGE(side));
    if ((page & 0x19Fu) != mine) s_sf_stock[kind] = page;
    if (ours) psx_mod_write_half(packet + SF_TPAGE, (uint16_t)(mine | (s_sf_stock[kind] & 0x60u)));
    else if ((page & 0x19Fu) == mine) psx_mod_write_half(packet + SF_TPAGE, s_sf_stock[kind]);
}

static void sf_uv(uint32_t packet, uint32_t left, uint32_t top, uint32_t right, uint32_t bottom) {
    for (uint32_t i = 0; i < 4; ++i) {
        psx_mod_write_byte(packet + 0x0Cu + 8u * i, (uint8_t)(i & 2u ? right : left));
        psx_mod_write_byte(packet + 0x0Du + 8u * i, (uint8_t)(i & 1u ? bottom : top));
    }
}

static uint32_t sf_packet(uint32_t panel, uint32_t offset) {
    return panel + offset + (psx_mod_read_word(SF_BUFFER) & 1u) * SF_PACKET;
}

/* From the cursor hook (0x8017AC60), right after the face packet was filled. `variant`: XC_NONE = stock face. */
void select_faces_face(uint32_t panel, uint32_t side, uint8_t variant) {
    const uint32_t packet = sf_packet(panel, SF_PANEL_FACE);
    if (variant > SF_COUNT) return;
    if (variant) sf_prepare(side, variant);
    const int ours = variant && s_sf_ok[side][0];
    sf_page(packet, side, 0, ours, 2u);
    if (!ours) return;
    if (psx_mod_read_byte(packet + 0x0Cu) > psx_mod_read_byte(packet + 0x1Cu))   /* side 1 is mirrored */
        sf_uv(packet, SF_FACE_W, SF_FACE_V, 0, SF_FACE_V + SF_FACE_H);
    else
        sf_uv(packet, 1, SF_FACE_V, SF_FACE_W + 1u, SF_FACE_V + SF_FACE_H);
}

static void sf_name_site(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[22];
    (void)address;
    if (side >= 2) return;
    const uint8_t variant = xc_shown(side);
    const uint32_t packet = sf_packet(cpu->gpr[18], SF_PANEL_NAME);
    if (variant > SF_COUNT) return;
    if (variant) sf_prepare(side, variant);
    const int ours = variant && s_sf_ok[side][1];
    sf_page(packet, side, 1, ours, 0);
    if (!ours) return;
    const int32_t width = sf_names[variant - 1u].width;
    const int32_t x0 = (int16_t)psx_mod_read_half(packet + 0x08u), x1 = (int16_t)psx_mod_read_half(packet + 0x18u);
    const uint32_t y = psx_mod_read_half(packet + 0x0Au) + SF_ROW0;
    const int32_t left = (x0 + x1 - width) / 2;
    for (uint32_t i = 0; i < 4; ++i) {
        psx_mod_write_half(packet + 0x08u + 8u * i, (uint16_t)(i & 2u ? left + width : left));
        psx_mod_write_half(packet + 0x0Au + 8u * i, (uint16_t)(i & 1u ? y + SF_NAME_ROWS : y));
    }
    sf_uv(packet, 0, SF_NAME_V, (uint32_t)width, SF_NAME_V + SF_NAME_ROWS);
}

void select_faces_reset(void) {
    memset(s_sf_sent, 0, sizeof(s_sf_sent));
    memset(s_sf_ok, 0, sizeof(s_sf_ok));
}

void select_faces_register(const char* id) {
    xc_site(id, SF_SITE_NAME, SF_WORD_NAME, sf_name_site);
}
