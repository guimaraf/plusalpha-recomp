/* Internal interface of the files of the EX2 Kairi. The entry points called from extra_characters.c are declared in
 * ../extra_characters.h. */
#pragma once

#include <stdint.h>

#include "../extra_characters.h"

#define XC_KAIRI_EX2_ID 0x00u

extern Ex2Pac kairi_pacs[3];        /* his PAC per costume, built on first use */

/* The PAC in RAM of `side` still is one of ours: 1..3 = index + 1, 0 = none. */
int kairi_pac_live(uint32_t side);

int kairi_moves_live(uint32_t side);            /* kairi_moves.c: the side's overlay has his moves */
int kairi_own_code(uint32_t ra);                /* a return address (side 1 terms) in his code */
void kairi_moves_reset(void);
void kairi_moves_register(const char* id);      /* his blasts against fireballs */
void kairi_moves_sync(uint32_t side);           /* after a state load, like the next one */
void kairi_voice_sync(uint32_t side);
void kairi_voice_register(const char* id);      /* kairi_voice.c */
void kairi_voice_reset(void);

/* kairi_hands.c: the flames in his hands with one bar or more */
int kairi_hands_texture(Ex2Pac* pac, uint8_t* sheet);
void kairi_hands_clear(uint32_t side);
void kairi_hands_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now);
