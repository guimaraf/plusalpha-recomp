/* Runs the Chun-Li patch over a RAM image: t.exe <ram> <out> <side> <mode> <id> <times> <canonical EX2 image or -> [list].
 * Prints "applied guard no_disc build_failed"; with `list`, calls the Command List hook after it and prints also the list address. */
#include "../../extra_mods/character_patches/character_patches.c"
#include "../../extra_mods/character_patches/ex2_patch.c"
#include "../../extra_mods/character_patches/chunli_patch.c"
#include <stdio.h>
#include <stdlib.h>

static uint8_t ram[0x200000];
static uint8_t* disc;
static uint64_t disc_size;
static int counts[5];
static PSXModFunctionEntryCallback overlay_hook, list_hook;

uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint16_t psx_mod_read_half(uint32_t a) { uint16_t v; memcpy(&v, ram + (a & 0x1FFFFF), 2); return v; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_byte(uint32_t a, uint8_t v) { ram[a & 0x1FFFFF] = v; }
void psx_mod_write_half(uint32_t a, uint16_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 2); }
void psx_mod_write_word(uint32_t a, uint32_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 4); }
void psx_mod_write_code_word(uint32_t a, uint32_t v) { psx_mod_write_word(a, v); }
int psx_mod_host_write_ram(uint32_t a, const void* p, uint32_t n) { memcpy(ram + (a & 0x1FFFFF), p, n); return 1; }
void psx_mod_counter_add(const char* n, uint32_t v) {
    static const char* const names[5] = {"patch.chunli_applied", "patch.chunli_guard", "patch.chunli_no_disc",
                                         "patch.chunli_build_failed", "patch.chunli_list"};
    for (int i = 0; i < 5; ++i) if (!strcmp(n, names[i])) counts[i] += (int)v;
}
int psx_mod_current_resource_file(const char* id, const char* path, const uint8_t** bytes, uint64_t* size) {
    const Ex2Disc d = {disc, disc_size, NULL};
    uint32_t n = 0;
    if (!disc || strcmp(id, "ex2-disc")) return 0;
    if (!strcmp(path, "SYSTEM.CNF")) { *bytes = disc; *size = 1; return 1; }   /* every real disc has it */
    if (!ex2_find_file(&d, path, bytes, &n)) return 0;
    *size = n;
    return 1;
}
int psx_mod_register_activation_plugin(const char* id, PSXModActivationCallback f) { (void)id; (void)f; return 1; }
int psx_mod_register_instruction_plugin(const char* id, uint32_t a, uint32_t w, PSXModFunctionEntryCallback f) {
    if (!strcmp(id, "explusalpha.patch.chunli") && a == 0x8018ED60u && w == 0x0C064C9Bu) overlay_hook = f;
    if (!strcmp(id, "explusalpha.patch.chunli") && a == 0x8018B3E8u && w == 0x00230821u) list_hook = f;
    return 1;
}

int main(int argc, char** argv) {
    static struct CPUState cpu;
    if (argc < 8) return 2;
    const uint32_t side = (uint32_t)atoi(argv[3]);
    FILE* f = fopen(argv[1], "rb");
    if (!f || fread(ram, 1, sizeof(ram), f) != sizeof(ram) || !overlay_hook || !list_hook) return 3;
    fclose(f);
    if (strcmp(argv[7], "-")) {
        f = fopen(argv[7], "rb");
        if (!f) return 3;
        fseek(f, 0, SEEK_END);
        disc_size = (uint64_t)ftell(f);
        rewind(f);
        disc = (uint8_t*)malloc((size_t)disc_size);
        if (!disc || fread(disc, 1, (size_t)disc_size, f) != disc_size) return 3;
        fclose(f);
    }
    ram[0x1DC9D0] = (uint8_t)atoi(argv[4]);
    ram[0x1D4EA2 + side * 0x1528] = (uint8_t)atoi(argv[5]);
    cpu.gpr[16] = 0x801D4EA0u + side * 0x1528u;
    cpu.gpr[17] = side ? 0x8008CA00u : 0x80043000u;
    for (int k = atoi(argv[6]); k > 0; --k) overlay_hook(&cpu, 0x8018ED60u);
    uint32_t list = 0;
    if (argc > 8) {
        cpu.gpr[2] = side * 0x1528u;
        cpu.gpr[3] = 4u * (uint32_t)atoi(argv[5]);
        cpu.gpr[29] = 0x801FE2D0u;
        list_hook(&cpu, 0x8018B3E8u);
        list = psx_mod_read_word(0x801B7CCCu + cpu.gpr[3]);
    }
    f = fopen(argv[2], "wb");
    if (!f || fwrite(ram, 1, sizeof(ram), f) != sizeof(ram)) return 4;
    fclose(f);
    printf("%d %d %d %d %d %u\n", counts[0], counts[1], counts[2], counts[3], counts[4], list);
    return 0;
}
