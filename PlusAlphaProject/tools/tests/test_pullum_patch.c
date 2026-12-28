/* Roda o plugin Character Patches sobre uma imagem de RAM: t.exe <ram> <saida> <lado> <modo> <id> <vezes>.
 * Imprime "aplicado guarda". */
#include "../../extra_mods/character_patches/character_patches.c"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t ram[0x200000];
static int applied, guarded;
static PSXModFunctionEntryCallback hook;

uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint16_t psx_mod_read_half(uint32_t a) { uint16_t v; memcpy(&v, ram + (a & 0x1FFFFF), 2); return v; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_byte(uint32_t a, uint8_t v) { ram[a & 0x1FFFFF] = v; }
void psx_mod_write_half(uint32_t a, uint16_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 2); }
void psx_mod_write_word(uint32_t a, uint32_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 4); }
void psx_mod_write_code_word(uint32_t a, uint32_t v) { psx_mod_write_word(a, v); }
void psx_mod_counter_add(const char* n, uint32_t v) { *(strstr(n, "guard") ? &guarded : &applied) += (int)v; }
int psx_mod_register_instruction_plugin(const char* id, uint32_t a, uint32_t w, PSXModFunctionEntryCallback f) {
    if (!strcmp(id, "explusalpha.patch.pullum") && a == 0x8018ED60u && w == 0x0C064C9Bu) hook = f;
    return 1;
}

int main(int argc, char** argv) {
    static struct CPUState cpu;
    if (argc < 7) return 2;
    const uint32_t side = (uint32_t)atoi(argv[3]);
    FILE* f = fopen(argv[1], "rb");
    if (!f || fread(ram, 1, sizeof(ram), f) != sizeof(ram) || !hook) return 3;
    fclose(f);
    ram[0x1DC9D0] = (uint8_t)atoi(argv[4]);
    ram[0x1D4EA2 + side * 0x1528] = (uint8_t)atoi(argv[5]);
    cpu.gpr[16] = 0x801D4EA0u + side * 0x1528u;
    cpu.gpr[17] = side ? 0x8008CA00u : 0x80043000u;
    for (int k = atoi(argv[6]); k > 0; --k) hook(&cpu, 0x8018ED60u);
    f = fopen(argv[2], "wb");
    if (!f || fwrite(ram, 1, sizeof(ram), f) != sizeof(ram)) return 4;
    fclose(f);
    printf("%d %d\n", applied, guarded);
    return 0;
}
