/* Internal interface of Sagat's files (sagat_model.c, sagat_moves.c, sagat_voice.c). The entry
 * points called from extra_characters.c are declared in ../extra_characters.h. */
#pragma once

#include <stdint.h>

#include "../extra_characters.h"

#define XC_SAGAT_EX2_ID  0x16u
#define SG_OVL_READ      0x9800u     /* Ryu's overlay (0x95F0 bytes) as the game reads it: whole sectors */

extern Ex2Pac sagat_pacs[3];         /* Sagat's PAC per costume, built on first use */

/* The PAC in RAM of `side` still is one of ours: 1..3 = index + 1, 0 = none. */
int sagat_pac_live(uint32_t side);

void sagat_voice_reset(void);
void sagat_voice_sync(uint32_t side);        /* after a state load */
void sagat_voice_register(const char* id);   /* sagat_voice.c: bank, voice line, pain line */
void sagat_moves_register(const char* id);   /* sagat_moves.c: ball shock enter/leave */
