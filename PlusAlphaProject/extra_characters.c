/* Extra Characters (offline Versus only).
 *
 * Extra fighters picked like the game's own hidden variants: hold Select on a
 * fighter's cell (the cursor turns yellow) and confirm with any button. A
 * variant keeps the cell's fighter id, so stage, music, voice, portrait and
 * name stay the cell fighter's; the plugin remembers the choice per side and
 * changes what the game loaded for that side only.
 *
 * Sagat (Select on Ryu, id 0x0C): first fighter imported from Street Fighter
 * EX2 Plus (docs/IMPORTAR_LUTADOR_EX2.md). Needs the player's own EX2 disc,
 * the feature's optional verified resource "ex2-disc"; without it Ryu offers
 * no variant. Right after Ryu's PAC is read, the side's PAC is replaced by one
 * built from Ryu's (animations, boxes, effects) with Sagat's mesh, texture and
 * bone lengths (ex2_fighter.c); when the fighter is set up, the skeleton
 * pointer of that side is moved to Sagat's bone lengths. Moves stay Ryu's,
 * except the two throws: right after the fighter overlay is read, Sagat's
 * punch and kick throws, translated from the EX2 overlay into the alpha's MIPS
 * (tools/sagat_throw_recipe.py), are written into the free tail of Ryu's
 * overlay window and the two throw entries of the overlay's dispatch table
 * point to them (sagat_throw_recipe.h; counters sagat.throw_patched,
 * sagat.throw_guard, sagat.throw_mismatch). The same step writes his five
 * special moves (tools/sagat_special_recipe.py): Tiger Shot 236+P, Ground
 * Tiger Shot 236+K, Tiger Blow 623+P, Tiger Crush 623+K and Tiger Fake 421+P,
 * translated from the EX2 overlay, behind a wrapper of Ryu's decision routine
 * and five entries of the state dispatch table (sagat_special_recipe.h;
 * counters sagat.specials_patched, sagat.specials_guard,
 * sagat.specials_mismatch). The Tiger Shot ball is born and
 * drawn at Sagat's fist height; two single words of Ryu's fireball routine
 * (the waiting-phase y and the launch-time draw offset) become nops, guarded
 * like every other patch. The same step then writes his Guard Break, Tiger
 * Cannon (236236+P), Tiger Raid (214214+K) and Tiger Cyclone (236236+K)
 * (tools/sagat_super_recipe.py): four state dispatch entries (Ryu's Guard
 * Break, Shinku-Hadou-Ken and the two Shinku-Tatsumaki states 6 and 7), one
 * word that switches off Ryu's air Shinku-Tatsumaki command (so state 6 is only
 * the Raid), and one word of the specials' decision wrapper, which then also
 * tests the 236236+K command. The Raid and the Cyclone and their EX2 data live
 * in a second block inside the dead area of Evil Ryu's code (0x80046C20..
 * 0x8004796F, +0x49A00 on side 2: only Evil's dispatch entries and jump table
 * pointed there), guarded by a hash of the original words (sagat_super_recipe.h;
 * counters sagat.supers_patched, sagat.supers_guard, sagat.supers_mismatch).
 * Ryu's own Shinku-Hadou-Ken and Guard Break decisions are unchanged.
 * Two more single-word patches in Ryu's overlay let the Tiger Shot leave while
 * a Tiger Cannon is alive (the "one ball at a time" rule only refuses a second
 * Tiger Shot). The ball x ball pass (0x80122404, called at 0x80122900) gets
 * the EX2 "shock sphere" of his balls through two instruction hooks that
 * switch the ball's y and radius for the duration of that call and restore them
 * right after (sagat_ball_shock.h; counter sagat.ball_shock).
 * Voices (sagat_voice_recipe.h, tools/sagat_voice_recipe.py; counters sagat.voice_*): right after
 * the sound bank loader (0x80168348) reads the side's file, his EX2 bank (PLSND/P16S.PAC) replaces
 * Ryu's; his voice and pain lines (read from the EX2 executable) go after the supers' block and
 * three instruction hooks use them only on his side: the bank itself (0x801683D8), the voice
 * function's lines pointer (0x801687A8) and the pain function's table base (0x80168A4C). The
 * recipes ask in EX2 indices; what Ryu's code still asks (the victory routine and three executable
 * routines) is mapped by return address and index, and the standing HP/HK and jumping MK get the
 * EX2 voice from one more block and one overlay word.
 *
 * Fight HUD names (fighter_names_recipe.h, tools/fighter_names_recipe.py; counters names.sagat, names.esaku,
 * names.eryu, names.upload_failed): the HUD init (0x80111DBC) copies the name sprite's u/v from the table at
 * 0x801AFAF8 with four byte stores (0x80112374/0x80112398 side 1, 0x80112C44/0x80112C68 side 2). For Sagat's side,
 * Evil Sakura's side and Evil Ryu (id 0x12) the u store sends 48x8 art to a free cell of the atlas in VRAM
 * (cell (48,192) side 1, (144,200) side 2) and both stores point the sprite at it ("Sagat", "E.Saku", "E.Ryu").
 *
 * Evil Sakura (Select on Sakura, id 0x19):
 *
 *   - colors: right after the fighter PAC is read (before its texture goes to
 *     VRAM) the three costume palettes are replaced by darker ones and the
 *     eyes are filled with red, as Evil Ryu's are;
 *   - teleport: right after the fighter overlay is read, Evil Ryu's teleport
 *     (command tables, decision blocks, per-frame handler and the three
 *     animations) is copied from Ryu's files on the player's own disc into
 *     the unused tail of Sakura's overlay window and hooked into her code;
 *   - air Hadouken: in the same step, Akuma's Zanku Hadouken handler and
 *     animation are copied from Akuma's files and wired to a new air command
 *     (236+P while airborne). It throws Sakura's own small fireball, angled
 *     down like Akuma's, with her ground fireball's speed and lifetime. Some
 *     animation data goes into the parts of Sakura's PAC that held poses the
 *     variant no longer plays (listed in es_pac_free).
 *
 * Everything the plugin writes is listed in evil_sakura_recipe.h and
 * sagat_throw_recipe.h, sagat_special_recipe.h, sagat_super_recipe.h and
 * sagat_voice_recipe.h, generated and checked by tools/evil_sakura_recipe.py,
 * tools/sagat_throw_recipe.py, tools/sagat_special_recipe.py,
 * tools/sagat_super_recipe.py and tools/sagat_voice_recipe.py. The recipes hold positions,
 * sizes, CRCs and new words only; no game bytes are stored in the port.
 * Inactive plans (and online matches, where the mod plan is cleared) leave
 * the stock behavior. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "evil_sakura_recipe.h"
#include "fighter_names_recipe.h"
#include "ex2_fighter.h"
#include "sagat_special_recipe.h"
#include "sagat_super_recipe.h"
#include "sagat_ball_shock.h"
#include "sagat_throw_recipe.h"
#include "sagat_voice_recipe.h"

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define ES_MODE_ADDR     0x801DC9D0u /* game mode byte: 1 = Versus */
#define ES_MODE_VERSUS   1u
#define ES_SAKURA        0x19u
#define XC_RYU           0x0Cu
#define XC_SAGAT_EX2_ID  0x16u
#define XC_EX2_RESOURCE  "ex2-disc"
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
#define ES_PLAYER        0x801D4EA0u /* fighter struct, side 1; +2 = fighter id */
#define ES_PLAYER_STEP   0x1528u
#define ES_CELL          0x801DC9D1u /* + side: select-screen cell under the cursor */
#define ES_CELL_RANDOM   0x17u
#define ES_HOVER_ID      0x801D39C8u /* + side: fighter id under the cursor */
#define ES_PAD_HELD      0x801E9970u /* + 2 * pad: buttons held */
#define ES_PAD_SELECT    0x0100u

