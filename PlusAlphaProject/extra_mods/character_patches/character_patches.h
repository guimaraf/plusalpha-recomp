/* What the plugins of the Character Patches package share (character_patches.c). */
#pragma once

#include <stdint.h>

struct CPUState;

#define CP_SITE_OVL     0x8018ED60u /* first instruction after the overlay read; s0 = fighter, s1 = overlay base */
#define CP_WORD_OVL     0x0C064C9Bu
#define CP_MODE         0x801DC9D0u /* game mode byte: 1 = Versus */
#define CP_FIGHTER      0x801D4EA0u /* side 1; +2 = fighter id */
#define CP_FIGHTER_STEP 0x1528u

extern const uint32_t cp_ovl_base[2], cp_pac_base[2];

uint32_t cp_crc_step(uint32_t crc, uint8_t byte);       /* CRC-32, before the final complement */
uint32_t cp_crc(uint32_t address, uint32_t bytes);      /* CRC-32 of guest memory */
uint32_t cp_side(const struct CPUState* cpu, uint8_t fighter);
