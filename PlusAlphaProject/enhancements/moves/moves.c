#include "moves.h"
#include "cpu_state.h"
#include "host_overlay.h"
#include "mod_plugins.h"
#include "psx_netplay.h"
#include "replay.h"
#include "roster.h"
#include "stick.h"

extern int sfex_option_moves(void);
extern uint8_t *memory_get_ram_ptr(void);

/* Offsets in the SLUS-00548 guest's little-endian RAM. */
enum {
    SCENE = 0x1d39b8, PHASE = 0x1d39b9, HUMAN_PLAYERS = 0x1d39e4,
    GUEST_PAUSED = 0x1c2e22, PLAYER = 0x1d4ea0, OPPONENT = PLAYER + 0x1528,
    COMMANDS = PLAYER + 0x1340, MAX_SLOT = 76
};
static struct SfexStick stick;
static struct PendingMove {
    unsigned frames, fighter, slot, buttons;
} pending;

void sfex_moves_reset(void) {
    stick.armed = 0;
    pending.frames = 0;
    replay_clear();
}

static int moves_enabled(void) {
    return sfex_option_moves() && !psx_netplay_active();
}

static uint32_t guest_word(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int faces_left(const uint8_t *ram) {
    uint32_t foe = guest_word(ram + PLAYER + 0x68) & 0x1fffffff;
    if (foe == OPPONENT) {
        int32_t x = (int32_t)guest_word(ram + PLAYER + 0x10);
        int32_t other_x = (int32_t)guest_word(ram + OPPONENT + 0x10);
        if (x != other_x) return x > other_x;
    }
    return (ram[PLAYER + 0x70] & 4) != 0;
}

static enum SfexGesture relative_gesture(enum SfexGesture gesture, int left) {
    static const enum SfexGesture reversed[] = {
        SFEX_GESTURE_NONE, SFEX_GESTURE_LEFT, SFEX_GESTURE_UP, SFEX_GESTURE_RIGHT,
        SFEX_GESTURE_DOWN, SFEX_GESTURE_DOWN_RIGHT, SFEX_GESTURE_DOWN_LEFT,
        SFEX_GESTURE_UP_RIGHT, SFEX_GESTURE_UP_LEFT
    };
    return left ? reversed[gesture] : gesture;
}

void sfex_moves_frame(void) {
    if (!moves_enabled()) {
        sfex_moves_reset();
        return;
    }
    const uint8_t *ram = memory_get_ram_ptr();
    if (!ram || ram[SCENE] != 1 || ram[PHASE] < 4) {
        sfex_moves_reset();
        return;
    }
    int playback = (ram[REPLAY_FLAGS] & 0x60) != 0;
    if (!playback) replay_track_writer(ram);
    unsigned fighter = ram[PLAYER + 2];
    int eligible = ram[PHASE] == 4 && !playback && !ram[GUEST_PAUSED] &&
        !psx_host_pause_depth() && (ram[HUMAN_PLAYERS] & 1) &&
        !(ram[PLAYER + 0x70] & 2) && fighter < 26;
    if (!eligible || fighter != pending.fighter) pending.frames = 0;
    else if (pending.frames) --pending.frames;
    enum SfexGesture gesture = read_gesture(&stick, psx_mod_read_local_pad_sticks, eligible);
    if (!gesture) return;
    unsigned slot, buttons, cost;
    if (!sfex_roster_move(fighter, relative_gesture(gesture, faces_left(ram)),
                          ram + PLAYER, &slot, &buttons, &cost)) return;
    if (ram[PLAYER + 0x1515] < cost) return;
    pending = (struct PendingMove){4, fighter, slot, buttons};
}

/* Runs just before SLUS-00548 copies the native command decoder's v0 into
   s3. The fighter overlay retains its stance, range and cancel checks. */
void sfex_moves_instruction(struct CPUState *cpu, uint32_t pc) {
    if (!cpu || (pc & 0x1fffffff) != 0x158558) return;
    uint32_t *gpr = cpu->gpr;
    if (!moves_enabled() || (gpr[16] & 0x1fffffff) != PLAYER) return;
    const uint8_t *ram = memory_get_ram_ptr();
    if (!ram || ram[SCENE] != 1 || ram[PLAYER + 2] >= 26) return;
    unsigned command = gpr[18] & 0x1fffffff;
    if (command < COMMANDS || command > COMMANDS + MAX_SLOT * 4 ||
        (command - COMMANDS) % 4) return;
    unsigned slot = (command - COMMANDS) / 4;
    if (ram[REPLAY_FLAGS] & 0x60) {
        gpr[2] |= replay_lookup(ram, slot);
        return;
    }
    if (pending.frames && slot == pending.slot && ram[PLAYER + 2] == pending.fighter) {
        replay_record(ram, slot, pending.buttons);
        gpr[2] |= pending.buttons;
        pending.frames = 0;
    }
}

PSX_MOD_CONSTRUCTOR(register_sfex_moves) {
    const char *id = "sfex.local-enhancements.moves";
    psx_mod_register_savestate_plugin(id, sfex_moves_reset);
    psx_mod_register_vblank_plugin(id, sfex_moves_frame);
    psx_mod_register_instruction_plugin(id, 0x80158558u, 0x00409821u,
                                        sfex_moves_instruction);
}
