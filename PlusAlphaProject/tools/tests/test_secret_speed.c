/* Roda secret_speed.c sobre uma imagem de RAM: t.exe <ram> <saida> <lado> <modo> <id> <plugin> <vezes>. Imprime "aplicado guarda". */
#include "../../extra_mods/character_patches/secret_speed.c"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t ram[0x200000];
static int applied, guarded;
static const char* wanted;
static struct { const char* id; PSXModFunctionEntryCallback f; } hooks[4];
static int count;

const uint32_t cp_ovl_base[2] = {0x80043000u, 0x8008CA00u};
const uint32_t cp_pac_base[2] = {0x8004E800u, 0x80098200u};
uint32_t cp_side(const struct CPUState* cpu, uint8_t fighter) {      /* as in character_patches.c */
    const uint32_t side = (cpu->gpr[16] - CP_FIGHTER) / CP_FIGHTER_STEP;
    return psx_mod_read_byte(CP_MODE) == 1u && psx_mod_read_byte(cpu->gpr[16] + 2u) == fighter ? side : 2u;
}
uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_code_word(uint32_t a, uint32_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 4); }
void psx_mod_write_word(uint32_t a, uint32_t v) { psx_mod_write_code_word(a, v); }
void psx_mod_counter_add(const char* n, uint32_t v) { *(strstr(n, "guard") ? &guarded : &applied) += (int)v; }
int psx_mod_register_instruction_plugin(const char* id, uint32_t a, uint32_t w, PSXModFunctionEntryCallback f) {
    if (a == 0x8018ED60u && w == 0x0C064C9Bu && count < 4) { hooks[count].id = id; hooks[count++].f = f; }
    return 1;
}

int main(int argc, char** argv) {
    static struct CPUState cpu;
    if (argc < 8) return 2;
    const uint32_t side = (uint32_t)atoi(argv[3]);
    FILE* f = fopen(argv[1], "rb");
    if (!f || fread(ram, 1, sizeof(ram), f) != sizeof(ram)) return 3;
    fclose(f);
    ram[0x1DC9D0] = (uint8_t)atoi(argv[4]);
    ram[0x1D4EA2 + side * 0x1528] = (uint8_t)atoi(argv[5]);
    wanted = argv[6];
    cpu.gpr[16] = CP_FIGHTER + side * CP_FIGHTER_STEP;
    cpu.gpr[17] = cp_ovl_base[side];
    for (int k = atoi(argv[7]); k > 0; --k)
        for (int i = 0; i < count; ++i)
            if (!strcmp(hooks[i].id, wanted)) hooks[i].f(&cpu, CP_SITE_OVL);
    f = fopen(argv[2], "wb");
    if (!f || fwrite(ram, 1, sizeof(ram), f) != sizeof(ram)) return 4;
    fclose(f);
    printf("%d %d\n", applied, guarded);
    return 0;
}
