/* Level 3 Shungoku-Satsu: {address on side 1 (side 2 adds 0x49A00), new word, the disc's word}. */
#pragma once

#include <stdint.h>

#define SSP_ROWS 12u

/* Glide: 27 frames (it was 41) of 40 units (it was 20), as Evil Sakura's (tools/evil_sakura_recipe.py, SECRET_*).
 * Damage: 120 of 200 (60%; it was 150): the scene's hit record goes from level 0x18 to 0x1E, a fixed 60, and the scene calls
 * `hit2`, which applies it twice. hit2 sits in the zeroed tail of the overlay file. The last row is in the fighter's PAC. */
static const uint32_t ssp_akuma[SSP_ROWS][3] = {      /* PL10 (Akuma) and PL11 (Shin Akuma), the same code */
    {0x80047F28u, 0x3402001Au, 0x34020028u},    /* ori v0,zero,frames - 1 */
    {0x80047F30u, 0x34020280u, 0x34020140u},    /* ori v0,zero,speed * 16 */
    {0x80048A3Cu, 0x0C0139C0u, 0x0C057015u},    /* scene: jal damage -> jal hit2 */
    {0x8004E700u, 0x27BDFFE8u, 0u},             /* hit2: addiu sp,sp,-0x18 */
    {0x8004E704u, 0xAFBF0010u, 0u},             /* sw ra,0x10(sp) */
    {0x8004E708u, 0x0C057015u, 0u},             /* jal damage (0x8015C054) */
    {0x8004E70Cu, 0x00000000u, 0u},             /* nop */
    {0x8004E710u, 0x8FBF0010u, 0u},             /* lw ra,0x10(sp) */
    {0x8004E714u, 0x02202021u, 0u},             /* move a0,s1 (the opponent) */
    {0x8004E718u, 0x08057015u, 0u},             /* j damage */
    {0x8004E71Cu, 0x27BD0018u, 0u},             /* addiu sp,sp,0x18 */
    {0x8008721Cu, 0x00001E00u, 0x00001800u},    /* PAC: hit record 70, level */
};
static const uint32_t ssp_evil_ryu[SSP_ROWS][3] = {   /* PL12 */
    {0x800477F8u, 0x3402001Au, 0x34020028u},
    {0x80047800u, 0x34020280u, 0x34020140u},
    {0x80047F08u, 0x0C0131C0u, 0x0C057015u},
    {0x8004C700u, 0x27BDFFE8u, 0u},
    {0x8004C704u, 0xAFBF0010u, 0u},
    {0x8004C708u, 0x0C057015u, 0u},
    {0x8004C70Cu, 0x00000000u, 0u},
    {0x8004C710u, 0x8FBF0010u, 0u},
    {0x8004C714u, 0x02202021u, 0u},
    {0x8004C718u, 0x08057015u, 0u},
    {0x8004C71Cu, 0x27BD0018u, 0u},
    {0x800868ECu, 0x00001E00u, 0x00001800u},
};
