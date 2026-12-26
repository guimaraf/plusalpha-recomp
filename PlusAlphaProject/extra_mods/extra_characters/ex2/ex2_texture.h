/* Own texture of an imported EX2 fighter (docs/IMPORTAR_LUTADOR_EX2.md, "Textura propria"). Plain C, no mod API:
 * the plugin (<fighter>_model.c) and the parity tests (tools/tests/test_ex2_*_parity.c) both call it. */
#pragma once

#include <stdint.h>

typedef struct { uint8_t costume, pal; uint16_t color[16]; } Ex2TexPal;
typedef struct { uint8_t costume, y, x0; uint16_t len; } Ex2TexRun;     /* len indices: hex digits of hex[costume], in order */

/* tools/<fighter>_texture_edits.json as <fighter>_texture_recipe.h (tools/ex2_texture_recipe.py). */
typedef struct Ex2Texture {
    uint32_t page_crc, pals_crc[3];                 /* the EX2's 256x256 page and 16 palettes of each costume (CRC32) */
    uint32_t page_crc_after[3], pals_crc_after[3];
    const Ex2TexPal* pals;
    uint32_t npals;
    const Ex2TexRun* runs;
    uint32_t nruns;
    const char* hex[3];
} Ex2Texture;

/* Applies `t` to the costume TIM inside `pac`, a PAC built by ex2_build_pac for costume 0..2: new palettes and new
 * indices on the texels of the model. Only when the TIM still holds the EX2's original page and palettes and the result
 * matches the recorded CRCs. Returns 1 when applied, 0 when the guard failed (the PAC is left untouched). */
int ex2_texture_apply(uint8_t* pac, uint32_t size, uint32_t costume, const Ex2Texture* t);

/* The 256x256 page (4 bpp, 128 bytes per row, left texel in the low nibble) of the costume TIM, or NULL. */
uint8_t* ex2_texture_page(uint8_t* pac, uint32_t size);
