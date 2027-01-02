/* Runs zangief_daikaku_hit over a RAM image: t.exe <ram> <out> <victim address>. Prints the guest calls it made. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mod_plugins.h"
#include "cpu_state.h"
#include "../../extra_mods/character_patches/zangief_patch_recipe.h"

static uint8_t ram[0x200000];
uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint16_t psx_mod_read_half(uint32_t a) { uint16_t v; memcpy(&v, ram + (a & 0x1FFFFF), 2); return v; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_byte(uint32_t a, uint8_t v) { ram[a & 0x1FFFFF] = v; }
void psx_mod_write_half(uint32_t a, uint16_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 2); }
void psx_mod_write_word(uint32_t a, uint32_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 4); }
uint32_t psx_mod_call_guest(struct CPUState* cpu, uint32_t f, uint32_t ra, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3) {
    (void)cpu; (void)ra; (void)a0; (void)a2; (void)a3;
    printf("%X:%u ", f, a1);
    return f == 0x80123BA8u ? 0x80001000u : f == 0x80123A94u ? 0x80001100u : 0;
}
#include "../../extra_mods/character_patches/zangief_daikaku.h"

int main(int argc, char** argv) {
    static struct CPUState cpu;
    FILE* f = argc > 3 ? fopen(argv[1], "rb") : NULL;
    if (!f || fread(ram, 1, sizeof(ram), f) != sizeof(ram)) return 3;
    fclose(f);
    (void)zgp_patch;
    zangief_daikaku_hit(&cpu, (uint32_t)strtoul(argv[3], NULL, 16));
    f = fopen(argv[2], "wb");
    if (!f || fwrite(ram, 1, sizeof(ram), f) != sizeof(ram)) return 4;
    fclose(f);
    return 0;
}
