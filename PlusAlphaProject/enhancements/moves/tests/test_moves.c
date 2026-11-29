/* Tests the public game-plugin callbacks against an isolated guest RAM image. */
#include "cpu_state.h"
#include "mod_plugins.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint8_t ram[2 * 1024 * 1024];
static uint8_t axes[4];
static int enabled = 1, online, paused;
static PSXModVBlankCallback frame, restore;
static PSXModFunctionEntryCallback accept;
static const char id[] = "sfex.local-enhancements.moves";
enum {
    PLAYER = 0x1d4ea0, OTHER = PLAYER + 0x1528, COMMANDS = PLAYER + 0x1340,
    PC = 0x80158558u, FLAGS = 0x1d3bed, TICK = 0x1d3bec, RUNS = 0x1c2e28,
    WRITER = 0x1c3628, READER = 0x1ebbfc
};

int sfex_option_moves(void) { return enabled; }
int psx_netplay_active(void) { return online; }
int psx_host_pause_depth(void) { return paused; }
uint8_t *memory_get_ram_ptr(void) { return ram; }
int psx_mod_read_local_pad_sticks(uint32_t port, uint8_t out[4]) {
    assert(port == 0);
    memcpy(out, axes, sizeof(axes));
    return 1;
}
int psx_mod_register_savestate_plugin(const char *name, PSXModActivationCallback cb) {
    assert(strcmp(name, id) == 0);
    restore = cb;
    return 1;
}
int psx_mod_register_vblank_plugin(const char *name, PSXModVBlankCallback cb) {
    assert(strcmp(name, id) == 0);
    frame = cb;
    return 1;
}
int psx_mod_register_instruction_plugin(const char *name, uint32_t pc, uint32_t word,
                                        PSXModFunctionEntryCallback cb) {
    assert(strcmp(name, id) == 0 && pc == PC && word == 0x00409821u);
    accept = cb;
    return 1;
}
static void put32(unsigned offset, uint32_t value) {
    for (unsigned i = 0; i < 4; ++i) ram[offset + i] = (uint8_t)(value >> (8*i));
}
static void tilt(uint8_t x, uint8_t y) {
    axes[2] = x;
    axes[3] = y;
    frame();
}
static void gesture(uint8_t x, uint8_t y) {
    tilt(128, 128);
    tilt(x, y);
}
static unsigned strength(unsigned actor, unsigned slot) {
    CPUState cpu = {0};
    cpu.gpr[16] = 0x80000000u + actor;
    cpu.gpr[18] = 0x80000000u + COMMANDS + slot * 4;
    cpu.gpr[2] = 1;
    accept(&cpu, PC);
    assert(cpu.gpr[2] & 1); /* Genuine input bits must survive the shortcut. */
    return cpu.gpr[2] & ~1u;
}
int main(void) {
    assert(frame && restore && accept);
    ram[0x1d39b8] = 1; /* fight scene */
    ram[0x1d39b9] = 4; /* live controls */
    ram[0x1d39e4] = 1; /* human player one */
    ram[PLAYER + 2] = 13; /* Ken */
    put32(PLAYER + 0x68, 0x80000000u + OTHER);
    put32(OTHER + 0x10, 200);
    ram[WRITER] = ram[READER] = 8;
    ram[RUNS + 2 * 8] = 5;
    ram[TICK] = 24;
    restore();

    tilt(255, 128);
    assert(!strength(PLAYER, 0)); /* Must start from neutral. */
    gesture(255, 128);
    assert(!strength(OTHER, 0));
    assert(strength(PLAYER, 0) == 0x800); /* Slow Hadouken. */
    tilt(255, 128);
    assert(!strength(PLAYER, 0));
    ram[FLAGS] = 0x20;
    frame();
    assert(strength(PLAYER, 0) == 0x800);
    assert(!strength(PLAYER, 0)); /* Exactly once during replay. */
    restore();
    assert(!strength(PLAYER, 0));
    ram[FLAGS] = 0;

    gesture(128, 0);
    assert(strength(PLAYER, 1) == 0x080); /* Heavy Shoryuken. */
    put32(PLAYER + 0x10, 400);
    gesture(0, 128);
    assert(strength(PLAYER, 0) == 0x800); /* Forward after crossing over. */
    gesture(128, 255);
    assert(!strength(PLAYER, 5));
    ram[PLAYER + 0x1515] = 50;
    gesture(128, 255);
    assert(strength(PLAYER, 5) == 0x100);

    gesture(0, 128);
    enabled = 0;
    assert(!strength(PLAYER, 0));
    frame();
    enabled = 1;
    assert(!strength(PLAYER, 0));
    online = 1;
    gesture(0, 128);
    assert(!strength(PLAYER, 0));
    online = 0;
    paused = 1;
    gesture(0, 128);
    assert(!strength(PLAYER, 0));
    paused = 0;
    gesture(0, 128);
    for (int i = 0; i < 4; ++i) frame();
    assert(!strength(PLAYER, 0));

    ram[PLAYER + 2] = 18; /* Evil Ryu */
    gesture(0, 0);
    assert(strength(PLAYER, 73) == 0x100);
    ram[PLAYER + 2] = 16; /* Airborne Akuma */
    ram[PLAYER + 0x1513] = 3;
    gesture(0, 128);
    assert(strength(PLAYER, 6) == 0x800);
    puts("PASS: registration, facing, strength, meter, replay, restore, offline, pause, air and extended slots");
    return 0;
}
