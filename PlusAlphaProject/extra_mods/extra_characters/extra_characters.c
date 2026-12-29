/* Extra Characters (offline Versus only): core of the plugin.
 *
 * Extra fighters picked like the game's own hidden variants: hold Select on a
 * fighter's cell (the cursor turns yellow) and confirm with any button. A
 * variant keeps the cell's fighter id, so stage and music stay the cell
 * fighter's; the plugin remembers the choice per side and changes what the game
 * loaded for that side only.
 *
 * This file keeps what is common: the select-screen hooks, the variant per side,
 * the dispatch of the two load steps (the fighter PAC read and the fighter
 * overlay read) to each character, the activation reset, and the one
 * PSX_MOD_CONSTRUCTOR of the plugin "explusalpha.extra-characters". Each
 * character lives in its own folder (shared interface: extra_characters.h):
 *
 *   - ex2/ex2_fighter.c/.h        converter of an EX2 fighter into an alpha PAC;
 *   - ex2/ex2_side.c/.h           what the imported fighters share in the game: PAC, skeleton, skin, animations, poses;
 *   - hayate/hayate_model.c       Hayate's model on Hokuto's cell; hayate_moves.c, his moves; hayate_voice.c, his voices;
 *   - blanka/blanka_model.c       Blanka's model on C. Jack's cell; blanka_moves.c, his moves; blanka_voice.c, his voices;
 *   - kairi/kairi_model.c         the EX2 Kairi's model on Kairi's cell; kairi_moves.c, his moves; kairi_voice.c, his voices;
 *   - sagat/sagat_model.c         Sagat's PAC, hooks and the removal of Ryu's cloth;
 *   - sagat/sagat_moves.c         Sagat's throws, specials, supers and ball shock sphere;
 *   - sagat/sagat_voice.c         Sagat's sound bank, voice and pain lines;
 *   - evil_sakura/evil_sakura.c   Evil Sakura's colors, teleport, special moves and growl;
 *   - fighter_names/fighter_names.c  fight HUD name sprites;
 *   - select_faces/select_faces.c    face and name on the select screen;
 *   - command_list/command_list.c    move lists of the pause menu.
 *
 * Everything the plugin writes is listed in the *_recipe.h headers of those
 * folders, generated and checked by tools/evil_sakura_recipe.py,
 * tools/sagat_throw_recipe.py, tools/sagat_special_recipe.py,
 * tools/sagat_super_recipe.py, tools/sagat_voice_recipe.py,
 * tools/fighter_names_recipe.py and tools/select_faces_recipe.py.
 * The recipes hold positions, sizes, CRCs and new
 * words only; no game bytes are stored in the port. Inactive plans (and online
 * matches, where the mod plan is cleared) leave the stock behavior. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "extra_characters.h"

#include <stdint.h>
#include <string.h>

#define ES_MODE_ADDR     0x801DC9D0u /* game mode byte: 1 = Versus */
#define ES_MODE_VERSUS   1u
#define ES_SAKURA        0x19u
#define XC_EX2_RESOURCE  "ex2-disc"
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


const uint32_t es_ovl_base[2] = {0x80043000u, 0x8008CA00u};
const uint32_t es_pac_base[2] = {0x8004E800u, 0x80098200u};

static uint32_t s_site_overflow;   /* hooks that did not fit (counter xc.site_overflow, on activation) */
static uint8_t s_hover[2];  /* variant under the cursor while Select is held (cursor color) */
static uint8_t s_final[2];  /* variant the side confirmed */

static int es_versus(void) {
    return psx_mod_read_byte(ES_MODE_ADDR) == ES_MODE_VERSUS;
}

int xc_ex2_disc(Ex2Disc* disc) {
    const uint8_t* bytes = NULL;
    uint64_t size = 0;
    if (!psx_mod_current_resource_bytes(XC_EX2_RESOURCE, &bytes, &size) || !bytes) return 0;
    if (disc) { disc->bytes = bytes; disc->size = size; }
    return 1;
}