#define ES_SITE_HOVER    0x80178E38u /* sb v0,(at): hover id; s0 = side, s4 = pad */
#define ES_WORD_HOVER    0xA0220000u
#define ES_SITE_CONFIRM  0x80178EACu /* sb v1,(at): confirmed id; s0 = side, s4 = pad */
#define ES_WORD_CONFIRM  0xA0230000u
#define ES_SITE_CURSOR   0x8017AC60u /* lui v1: s1 = cursor color index, s6 = side */
#define ES_WORD_CURSOR   0x3C03801Du
#define ES_CURSOR_YELLOW 2u
#define ES_SITE_PAC1     0x8018E4F0u /* first instruction after the side 1 PAC read */
#define ES_SITE_PAC2     0x8018E5D0u /* same, side 2 */
#define ES_WORD_PAC      0x3C03801Du
#define ES_SITE_OVL      0x8018ED60u /* first instruction after the overlay read; s0 = fighter */
#define ES_WORD_OVL      0x0C064C9Bu

#define ES_OVL_WINDOW    0xB800u     /* overlay base .. fighter PAC base */
#define ES_OVL_SIZE      0x8000u     /* Sakura's overlay; the rest of the window is unused */
#define SG_OVL_READ      0x9800u     /* Ryu's overlay (0x95F0 bytes) as the game reads it: whole sectors */

static const uint32_t es_ovl_base[2] = {0x80043000u, 0x8008CA00u};
static const uint32_t es_pac_base[2] = {0x8004E800u, 0x80098200u};

enum { XC_NONE, XC_EVIL_SAKURA, XC_SAGAT };

static uint8_t s_hover[2];  /* variant under the cursor while Select is held (cursor color) */
static uint8_t s_final[2];  /* variant the side confirmed */
static uint8_t* s_src[ES_SRC_COUNT];
static Ex2Pac s_sagat[3];   /* Sagat's PAC per costume, built on first use */
static uint8_t s_sagat_failed;
static uint8_t s_sagat_side[2]; /* the side's PAC in RAM is Sagat's */
static int8_t s_fn_image[2] = {-1, -1};   /* image the side's fight HUD name sprite was swapped to (-1: stock) */
static Ex2Voice s_voice;          /* Sagat's voice lines (the bank pointer is only valid inside the bank hook) */
static uint8_t s_voice_failed;
static uint8_t s_voice_bank[2];   /* the side's sound bank in RAM is Sagat's */
static uint8_t s_voice_lines[2];  /* his lines and pain lines are in the side's overlay window */
static uint32_t s_voice_rng = 0x6D2B79F5u;
static uint8_t s_parent[32];     /* slot skeleton parents, 0xFF = root */
static uint32_t s_bones;

