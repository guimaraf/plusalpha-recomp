/* Runs a Character Patches plugin over a RAM image: t.exe <ram> <out> <plugin id> <side> <mode> <fighter> <times> <canonical EX2 image or -> [list].
 * Calls the PAC hook of the side and then the overlay hook, `times` times; with `list`, the Command List hook after them. Prints
 * "applied guard no_disc build_failed sheet list <list address>", the counters of every fighter added up. */
#include "../../extra_mods/character_patches/character_patches.c"
#include "../../extra_mods/character_patches/ex2_patch.c"
#include "../../extra_mods/character_patches/ex2_fighters.c"
#include <stdio.h>
#include <stdlib.h>

static uint8_t ram[0x200000];
static uint8_t* disc;
static uint64_t disc_size;
static int counts[6];
static struct { char id[48]; uint32_t site; PSXModFunctionEntryCallback call; } hooks[64];
static int nhooks;

uint8_t psx_mod_read_byte(uint32_t a) { return ram[a & 0x1FFFFF]; }
uint32_t psx_mod_read_word(uint32_t a) { uint32_t v; memcpy(&v, ram + (a & 0x1FFFFF), 4); return v; }
void psx_mod_write_byte(uint32_t a, uint8_t v) { ram[a & 0x1FFFFF] = v; }
void psx_mod_write_half(uint32_t a, uint16_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 2); }
void psx_mod_write_word(uint32_t a, uint32_t v) { memcpy(ram + (a & 0x1FFFFF), &v, 4); }
void psx_mod_write_code_word(uint32_t a, uint32_t v) { psx_mod_write_word(a, v); }
int psx_mod_host_write_ram(uint32_t a, const void* p, uint32_t n) { memcpy(ram + (a & 0x1FFFFF), p, n); return 1; }
void psx_mod_counter_add(const char* n, uint32_t v) {
    static const char* const ends[6] = {"_applied", "_guard", "_no_disc", "_build_failed", "_sheet", "_list"};
    if (!strcmp(n, "patch.pullum_applied") || !strcmp(n, "patch.pullum_guard")) return;      /* the Drill Purrus has its own test */
    for (int i = 0; i < 6; ++i) {
        const size_t a = strlen(n), b = strlen(ends[i]);
        if (a > b && !strcmp(n + a - b, ends[i])) counts[i] += (int)v;
    }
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
uint16_t psx_mod_read_half(uint32_t a) { uint16_t v; memcpy(&v, ram + (a & 0x1FFFFF), 2); return v; }
uint32_t psx_mod_call_guest(struct CPUState* c, uint32_t f, uint32_t ra, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3) {
    (void)c; (void)f; (void)ra; (void)a0; (void)a1; (void)a2; (void)a3;
    return 0;
}
int psx_mod_register_function_entry_plugin(const char* id, uint32_t a, PSXModFunctionEntryCallback f) { (void)id; (void)a; (void)f; return 1; }
int psx_mod_register_activation_plugin(const char* id, PSXModActivationCallback f) { (void)id; (void)f; return 1; }
int psx_mod_register_instruction_plugin(const char* id, uint32_t a, uint32_t w, PSXModFunctionEntryCallback f) {
    (void)w;
    snprintf(hooks[nhooks].id, sizeof(hooks[nhooks].id), "%s", id);
    hooks[nhooks].site = a;
    hooks[nhooks++].call = f;
    return 1;
}

static void fire(const char* id, struct CPUState* cpu, uint32_t site) {
    for (int i = 0; i < nhooks; ++i)
        if (hooks[i].site == site && !strcmp(hooks[i].id, id)) hooks[i].call(cpu, site);
}

int main(int argc, char** argv) {
    static struct CPUState cpu;
    if (argc < 9) return 2;
    const char* id = argv[3];
    const uint32_t side = (uint32_t)atoi(argv[4]);
    FILE* f = fopen(argv[1], "rb");
    if (!f || fread(ram, 1, sizeof(ram), f) != sizeof(ram)) return 3;
    fclose(f);
    if (strcmp(argv[8], "-")) {
        f = fopen(argv[8], "rb");
        if (!f) return 3;
        fseek(f, 0, SEEK_END);
        disc_size = (uint64_t)ftell(f);
        rewind(f);
        disc = (uint8_t*)malloc((size_t)disc_size);
        if (!disc || fread(disc, 1, (size_t)disc_size, f) != disc_size) return 3;
        fclose(f);
    }
    ram[0x1DC9D0] = (uint8_t)atoi(argv[5]);
    ram[0x1D4EA2 + side * 0x1528] = (uint8_t)atoi(argv[6]);
    cpu.gpr[16] = 0x801D4EA0u + side * 0x1528u;
    cpu.gpr[17] = side ? 0x8008CA00u : 0x80043000u;
    for (int k = atoi(argv[7]); k > 0; --k) {
        fire(id, &cpu, side ? 0x8018E5D0u : 0x8018E4F0u);
        fire(id, &cpu, 0x8018ED60u);
    }
    uint32_t list = 0;
    if (argc > 9) {
        cpu.gpr[2] = side * 0x1528u;
        cpu.gpr[3] = 4u * (uint32_t)atoi(argv[6]);
        cpu.gpr[29] = 0x801FE2D0u;
        fire(id, &cpu, 0x8018B3E8u);
        list = psx_mod_read_word(0x801B7CCCu + cpu.gpr[3]);
    }
    f = fopen(argv[2], "wb");
    if (!f || fwrite(ram, 1, sizeof(ram), f) != sizeof(ram)) return 4;
    fclose(f);
    printf("%d %d %d %d %d %d %u\n", counts[0], counts[1], counts[2], counts[3], counts[4], counts[5], list);
    return 0;
}
