/* Internal interface of Blanka's files. The entry points called from extra_characters.c are declared in
 * ../extra_characters.h. */
#pragma once

#include <stdint.h>

#include "../extra_characters.h"

#define XC_BLANKA_EX2_ID 0x10u

extern Ex2Pac blanka_pacs[3];       /* his PAC per costume, built on first use */

/* The PAC in RAM of `side` still is one of ours: 1..3 = index + 1, 0 = none. */
int blanka_pac_live(uint32_t side);

int blanka_moves_live(uint32_t side);           /* blanka_moves.c: the side's overlay has his moves */
int blanka_own_code(uint32_t ra);               /* a return address (side 1 terms) in his code */
void blanka_moves_reset(void);
void blanka_moves_register(const char* id);
void blanka_moves_sync(uint32_t side);          /* after a state load, like the next one */
void blanka_voice_sync(uint32_t side);
void blanka_voice_register(const char* id);     /* blanka_voice.c */
void blanka_voice_reset(void);
/* blanka_effects.c: electricity, aura of the Super Electricity, waves of the Ground Shave */
struct CPUState;
void blanka_effects_register(const char* id);
void blanka_effects_clear(uint32_t side);
void blanka_effects_texture(Ex2Pac* pac);
/* The two faces of a costume, from its page (own texture already applied) and the KAO; `map`: original index -> new one, NULL =
 * the page is the EX2's. */
void blanka_effects_faces(Ex2Pac* pac, uint32_t costume, const uint8_t* map);
void blanka_effects_draw(struct CPUState* cpu, uint32_t side, uint32_t fighter, uint32_t now);
void blanka_effects_shock(uint32_t side);       /* side = Blanka's: his opponent was hit by electricity */