/* The variant a cell's fighter id offers (all but Evil Sakura only with the EX2 disc). */
static uint8_t xc_variant_of(uint32_t id) {
    if (id == ES_SAKURA) return XC_EVIL_SAKURA;
    if (id == XC_RYU && !sagat_failed && xc_ex2_disc(NULL)) return XC_SAGAT;
    if (id == XC_HOKUTO && !hayate_failed && xc_ex2_disc(NULL)) return XC_HAYATE;
    if (id == XC_CJACK && !blanka_failed && xc_ex2_disc(NULL)) return XC_BLANKA;
    if (id == XC_KAIRI_ID && !kairi_failed && xc_ex2_disc(NULL)) return XC_KAIRI;
    return XC_NONE;
}

static uint32_t xc_id_of(uint8_t variant) {
    return variant == XC_EVIL_SAKURA ? ES_SAKURA : variant == XC_SAGAT ? XC_RYU : variant == XC_HAYATE ? XC_HOKUTO :
           variant == XC_BLANKA ? XC_CJACK : variant == XC_KAIRI ? XC_KAIRI_ID : 0xFFu;
}

/* Select held by `pad` with the cursor of `side` resting on a cell with a variant. */
static uint8_t es_picking(uint32_t side, uint32_t pad, uint32_t id) {
    if (side >= 2 || pad >= 2 || !es_versus() ||
        psx_mod_read_byte(ES_CELL + side) == ES_CELL_RANDOM ||
        (psx_mod_read_half(ES_PAD_HELD + 2 * pad) & ES_PAD_SELECT) == 0)
        return XC_NONE;
    return xc_variant_of(id);
}

int xc_loading(uint32_t side, uint8_t variant) {
    return side < 2 && s_final[side] == variant && es_versus() &&
           psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == xc_id_of(variant);
}

static int es_variant_loading(uint32_t side) {
    return xc_loading(side, XC_EVIL_SAKURA);
}

/* A state may bring back a fight with somebody else on the side: the flags follow the RAM. */
static void xc_state_loaded(void) {
    for (uint32_t side = 0; side < 2; ++side) {
        sagat_sync(side);
        hayate_sync(side);
        blanka_sync(side);
        kairi_sync(side);
    }
    select_faces_reset();
}

static void evil_sakura_activate(void) {
    memset(s_hover, 0, sizeof(s_hover));
    memset(s_final, 0, sizeof(s_final));
    sagat_reset();
    hayate_reset();
    blanka_reset();
    kairi_reset();
    fighter_names_reset();
    select_faces_reset();
    if (s_site_overflow) psx_mod_counter_add("xc.site_overflow", s_site_overflow);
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
    if (s_final[side] == XC_HAYATE) psx_mod_counter_add("hayate.selected", 1);
    if (s_final[side] == XC_BLANKA) psx_mod_counter_add("blanka.selected", 1);
    if (s_final[side] == XC_KAIRI) psx_mod_counter_add("kairi.selected", 1);
}

uint8_t xc_shown(uint32_t side) {
    if (side < 2 && s_hover[side] && es_versus() &&
        psx_mod_read_byte(ES_HOVER_ID + side) == xc_id_of(s_hover[side]) &&
        psx_mod_read_byte(ES_CELL + side) != ES_CELL_RANDOM)
        return s_hover[side];
    return XC_NONE;
}

static void evil_sakura_cursor(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[22];
    const uint8_t variant = xc_shown(side);
    (void)address;
    if (variant) cpu->gpr[17] = ES_CURSOR_YELLOW;
    if (side < 2) select_faces_face(cpu->gpr[18], side, variant);
}

static int es_in_overlay(uint32_t side, uint32_t address) {
    return address - es_ovl_base[side] < ES_OVL_WINDOW;
}

/* Words inside the overlay window go through the executable-RAM path. */
void es_store(uint32_t side, uint32_t address, uint32_t value) {
    if (es_in_overlay(side, address)) psx_mod_write_code_word(address, value);
    else psx_mod_write_word(address, value);
}

/* --- load steps: fighter PAC (colors / an imported fighter's PAC) ------------------------ */

static void xc_pac(uint32_t side) {
    sagat_side_live[side] = 0;
    hayate_side_live[side] = 0;
    blanka_side_live[side] = 0;
    kairi_side_live[side] = 0;
    if (es_variant_loading(side)) es_apply_colors(side);
    else if (xc_loading(side, XC_SAGAT)) sagat_apply_pac(side);
    else if (xc_loading(side, XC_HAYATE)) hayate_apply_pac(side);
    else if (xc_loading(side, XC_BLANKA)) blanka_apply_pac(side);
    else if (xc_loading(side, XC_KAIRI)) kairi_apply_pac(side);
}