static uint32_t es_crc32(uint32_t crc, const uint8_t* p, uint32_t n) {
    crc = ~crc;
    while (n--) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static int es_versus(void) {
    return psx_mod_read_byte(ES_MODE_ADDR) == ES_MODE_VERSUS;
}

static int xc_ex2_disc(Ex2Disc* disc) {
    const uint8_t* bytes = NULL;
    uint64_t size = 0;
    if (!psx_mod_current_resource_bytes(XC_EX2_RESOURCE, &bytes, &size) || !bytes) return 0;
    if (disc) { disc->bytes = bytes; disc->size = size; }
    return 1;
}

/* The variant a cell's fighter id offers (Sagat only with the EX2 disc). */
static uint8_t xc_variant_of(uint32_t id) {
    if (id == ES_SAKURA) return XC_EVIL_SAKURA;
    if (id == XC_RYU && !s_sagat_failed && xc_ex2_disc(NULL)) return XC_SAGAT;
    return XC_NONE;
}

static uint32_t xc_id_of(uint8_t variant) {
    return variant == XC_EVIL_SAKURA ? ES_SAKURA : variant == XC_SAGAT ? XC_RYU : 0xFFu;
}

/* Select held by `pad` with the cursor of `side` resting on a cell with a variant. */
static uint8_t es_picking(uint32_t side, uint32_t pad, uint32_t id) {
    if (side >= 2 || pad >= 2 || !es_versus() ||
        psx_mod_read_byte(ES_CELL + side) == ES_CELL_RANDOM ||
        (psx_mod_read_half(ES_PAD_HELD + 2 * pad) & ES_PAD_SELECT) == 0)
        return XC_NONE;
    return xc_variant_of(id);
}

static int xc_loading(uint32_t side, uint8_t variant) {
    return side < 2 && s_final[side] == variant && es_versus() &&
           psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == xc_id_of(variant);
}

static int es_variant_loading(uint32_t side) {
    return xc_loading(side, XC_EVIL_SAKURA);
}

static void evil_sakura_activate(void) {
    memset(s_hover, 0, sizeof(s_hover));
    memset(s_final, 0, sizeof(s_final));
    memset(s_sagat_side, 0, sizeof(s_sagat_side));
    s_fn_image[0] = s_fn_image[1] = -1;
    for (int c = 0; c < 3; ++c) ex2_pac_free(&s_sagat[c]);   /* the donor may have changed */
    s_sagat_failed = 0;
}

/* --- select screen ------------------------------------------------------ */

static void evil_sakura_hover(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[16];
    (void)address;
    if (side < 2) s_hover[side] = es_picking(side, cpu->gpr[20], cpu->gpr[2] & 0xFFu);
}

static void evil_sakura_confirm(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[16];
    (void)address;
    if (side >= 2) return;
    s_final[side] = es_picking(side, cpu->gpr[20], cpu->gpr[3] & 0xFFu);
    s_hover[side] = s_final[side];
    if (s_final[side] == XC_EVIL_SAKURA) psx_mod_counter_add("evil_sakura.selected", 1);
    if (s_final[side] == XC_SAGAT) psx_mod_counter_add("sagat.selected", 1);
}

static void evil_sakura_cursor(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[22];
    (void)address;
    if (side < 2 && s_hover[side] && es_versus() &&
        psx_mod_read_byte(ES_HOVER_ID + side) == xc_id_of(s_hover[side]) &&
        psx_mod_read_byte(ES_CELL + side) != ES_CELL_RANDOM)
        cpu->gpr[17] = ES_CURSOR_YELLOW;
}

/* --- colors: fighter PAC, right after the read ---------------------------- */

static uint32_t es_ram_crc(uint32_t address, uint32_t bytes) {
    uint32_t crc = 0;
    for (uint32_t i = 0; i < bytes; ++i) {
        const uint8_t b = psx_mod_read_byte(address + i);
        crc = es_crc32(crc, &b, 1);
    }
    return crc;
}

static void es_apply_colors(uint32_t side) {
    const uint32_t base = es_pac_base[side];
    const uint32_t count = (uint32_t)(sizeof(es_pac_ops) / sizeof(es_pac_ops[0]));
    for (uint32_t i = 0; i < count; ++i) {      /* every palette is stock or already ours */
        const EsOp* op = &es_pac_ops[i];
        if (op->op != ES_OP_PAL) continue;
        const uint32_t now = es_ram_crc(base + op->a, op->b * 2);
        if (now != op->d &&
            now != es_crc32(0, (const uint8_t*)&es_colors[op->c], op->b * 2)) {
            psx_mod_counter_add("evil_sakura.colors_guard", 1);
            return;
        }
    }
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &es_pac_ops[i];
        if (op->op == ES_OP_PAL) {
            for (uint32_t k = 0; k < op->b; ++k)
                psx_mod_write_half(base + op->a + 2 * k, es_colors[op->c + k]);
        } else if (op->op == ES_OP_NIB) {       /* texels b..c of one row -> palette index d */
            for (uint32_t x = op->b; x <= op->c; ++x) {
                const uint32_t at = base + op->a + (x >> 1);
                const uint8_t old = psx_mod_read_byte(at);
                psx_mod_write_byte(at, (x & 1u) ? (uint8_t)((old & 0x0Fu) | (op->d << 4))
                                                : (uint8_t)((old & 0xF0u) | op->d));
            }
        }
    }
    psx_mod_counter_add("evil_sakura.colors_applied", 1);
}

static int es_load_sources(void);
static void sagat_apply_pac(uint32_t side);

static void xc_pac(uint32_t side) {
    s_sagat_side[side] = 0;
    if (es_variant_loading(side)) es_apply_colors(side);
    else if (xc_loading(side, XC_SAGAT)) sagat_apply_pac(side);
}

static void evil_sakura_pac1(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    xc_pac(0);
}

static void evil_sakura_pac2(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    xc_pac(1);
}

/* --- Sagat: fighter PAC and skeleton ------------------------------------- */

static int sagat_slot(Ex2Slot* slot) {
    memset(slot, 0, sizeof(*slot));
    slot->id = XC_RYU;
    if (!es_load_sources()) return 0;
    slot->pac = s_src[ES_SRC_RYU_PAC];
    slot->pac_size = es_src_size[ES_SRC_RYU_PAC];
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

static void sagat_apply_pac(uint32_t side) {
    const uint32_t costume = psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 3);
    const uint32_t c = costume < 3 ? costume : 0;  /* the loader uses section 3 for anything but 1 and 2 */
    if (!s_sagat[c].data) {
        Ex2Disc disc;
        Ex2Slot slot;
        const char* why = "";
        if (!xc_ex2_disc(&disc) || !sagat_slot(&slot) ||
            !ex2_build_pac(&disc, XC_SAGAT_EX2_ID, c, &slot, &s_sagat[c], &why)) {
            s_sagat_failed = 1;                        /* Ryu stays; the variant is withdrawn */
            psx_mod_counter_add("sagat.build_failed", 1);
            return;
        }
        psx_mod_counter_add("sagat.built", 1);
    }
    if (!psx_mod_host_write_ram(es_pac_base[side], s_sagat[c].data, s_sagat[c].size)) {
        psx_mod_counter_add("sagat.write_failed", 1);
        return;
    }
    s_sagat_side[side] = 1;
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

static int sagat_pac_live(uint32_t side);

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
    const Ex2Pac* pac = &s_sagat[live - 1];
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
    if (offset % ES_PLAYER_STEP || side >= 2 || !s_sagat_side[side] ||
        psx_mod_read_byte(fighter + 2) != XC_RYU)
        return;
    sagat_skin(side, fighter);
}

/* The PAC in RAM still is the one this plugin wrote (the first three section
 * offsets differ from every stock PAC, whose section 2 follows the mesh). */
