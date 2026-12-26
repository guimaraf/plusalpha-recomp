/* Internal interface of Hayate's files. The entry points called from extra_characters.c are declared in
 * ../extra_characters.h. */
#pragma once

#include <stdint.h>

#include "../extra_characters.h"

struct CPUState;

#define XC_HAYATE_EX2_ID 0x1Eu

extern Ex2Pac hayate_pacs[3];        /* his PAC per costume, built on first use */

/* The PAC in RAM of `side` still is one of ours: 1..3 = index + 1, 0 = none. */
int hayate_pac_live(uint32_t side);

int hayate_moves_live(uint32_t side);           /* hayate_moves.c: the side's overlay has his moves */
int hayate_own_code(uint32_t ra);               /* a return address (side 1 terms) in his code */
void hayate_moves_register(const char* id);
void hayate_moves_reset(void);
void hayate_moves_sync(uint32_t side);          /* after a state load, like the next two */
void hayate_voice_sync(uint32_t side);
void hayate_effects_clear(uint32_t side);
void hayate_voice_register(const char* id);     /* hayate_voice.c */
void hayate_voice_reset(void);
/* hayate_effects.c: waves of the Kamaitachi, trail of the swords */
void hayate_effects_texture(Ex2Pac* pac);
void hayate_effects_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now);
void hayate_effects_skirt(struct CPUState* cpu, uint32_t bone, uint32_t mesh, uint32_t packets);