static void evil_sakura_pac1(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    xc_pac(0);
}

static void evil_sakura_pac2(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    xc_pac(1);
}

/* --- load steps: fighter overlay ------------------------------------------ */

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
        sagat_apply_motion(side);
    } else if (xc_loading(side, XC_HAYATE)) {
        hayate_apply_moves(side);
        hayate_apply_voice(side);
    } else if (xc_loading(side, XC_BLANKA)) {
        blanka_apply_moves(side);
        blanka_apply_voice(side);
    } else if (xc_loading(side, XC_KAIRI)) {
        kairi_apply_moves(side);
        kairi_apply_voice(side);
    }
}

#define XC_SITES     64u
#define XC_PER_SITE  8u          /* four imported fighters on the same addresses, with room to spare */
typedef void (*XcHook)(struct CPUState*, uint32_t);
static struct { uint32_t address; XcHook hook[XC_PER_SITE]; } s_sites[XC_SITES];

static void xc_site_dispatch(struct CPUState* cpu, uint32_t address) {
    for (uint32_t i = 0; i < XC_SITES && s_sites[i].address; ++i) {
        if ((s_sites[i].address ^ address) & 0x1FFFFFFFu) continue;
        for (uint32_t k = 0; k < XC_PER_SITE && s_sites[i].hook[k]; ++k) s_sites[i].hook[k](cpu, address);
        return;
    }
}

void xc_site(const char* id, uint32_t address, uint32_t word, void (*callback)(struct CPUState*, uint32_t)) {
    for (uint32_t i = 0; i < XC_SITES; ++i) {
        if (s_sites[i].address && s_sites[i].address != address) continue;
        if (!s_sites[i].address) {
            s_sites[i].address = address;
            (void)psx_mod_register_instruction_plugin(id, address, word, xc_site_dispatch);
        }
        for (uint32_t k = 0; k < XC_PER_SITE; ++k)
            if (!s_sites[i].hook[k]) { s_sites[i].hook[k] = callback; return; }
        break;
    }
    ++s_site_overflow;
}

uint32_t xc_vblanks;

static void xc_vblank(void) {
    ++xc_vblanks;
    sagat_voice_vblank();
    kairi_voice_vblank();
}

PSX_MOD_CONSTRUCTOR(psx_register_extra_characters_plugin) {
    static const char id[] = "explusalpha.extra-characters";
    (void)psx_mod_register_activation_plugin(id, evil_sakura_activate);
    (void)psx_mod_register_savestate_plugin(id, xc_state_loaded);
    (void)psx_mod_register_vblank_plugin(id, xc_vblank);
    xc_site(id, ES_SITE_HOVER, ES_WORD_HOVER, evil_sakura_hover);
    xc_site(id, ES_SITE_CONFIRM, ES_WORD_CONFIRM,
                                              evil_sakura_confirm);
    xc_site(id, ES_SITE_CURSOR, ES_WORD_CURSOR,
                                              evil_sakura_cursor);
    xc_site(id, ES_SITE_PAC1, ES_WORD_PAC, evil_sakura_pac1);
    xc_site(id, ES_SITE_PAC2, ES_WORD_PAC, evil_sakura_pac2);
    xc_site(id, ES_SITE_OVL, ES_WORD_OVL, evil_sakura_overlay);
    evil_sakura_register(id);            /* sound bank */
    sagat_register(id);                  /* skeleton, draw, object, anim A/B, pose 1..4, voice, pain, shock enter/leave */
    hayate_register(id);                 /* the same sites on his side, plus packet room and Hokuto's trousers */
    blanka_register(id);                 /* Hayate's sites on C. Jack's side, without the trousers */
    kairi_register(id);                  /* the same, on Kairi's side */
    fighter_names_register(id);          /* HUD name sprite u1, v1, u2, v2 */
    select_faces_register(id);           /* select screen: name packet */
    command_list_register(id);           /* Command List: list pointer, title pointer (twice) */
}