static int sagat_pac_live(uint32_t side) {
    for (int c = 0; c < 3; ++c) {
        const Ex2Pac* pac = &s_sagat[c];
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
    if (offset % ES_PLAYER_STEP || side >= 2 || !s_sagat_side[side] ||
        psx_mod_read_byte(cpu->gpr[20] + 2) != XC_RYU)
        return;
    const int live = sagat_pac_live(side);
    if (!live) {
        s_sagat_side[side] = 0;
        return;
    }
    cpu->gpr[30] = es_pac_base[side] + s_sagat[live - 1].skeleton;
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
    if (offset % ES_PLAYER_STEP || side >= 2 || !s_sagat_side[side] ||
        psx_mod_read_byte(fighter + 2) != XC_RYU)
        return;
    psx_mod_write_byte(slot, 0);
    psx_mod_counter_add(type ? "sagat.headband_removed" : "sagat.belt_removed", 1);
}

/* --- animations: bank lookup and poses ------------------------------------ */

/* Section 0 (bank 3) address of a live Sagat PAC on `side`, or 0. */
static uint32_t sagat_bank(uint32_t side, const Ex2Pac** pac) {
    if (!s_sagat_side[side]) return 0;
    const int live = sagat_pac_live(side);
    if (!live || !s_sagat[live - 1].npose) return 0;
    uint32_t sec0;
    memcpy(&sec0, s_sagat[live - 1].data, 4);
    *pac = &s_sagat[live - 1];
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

/* --- teleport: fighter overlay, right after the read ---------------------- */

static int es_load_sources(void) {
    for (int i = 0; i < ES_SRC_COUNT; ++i) {
        uint32_t size = 0;
        uint8_t* buffer;
        if (s_src[i]) continue;
        buffer = (uint8_t*)malloc(es_src_size[i]);
        if (!buffer) return 0;
        if (!psx_mod_read_disc_file(es_src_path[i], buffer, es_src_size[i], &size) ||
            size != es_src_size[i]) {
            free(buffer);
            return 0;
        }
        s_src[i] = buffer;
    }
    return 1;
}

static int es_in_overlay(uint32_t side, uint32_t address) {
    return address - es_ovl_base[side] < ES_OVL_WINDOW;
}

/* A copy lands in the unused tail of the overlay window or in a freed part of
 * the side's PAC, never anywhere else. */
static int es_copy_target_ok(uint32_t side, uint32_t dst, uint32_t bytes) {
    const uint32_t gap = es_ovl_base[side] + ES_OVL_SIZE;
    const uint32_t ranges = (uint32_t)(sizeof(es_pac_free) / sizeof(es_pac_free[0]));
    if (dst >= gap && dst - gap <= ES_OVL_WINDOW - ES_OVL_SIZE &&
        bytes <= ES_OVL_WINDOW - ES_OVL_SIZE - (dst - gap))
        return 1;
    for (uint32_t i = 0; i < ranges; ++i) {
        const uint32_t lo = es_pac_base[side] + es_pac_free[i][0];
        const uint32_t hi = es_pac_base[side] + es_pac_free[i][1];
        if (dst >= lo && dst <= hi && bytes <= hi - dst) return 1;
    }
    return 0;
}

/* Words inside the overlay window go through the executable-RAM path. */
static void es_store(uint32_t side, uint32_t address, uint32_t value) {
    if (es_in_overlay(side, address)) psx_mod_write_code_word(address, value);
    else psx_mod_write_word(address, value);
}

static int es_recipe_ok(uint32_t side, const EsOp* ops, uint32_t count) {
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &ops[i];
        if (op->op == ES_OP_COPY) {
            if (op->src >= ES_SRC_COUNT || (op->b & 3u) || (op->c & 3u) ||
                op->a > es_src_size[op->src] || op->b > es_src_size[op->src] - op->a ||
                !es_copy_target_ok(side, op->c, op->b) ||
                es_crc32(0, s_src[op->src] + op->a, op->b) != op->d)
                return 0;
        } else if (op->op == ES_OP_W32_GUARD) {
            const uint32_t now = psx_mod_read_word(op->a);
            if (now != op->c && now != op->b) return 0;
        }
    }
    return 1;
}

static void es_apply_teleport(uint32_t side) {
    const EsOp* ops = side ? es_ops_side2 : es_ops_side1;
    const uint32_t count = side ? (uint32_t)(sizeof(es_ops_side2) / sizeof(es_ops_side2[0]))
                                : (uint32_t)(sizeof(es_ops_side1) / sizeof(es_ops_side1[0]));
    if (!es_load_sources()) {
        psx_mod_counter_add("evil_sakura.teleport_no_source", 1);
        return;
    }
    if (!es_recipe_ok(side, ops, count)) {
        psx_mod_counter_add("evil_sakura.teleport_guard", 1);
        return;
    }
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &ops[i];
        switch (op->op) {
        case ES_OP_COPY:
            for (uint32_t k = 0; k < op->b; k += 4) {
                uint32_t word;
                memcpy(&word, s_src[op->src] + op->a + k, 4);
                es_store(side, op->c + k, word);
            }
            break;
        case ES_OP_RAMCOPY:
            for (uint32_t k = 0; k < op->b; k += 4)
                es_store(side, op->c + k, psx_mod_read_word(op->a + k));
            break;
        case ES_OP_W32:
        case ES_OP_W32_GUARD:
            es_store(side, op->a, op->b);
            break;
        case ES_OP_REBASE:
            for (uint32_t k = 0; k < op->b; ++k)
                es_store(side, op->a + 8 * k, psx_mod_read_word(op->a + 8 * k) + op->c);
            break;
        default:
            break;
        }
    }
    psx_mod_counter_add("evil_sakura.teleport_applied", 1);
}

/* --- Sagat: the two throws, fighter overlay, right after the read ---------- */

/* The block (code and the EX2 speed tables) goes into the part of the overlay
 * window after the sectors the game read, below the side's PAC; then the two
 * entries of the throw dispatch table (stock Ryu's punch and kick) point to the
 * new routines. Nothing is written unless the converted PAC cites the same
 * animation ids and hit records the code was built with and both table words
 * are Ryu's stock ones (or ours, when the side is set up again). */
