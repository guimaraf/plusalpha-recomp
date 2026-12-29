/* Fight HUD names (fighter_names_recipe.h, tools/fighter_names_recipe.py; counters names.sagat, names.esaku,
 * names.eryu, names.hayate, names.blanka, names.kairi, names.upload_failed): the HUD init (0x80111DBC) copies the name sprite's u/v from the table at
 * 0x801AFAF8 with four byte stores (0x80112374/0x80112398 side 1, 0x80112C44/0x80112C68 side 2). For Sagat's side,
 * Evil Sakura's side, Hayate's side, Blanka's side, the EX2 Kairi's side and Evil Ryu (id 0x12) the u store sends 48x8 art to a free cell of the atlas in VRAM
 * (cell (48,192) side 1, (144,200) side 2) and both stores point the sprite at it ("Sagat", "E.Saku", "E.Ryu", "Hayate", "Blanka", "Kairi X2").
 * Part of the Extra Characters plugin; registered and reset from extra_characters.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "../extra_characters.h"
#include "fighter_names_recipe.h"

#include <stdint.h>

static int8_t s_fn_image[2] = {-1, -1};   /* image the side's fight HUD name sprite was swapped to (-1: stock) */

/* --- fight HUD: fighter name sprite ----------------------------------------------------------------- */

/* The HUD init (0x80111DBC) copies the name sprite's u/v from the table at 0x801AFAF8 (4 bytes per id: {u,0,v,0}) with
 * four byte stores. The sprite is 48x8 pixels of the 4bpp atlas (section 9 of TEX/EFFT.PAC, VRAM (832,392), tpage
 * (832,256)): cell (u,v) is the VRAM rect x = 832 + u / 4, y = 256 + v, 12 x 8 halfwords. Cells (48,192) and (144,200)
 * are not read by any id of the table's fighters (and no overlay reads the table), so a side with a new name gets
 * its own cell: the art (fighter_names_recipe.h) is sent there at the u store and the u/v values swapped for the
 * cell's. The upload goes straight to the VRAM every time the HUD is set up, so it does not depend on whether the
 * atlas sections are sent again when a match is loaded (byte 0x801E9603). Evil Ryu (own fighter, id 0x12) always
 * gets "E.Ryu" while the plugin is on; Sagat, Evil Sakura, Hayate, Blanka and the EX2 Kairi keep their cell's fighter id, so they
 * follow the side's variant (Hokuto, Bloody Hokuto, C. Jack and the alpha's Kairi keep their stock names). The select screen has its own (select_faces/select_faces.c). */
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
static const char* const fn_counter[FN_COUNT] = {"names.sagat", "names.esaku", "names.eryu", "names.hayate",
                                                 "names.blanka", "names.kairi"};

static int fn_image_for(uint32_t side) {
    if (psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == FN_ID_EVIL_RYU) return FN_ERYU;
    if (xc_loading(side, XC_SAGAT) && sagat_side_live[side]) return FN_SAGAT;
    if (xc_loading(side, XC_EVIL_SAKURA)) return FN_ESAKU;
    if (xc_loading(side, XC_HAYATE) && hayate_side_live[side]) return FN_HAYATE;
    if (xc_loading(side, XC_BLANKA) && blanka_side_live[side]) return FN_BLANKA;
    if (xc_loading(side, XC_KAIRI) && kairi_side_live[side]) return FN_KAIRI;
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

void fighter_names_reset(void) {
    s_fn_image[0] = s_fn_image[1] = -1;
}

void fighter_names_register(const char* id) {
    xc_site(id, FN_SITE_U1, FN_WORD_U1, fn_name_u);
    xc_site(id, FN_SITE_V1, FN_WORD_V1, fn_name_v);
    xc_site(id, FN_SITE_U2, FN_WORD_U2, fn_name_u);
    xc_site(id, FN_SITE_V2, FN_WORD_V2, fn_name_v);
}
