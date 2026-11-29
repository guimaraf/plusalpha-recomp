#ifndef PLUSALPHA_MOVES_H
#define PLUSALPHA_MOVES_H

#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

void sfex_moves_frame(void);
struct CPUState;
void sfex_moves_instruction(struct CPUState *cpu, uint32_t pc);
void sfex_moves_reset(void);

#ifdef __cplusplus
}
#endif
#endif