static void sagat_apply_throws(uint32_t side) {
    if (!s_sagat_side[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &s_sagat[live - 1];
    for (uint32_t k = 0; k < 4; ++k) {
        if (pac->throw_anim[k] != sg_expect_anim[k] || pac->throw_rec[k] != sg_expect_rec[k]) {
            psx_mod_counter_add("sagat.throw_mismatch", 1);
            return;
        }
    }
    const uint32_t base = side ? SG_BLOCK_BASE_SIDE2 : SG_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? sg_block_side2 : sg_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sg_block_side2) / sizeof(sg_block_side2[0]))
                                : (uint32_t)(sizeof(sg_block_side1) / sizeof(sg_block_side1[0]));
    const SgPatch* patch = side ? sg_patches_side2 : sg_patches_side1;
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.throw_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < 2; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.throw_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < 2; ++k) es_store(side, patch[k].addr, patch[k].value);   /* last: the table only after the code */
    psx_mod_counter_add("sagat.throw_patched", 1);
}

/* --- Sagat: the five special moves, same step, after the throws ------------- */

/* The block (tables, scratch and the translated routines) goes right after the
 * throw block; then the guarded words of Ryu's overlay are switched: the
 * Tatsumaki command (623+K) and the neutral "state 8" table, the normal-move
 * state 0x12 (Ryu's Sempuu-Kyaku, forward+MK: a copy of the standing MK so the
 * Sagat gets the plain kick), the state dispatch entries 0, 1, 3, 4 and 9, and
 * last the decision entry (a wrapper that calls Ryu's own routine first). Nothing is written unless the converted PAC cites
 * the same animation ids and hit records the code was built with, the area is
 * free of the overlay read and every guarded word is Ryu's stock one (or ours,
 * when the side is set up again). */
_Static_assert(SP_BLOCK_BASE_SIDE1 >= SG_BLOCK_BASE_SIDE1 + sizeof(sg_block_side1) &&
                   SP_BLOCK_BASE_SIDE2 >= SG_BLOCK_BASE_SIDE2 + sizeof(sg_block_side2),
               "the special block overlaps the throw block");

