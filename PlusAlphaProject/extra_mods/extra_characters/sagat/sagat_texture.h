/* Sagat's own texture (docs/IMPORTAR_LUTADOR_EX2.md, "Textura propria do Sagat"). Plain C, no mod API:
 * the plugin (sagat_model.c) and the parity test (tools/tests/test_ex2_fighter_parity.c) both call it. */
#pragma once

#include <stdint.h>

/* Applies tools/sagat_texture_edits.json (as sagat_texture_recipe.h) to the costume TIM inside `pac`, a PAC built by
 * ex2_build_pac for costume 0..2: new palettes and new indices on the texels of the model. Only when the TIM still
 * holds the EX2's original page and palettes (CRC32 guards) and the result matches the recorded CRCs.
 * Returns 1 when applied, 0 when the guard failed (the PAC is left untouched). */
int sagat_texture_apply(uint8_t* pac, uint32_t size, uint32_t costume);
