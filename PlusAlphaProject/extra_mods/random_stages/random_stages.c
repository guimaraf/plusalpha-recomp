/* Random Stages (Versus only).
 *
 * The pre-fight handler (scene 13, runs once per match) stores the stage id in
 * 0x801D39C0 at 0x80172F94 (v0 = table 0x801B64D0[fighter id]), and the fighter
 * id used for music selection in 0x801DCA3B at 0x80173354. We replace only the
 * value in $v0 right before each store, through guarded instruction callbacks:
 * no guest RAM is written and no guest code is called. Inactive plans (and
 * online matches, where the mod plan is cleared) leave the stock behavior. */
#include "mod_plugins.h"
#include "cpu_state.h"

#include <stdint.h>
#include <string.h>
#include <time.h>

#define RS_MODE_ADDR     0x801DC9D0u /* game mode byte: 1 = Versus */
#define RS_STAGE_TABLE   0x801B64D0u /* fighter id (0..25) -> stage id */
#define RS_STAGE_OUT     0x801D39C0u /* stage id written by the handler */
#define RS_FIGHTERS      26u
#define RS_SITE_STAGE    0x80172F94u /* sb v0, 0x39C0(at) */
#define RS_WORD_STAGE    0xA02239C0u
#define RS_SITE_MUSIC    0x80173354u /* sb v0, -0x35C5(at) */
#define RS_WORD_MUSIC    0xA022CA3Bu
#define RS_MODE_VERSUS   1u

static uint64_t s_rng;
static int s_music_character; /* option "music" == "character" */

/* splitmix64: small, well mixed, any nonzero or zero seed works. */
static uint64_t rs_next(void) {
    uint64_t z = (s_rng += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

static void random_stages_activate(void) {
    static uint64_t counter;
    char value[16] = "";
    uint64_t seed = (uint64_t)time(NULL) * 0x100000001B3ull;
    seed ^= (uint64_t)clock() << 32;
    seed ^= (uint64_t)(uintptr_t)&seed;       /* ASLR entropy */
    seed ^= ++counter * 0xD6E8FEB86659FD93ull;
    s_rng = seed;
    if (s_rng == 0) s_rng = 0x9E3779B97F4A7C15ull;

    /* Option read works here: the runtime sets the plugin context during
     * activation. Unknown/unreadable value keeps the "stage" default. */
    s_music_character = 0;
    if (psx_mod_current_option_value("music", value, sizeof(value)) &&
        strcmp(value, "character") == 0)
        s_music_character = 1;
}

static void random_stages_stage(struct CPUState* cpu, uint32_t address) {
    uint8_t set[RS_FIGHTERS];
    uint32_t count = 0;
    uint32_t i, j;
    (void)address;
    if (psx_mod_read_byte(RS_MODE_ADDR) != RS_MODE_VERSUS) {
        psx_mod_counter_add("random_stages.stage_skip_mode", 1);
        return;
    }
    /* Distinct stage ids of the fighter table, ascending. Special-mode stages
     * (not in the table) are therefore never drawn. */
    for (i = 0; i < RS_FIGHTERS; ++i) {
        uint8_t v = psx_mod_read_byte(RS_STAGE_TABLE + i);
        for (j = 0; j < count && set[j] < v; ++j) {}
        if (j < count && set[j] == v) continue;
        for (uint32_t k = count; k > j; --k) set[k] = set[k - 1];
        set[j] = v;
        ++count;
    }
    if (!count) {
        psx_mod_counter_add("random_stages.stage_empty", 1);
        return;
    }
    cpu->gpr[2] = set[rs_next() % count];
    psx_mod_counter_add("random_stages.stage_applied", 1);
}

static void random_stages_music(struct CPUState* cpu, uint32_t address) {
    uint8_t stage;
    uint32_t i;
    (void)address;
    if (psx_mod_read_byte(RS_MODE_ADDR) != RS_MODE_VERSUS) return;
    if (s_music_character) {
        psx_mod_counter_add("random_stages.music_character", 1);
        return;
    }
    /* The stage was stored by the hook above (the handler stores it first);
     * use the lowest fighter id owning it so its theme follows the stage. */
    stage = psx_mod_read_byte(RS_STAGE_OUT);
    for (i = 0; i < RS_FIGHTERS; ++i) {
        if (psx_mod_read_byte(RS_STAGE_TABLE + i) == stage) {
            cpu->gpr[2] = i;
            psx_mod_counter_add("random_stages.music_stage", 1);
            return;
        }
    }
    psx_mod_counter_add("random_stages.music_no_owner", 1);
}

PSX_MOD_CONSTRUCTOR(psx_register_random_stages_plugin) {
    static const char id[] = "explusalpha.random-stages";
    (void)psx_mod_register_activation_plugin(id, random_stages_activate);
    (void)psx_mod_register_instruction_plugin(id, RS_SITE_STAGE, RS_WORD_STAGE,
                                              random_stages_stage);
    (void)psx_mod_register_instruction_plugin(id, RS_SITE_MUSIC, RS_WORD_MUSIC,
                                              random_stages_music);
}