static void sagat_apply_specials(uint32_t side) {
    if (!s_sagat_side[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &s_sagat[live - 1];
    for (uint32_t k = 0; k < 8; ++k) {
        if (pac->special_anim[k] != sp_expect_anim[k]) {
            psx_mod_counter_add("sagat.specials_mismatch", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < 9; ++k) {
        if (pac->special_rec[k] != sp_expect_rec[k]) {
            psx_mod_counter_add("sagat.specials_mismatch", 1);
            return;
        }
    }
    const uint32_t base = side ? SP_BLOCK_BASE_SIDE2 : SP_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? sp_block_side2 : sp_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sp_block_side2) / sizeof(sp_block_side2[0]))
                                : (uint32_t)(sizeof(sp_block_side1) / sizeof(sp_block_side1[0]));
    const SpGuard* guard = side ? sp_guards_side2 : sp_guards_side1;
    const uint32_t guards = side ? (uint32_t)(sizeof(sp_guards_side2) / sizeof(sp_guards_side2[0]))
                                 : (uint32_t)(sizeof(sp_guards_side1) / sizeof(sp_guards_side1[0]));
    const SpPatch* patch = side ? sp_patches_side2 : sp_patches_side1;
    const uint32_t patches = side ? (uint32_t)(sizeof(sp_patches_side2) / sizeof(sp_patches_side2[0]))
                                  : (uint32_t)(sizeof(sp_patches_side1) / sizeof(sp_patches_side1[0]));
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.specials_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < guards; ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.specials_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.specials_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < patches; ++k)       /* in table order: the dispatch words, then the decision entry last */
        es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.specials_patched", 1);
}

/* --- Sagat: Guard Break and the Tiger Cannon, same step, after the specials ---------------------------- */

/* The block (the Cannon ball lines, the 236236+K command, scratch and the translated routines) goes right after the
 * specials block; the second block (Tiger Raid, Tiger Cyclone, their EX2 data and scratch) goes into the dead area of
 * Evil Ryu's code; then the four dispatch entries (states 2, Ryu's Guard Break; 5, Ryu's Shinku-Hadou-Ken; 6 and 7,
 * Ryu's Shinku-Tatsumaki), the word that disables Ryu's air Shinku-Tatsumaki command and, last, the one word of the
 * specials' decision wrapper that called Ryu's decision routine, which now calls a wrapper that runs it and then tests
 * 236236+K before the specials' 236+K. Nothing is written unless the converted PAC cites the same animation ids and hit
 * records the code was built with (the Guard Break, Raid and Cyclone animations, the Tiger Shot animations the Cannon
 * reuses and the Cannon ball record), the first area is free of the overlay read, the second one holds exactly the stock
 * words (its tail always; its head the stock words or ours, when the side is set up again, by hash and word compare)
 * and every guarded word is the stock one (or ours). With the specials block missing the decision word is not the
 * expected one, so nothing is written. */
_Static_assert(SU_BLOCK_BASE_SIDE1 >= SP_BLOCK_BASE_SIDE1 + sizeof(sp_block_side1) &&
                   SU_BLOCK_BASE_SIDE2 >= SP_BLOCK_BASE_SIDE2 + sizeof(sp_block_side2),
               "the super block overlaps the special block");

_Static_assert(SU_BLOCK2_BASE_SIDE1 + sizeof(su_block2_side1) <= 0x80047970u &&
                   SU_BLOCK2_BASE_SIDE2 + sizeof(su_block2_side2) <= 0x80047970u + 0x49A00u,
               "the dead-area block runs into the throw routine that follows Evil Ryu's area");

static uint32_t su_fnv(uint32_t addr, uint32_t words) {
    uint32_t h = 2166136261u;
    for (uint32_t k = 0; k < words; ++k) {
        const uint32_t w = psx_mod_read_word(addr + 4u * k);
        for (uint32_t b = 0; b < 32; b += 8) h = (h ^ ((w >> b) & 0xFFu)) * 16777619u;
    }
    return h;
}

static void sagat_apply_supers(uint32_t side) {
    if (!s_sagat_side[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &s_sagat[live - 1];
    for (uint32_t k = 0; k < SU_EXPECT_ANIMS; ++k) {
        if (pac->super_anim[k] != su_expect_anim[k]) {
            psx_mod_counter_add("sagat.supers_mismatch", 1);
            return;
        }
    }
    if (pac->special_anim[0] != su_expect_shot_anim[0] || pac->special_anim[1] != su_expect_shot_anim[1]) {
        psx_mod_counter_add("sagat.supers_mismatch", 1);
        return;
    }
    if (pac->super_rec[0] != su_expect_rec[0]) {
        psx_mod_counter_add("sagat.supers_mismatch", 1);
        return;
    }
    const uint32_t base = side ? SU_BLOCK_BASE_SIDE2 : SU_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? su_block_side2 : su_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(su_block_side2) / sizeof(su_block_side2[0]))
                                : (uint32_t)(sizeof(su_block_side1) / sizeof(su_block_side1[0]));
    const uint32_t* block2 = side ? su_block2_side2 : su_block2_side1;
    const SuArea* area = side ? &su_area2_side2 : &su_area2_side1;
    const SuGuard* guard = side ? su_guards_side2 : su_guards_side1;
    const uint32_t guards = side ? (uint32_t)(sizeof(su_guards_side2) / sizeof(su_guards_side2[0]))
                                 : (uint32_t)(sizeof(su_guards_side1) / sizeof(su_guards_side1[0]));
    const SuPatch* patch = side ? su_patches_side2 : su_patches_side1;
    const uint32_t patches = side ? (uint32_t)(sizeof(su_patches_side2) / sizeof(su_patches_side2[0]))
                                  : (uint32_t)(sizeof(su_patches_side1) / sizeof(su_patches_side1[0]));
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.supers_guard", 1);
        return;
    }
    /* the dead area of Evil Ryu's code, inside the overlay window that was just read: it must be the stock words */
    const uint32_t area_words = (area->end - area->base) / 4u;
    if ((area->base & 15u) || area->base < es_ovl_base[side] || area->end > es_ovl_base[side] + SG_OVL_READ ||
        area->nwords == 0 || area->nwords > area_words || su_fnv(area->base + 4u * area->nwords, area_words - area->nwords) != area->old_tail) {
        psx_mod_counter_add("sagat.supers_guard", 1);
        return;
    }
    if (su_fnv(area->base, area->nwords) != area->old_head) {
        uint32_t same = 1;
        for (uint32_t k = 0; k < area->nwords && same; ++k)       /* already set up: the head is our own block */
            same = psx_mod_read_word(area->base + 4u * k) == block2[k];
        if (!same) {
            psx_mod_counter_add("sagat.supers_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < guards; ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.supers_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.supers_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < area->nwords; ++k) es_store(side, area->base + 4u * k, block2[k]);
    for (uint32_t k = 0; k < patches; ++k)       /* in table order: the dispatch words, then the decision call last */
        es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.supers_patched", 1);
}

/* --- Sagat: voices (docs/IMPORTAR_LUTADOR_EX2.md, stage 6) --------------------------------------------------------- */

#define XC_SND_BUFFER    0x8008CA00u /* scratch the bank loader (0x80168348) reads the fighter's sound file into */
#define XC_SPEECH_SILENT_LINE 0x003C0000u /* {program 0, tone 0, note 0x3C, volume 0}: bytes 00 00 3C 00 as a word */

/* The bank loader just read the side's sound file (SND/P0CS.PAC for Ryu) into 0x8008CA00; s1 = slot (2 = side 1, 3 =
 * side 2), s3 = fighter id. For Sagat the buffer is replaced by his EX2 bank (PLSND/P16S.PAC, at most 61 sectors, the same
 * footprint as the biggest alpha bank); the loader then copies the VAB header, opens it and sends the body to the SPU. */
static void sagat_bank_hook(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t slot = cpu->gpr[17];
    if (slot != 2u && slot != 3u) return;
    const uint32_t side = slot - 2u;
    s_voice_bank[side] = 0;
    s_voice_lines[side] = 0;
    if ((cpu->gpr[19] & 0xFFFFu) != XC_RYU || !xc_loading(side, XC_SAGAT) || s_voice_failed) return;
    Ex2Disc disc;
    const char* why = "";
    if (!xc_ex2_disc(&disc)) return;
    if (!ex2_voice(&disc, XC_SAGAT_EX2_ID, &s_voice, &why) || s_voice.nlines > SV_SILENT) {
        s_voice_failed = 1;                              /* Ryu's voices stay */
        psx_mod_counter_add("sagat.voice_failed", 1);
        return;
    }
    if (!psx_mod_host_write_ram(XC_SND_BUFFER, s_voice.bank, s_voice.bank_size)) {
        psx_mod_counter_add("sagat.voice_write_failed", 1);
        return;
    }
    s_voice_bank[side] = 1;
    psx_mod_counter_add("sagat.voice_bank", 1);
}

static uint32_t sv_data(uint32_t side) {
    return (side ? SV_BLOCK_BASE_SIDE2 : SV_BLOCK_BASE_SIDE1) + SV_DATA_OFF;
}

/* Same step as the moves, after the supers: the lines (a cell with the pointer to the voice lines, the four pain lines and
 * the voice lines, then silent ones up to SV_LINES_MAX) go after the code block, and the standing HP/HK and jumping MK get
 * their voice (the unused tail of the overlay window; the block must not touch the PAC or the overlay the game read). */
static void sagat_apply_voice(uint32_t side) {
    if (!s_voice_bank[side]) return;
    const uint32_t base = side ? SV_BLOCK_BASE_SIDE2 : SV_BLOCK_BASE_SIDE1;
    const uint32_t data = sv_data(side);
    if (base < es_ovl_base[side] + SG_OVL_READ || data + SV_DATA_BYTES > es_pac_base[side]) {
        psx_mod_counter_add("sagat.voice_guard", 1);
        return;
    }
    uint8_t bytes[SV_DATA_BYTES];
    memset(bytes, 0, sizeof(bytes));
    const uint32_t cell = data + SV_LINES_OFF;
    memcpy(bytes + SV_CELL_OFF, &cell, 4);
    memcpy(bytes + SV_PAIN_OFF, s_voice.pain, sizeof(s_voice.pain));
    for (uint32_t i = 0; i < SV_LINES_MAX; ++i) {
        if (i < s_voice.nlines) {
            memcpy(bytes + SV_LINES_OFF + 4u * i, s_voice.line[i], 4);
        } else {
            const uint32_t silent = XC_SPEECH_SILENT_LINE;
            memcpy(bytes + SV_LINES_OFF + 4u * i, &silent, 4);
        }
    }
    for (uint32_t k = 0; k < SV_DATA_BYTES; k += 4) {
        uint32_t word;
        memcpy(&word, bytes + k, 4);
        es_store(side, data + k, word);
    }
    s_voice_lines[side] = 1;                              /* from here the line hooks redirect this side */
    psx_mod_counter_add("sagat.voice_lines", 1);
    /* the normals' voice: code first, the one overlay word last; only on Ryu's stock words */
    const SvGuard* guard = side ? sv_guards_side2 : sv_guards_side1;
    const SvPatch* patch = side ? sv_patches_side2 : sv_patches_side1;
    const uint32_t* block = side ? sv_block_side2 : sv_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sv_block_side2) / sizeof(sv_block_side2[0]))
                                : (uint32_t)(sizeof(sv_block_side1) / sizeof(sv_block_side1[0]));
    for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_guards_side1) / sizeof(sv_guards_side1[0])); ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.voice_normals_guard", 1);
            return;
        }
    }
    const uint32_t patches = (uint32_t)(sizeof(sv_patches_side1) / sizeof(sv_patches_side1[0]));
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.voice_normals_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < patches; ++k) es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.voice_normals_patched", 1);
}

static uint32_t sv_pick(const uint8_t* set, uint32_t count) {
    s_voice_rng ^= s_voice_rng << 13;
    s_voice_rng ^= s_voice_rng >> 17;
    s_voice_rng ^= s_voice_rng << 5;
    return set[(s_voice_rng >> 8) % count];
}

/* The voice function (0x80168788(id, side, index, 0)) is about to load the pointer to the fighter's lines (`lw a0,($at)`,
 * $at = 0x801B4DE0 + 4 * id). For Ryu's id on a Sagat side, $at points to a cell with the pointer to Sagat's lines. His own
 * code (the recipes) already asks in EX2 indices and passes unchanged; what the alpha's code still asks for is looked up in
 * sv_remap by the return address and the Ryu index (a miss is silent: index SV_SILENT). Overlay returns of side 2 are
 * moved back to side 1. */
static void sagat_voice_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t id = (cpu->gpr[4] >> 2) & 0xFFu;
    const uint32_t side = cpu->gpr[5] & 0xFFu;
    if (id != XC_RYU || side > 1u || !s_voice_bank[side] || !s_voice_lines[side]) return;
    uint32_t ra = cpu->gpr[31];
    const uint32_t shift = es_ovl_base[1] - es_ovl_base[0];
    if (ra >= es_ovl_base[1] && ra - es_ovl_base[1] < ES_OVL_WINDOW) ra -= shift;
    const uint32_t index = cpu->gpr[6] & 0xFFu;
    uint32_t out = SV_SILENT;
    int own = 0;
    for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_own) / sizeof(sv_own[0])); ++k)
        if (ra >= sv_own[k][0] && ra < sv_own[k][1]) own = 1;
    if (own) {
        if (index == SV_FIGHT) out = sv_pick(sv_win_fight, (uint32_t)sizeof(sv_win_fight));   /* the win pose's one voice */
        else if (index < SV_SILENT) out = index;
    } else {
        int found = 0;
        for (uint32_t k = 0; k < (uint32_t)(sizeof(sv_remap) / sizeof(sv_remap[0])); ++k) {
            if (sv_remap[k].ra != ra || sv_remap[k].in != index) continue;
            out = sv_remap[k].out;
            found = 1;
            break;
        }
        if (out == SV_ROUND) out = sv_pick(sv_win_round, (uint32_t)sizeof(sv_win_round));
        else if (out == SV_FIGHT) out = sv_pick(sv_win_fight, (uint32_t)sizeof(sv_win_fight));
        psx_mod_counter_add(found ? "sagat.voice_remapped" : "sagat.voice_unmapped", 1);
    }
    cpu->gpr[6] = out;
    cpu->gpr[1] = sv_data(side) + SV_CELL_OFF;
    psx_mod_counter_add("sagat.voice_played", 1);
}

/* The pain function (0x80168A28(fighter, strength)) indexes 0x801B4E64 + 16 * id + 4 * strength (strength 0..2 by hit, 3 =
 * knockout): the base is moved so that Ryu's id lands on Sagat's four lines. */
static void sagat_pain_line(struct CPUState* cpu, uint32_t address) {
    (void)address;
    const uint32_t offset = cpu->gpr[4] - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    if (offset % ES_PLAYER_STEP || side > 1u || !s_voice_bank[side] || !s_voice_lines[side]) return;
    if (psx_mod_read_byte(cpu->gpr[4] + 2) != XC_RYU || (psx_mod_read_half(cpu->gpr[4] + 0x70) & 1u) != side) return;
    cpu->gpr[5] = sv_data(side) + SV_PAIN_OFF - 16u * XC_RYU - 0x4E64u;
    psx_mod_counter_add("sagat.pain_played", 1);
}

static void evil_sakura_overlay(struct CPUState* cpu, uint32_t address) {
    const uint32_t offset = cpu->gpr[16] - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    (void)address;
    if (offset % ES_PLAYER_STEP || side >= 2 || cpu->gpr[17] != es_ovl_base[side]) return;
    if (es_variant_loading(side)) es_apply_teleport(side);
    else if (xc_loading(side, XC_SAGAT)) {
        sagat_apply_throws(side);
        sagat_apply_specials(side);
        sagat_apply_supers(side);
        sagat_apply_voice(side);
    }
}

/* --- Sagat: ball x ball shock sphere, around the collision pass 0x80122404 ---------------------------- */

static void sagat_shock_enter(struct CPUState* cpu, uint32_t address) {
    (void)cpu;
    (void)address;
    const uint32_t n = sagat_ball_shock_enter(s_sagat_side);
    if (n) psx_mod_counter_add("sagat.ball_shock", n);
}

static void sagat_shock_leave(struct CPUState* cpu, uint32_t address) {
    (void)cpu;
    (void)address;
    (void)sagat_ball_shock_leave();
}

/* --- fight HUD: fighter name sprite ----------------------------------------------------------------- */

/* The HUD init (0x80111DBC) copies the name sprite's u/v from the table at 0x801AFAF8 (4 bytes per id: {u,0,v,0}) with
 * four byte stores. The sprite is 48x8 pixels of the 4bpp atlas (section 9 of TEX/EFFT.PAC, VRAM (832,392), tpage
 * (832,256)): cell (u,v) is the VRAM rect x = 832 + u / 4, y = 256 + v, 12 x 8 halfwords. Cells (48,192) and (144,200)
 * are not read by any id of the table's fighters (and no overlay reads the table), so a side with a new name gets
 * its own cell: the art (fighter_names_recipe.h) is sent there at the u store and the u/v values swapped for the
 * cell's. The upload goes straight to the VRAM every time the HUD is set up, so it does not depend on whether the
 * atlas sections are sent again when a match is loaded (byte 0x801E9603). Evil Ryu (own fighter, id 0x12) always
 * gets "E.Ryu" while the plugin is on; Sagat and Evil Sakura keep their cell's fighter id, so they follow the side's
 * variant. Select screen, VS and victory screens keep the stock names. */
#define FN_SITE_U1       0x80112374u /* sb v1,0x784(s5): name u, side 1 (v1 = value read from the table) */
#define FN_SITE_V1       0x80112398u /* sb v1,0x785(s5): name v, side 1 */
#define FN_SITE_U2       0x80112C44u /* sb v1,0x7AC(s5): name u, side 2 */
#define FN_SITE_V2       0x80112C68u /* sb v1,0x7AD(s5): name v, side 2 */
#define FN_WORD_U1       0xA2A30784u
#define FN_WORD_V1       0xA2A30785u
#define FN_WORD_U2       0xA2A307ACu
#define FN_WORD_V2       0xA2A307ADu
#define FN_ID_EVIL_RYU   0x12u
#define FN_ATLAS_X       832u
#define FN_ATLAS_Y       256u
#define FN_SCRATCH       0x80020800u /* the atlas file buffer: borrowed for the upload and put back */

static const uint8_t fn_cell_u[2] = {48u, 144u};
static const uint8_t fn_cell_v[2] = {192u, 200u};
static const char* const fn_counter[FN_COUNT] = {"names.sagat", "names.esaku", "names.eryu"};

static int fn_image_for(uint32_t side) {
    if (psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == FN_ID_EVIL_RYU) return FN_ERYU;
    if (xc_loading(side, XC_SAGAT) && s_sagat_side[side]) return FN_SAGAT;
    if (xc_loading(side, XC_EVIL_SAKURA)) return FN_ESAKU;
    return -1;
}

static int fn_upload(uint32_t side, int image) {
    uint8_t saved[FN_IMAGE_BYTES];
    for (uint32_t i = 0; i < FN_IMAGE_BYTES; ++i) saved[i] = psx_mod_read_byte(FN_SCRATCH + i);
    const int ok = psx_mod_host_write_ram(FN_SCRATCH, fn_images[image], FN_IMAGE_BYTES) &&
                   psx_mod_psyq_load_image(FN_ATLAS_X + fn_cell_u[side] / 4u, FN_ATLAS_Y + fn_cell_v[side], FN_W / 4u, FN_H,
                                           FN_SCRATCH);
    (void)psx_mod_host_write_ram(FN_SCRATCH, saved, FN_IMAGE_BYTES);
    return ok;
}

static void fn_name_u(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = address == FN_SITE_U2;
    const int image = fn_image_for(side);
    s_fn_image[side] = -1;
    if (image < 0) return;
    if (!fn_upload(side, image)) {
        psx_mod_counter_add("names.upload_failed", 1);
        return;
    }
    s_fn_image[side] = (int8_t)image;
    cpu->gpr[3] = fn_cell_u[side];
    psx_mod_counter_add(fn_counter[image], 1);
}

static void fn_name_v(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = address == FN_SITE_V2;
    if (s_fn_image[side] >= 0) cpu->gpr[3] = fn_cell_v[side];
}

PSX_MOD_CONSTRUCTOR(psx_register_extra_characters_plugin) {
    static const char id[] = "explusalpha.extra-characters";
    (void)psx_mod_register_activation_plugin(id, evil_sakura_activate);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_HOVER, ES_WORD_HOVER, evil_sakura_hover);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_CONFIRM, ES_WORD_CONFIRM,
                                              evil_sakura_confirm);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_CURSOR, ES_WORD_CURSOR,
                                              evil_sakura_cursor);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_PAC1, ES_WORD_PAC, evil_sakura_pac1);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_PAC2, ES_WORD_PAC, evil_sakura_pac2);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_OVL, ES_WORD_OVL, evil_sakura_overlay);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_SKELETON, XC_WORD_SKELETON, sagat_skeleton);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_DRAW, XC_WORD_DRAW, sagat_draw);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_OBJECT, XC_WORD_OBJECT, sagat_object);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_ANIM_A, XC_WORD_ANIM, sagat_anim_lookup);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_ANIM_B, XC_WORD_ANIM, sagat_anim_lookup);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_1, XC_WORD_POSE_A3, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_2, XC_WORD_POSE_A3, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_3, XC_WORD_POSE_S1, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, XC_SITE_POSE_4, XC_WORD_POSE_S1, sagat_pose);
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_BANK, SV_WORD_BANK, sagat_bank_hook);
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_VOICE, SV_WORD_VOICE, sagat_voice_line);
    (void)psx_mod_register_instruction_plugin(id, SV_SITE_PAIN, SV_WORD_PAIN, sagat_pain_line);
    (void)psx_mod_register_instruction_plugin(id, SBS_SITE_ENTER, SBS_WORD_ENTER, sagat_shock_enter);
    (void)psx_mod_register_instruction_plugin(id, SBS_SITE_LEAVE, SBS_WORD_LEAVE, sagat_shock_leave);
    (void)psx_mod_register_instruction_plugin(id, FN_SITE_U1, FN_WORD_U1, fn_name_u);
    (void)psx_mod_register_instruction_plugin(id, FN_SITE_V1, FN_WORD_V1, fn_name_v);
    (void)psx_mod_register_instruction_plugin(id, FN_SITE_U2, FN_WORD_U2, fn_name_u);
    (void)psx_mod_register_instruction_plugin(id, FN_SITE_V2, FN_WORD_V2, fn_name_v);
}
