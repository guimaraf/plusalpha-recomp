/* Included once in the title-local gpu.c, so the packet observer can use the
 * current draw area, texture window and packet provenance without exporting
 * private framework state or writing to emulated PS1 command memory. */
#include "fntrace.h"
#include "sfex_wide_scene.h"
#include "sfex_menu_packets.h"

static void sfex_video_reset_scene(void) {
    sfex_reset_stage_camera();
    sfex_tile_frame = UINT32_MAX;
    sfex_tile_fingerprint = 0;
    sfex_restore_moon_backdrop = 0;
    sfex_menu_scene = -1;
}

void sfex_video_set_gpu_mode(int enabled) {
    static struct {
        int full_2d, gte, backdrop, flat, phase;
    } previous;
    if (enabled != sfex_video_enabled) {
        if (enabled) {
            previous.full_2d = ws_full_2d;
            previous.gte = ws_gte_game_mode_cfg;
            previous.backdrop = ws_nw_backdrop;
            previous.flat = ws_nw_flat_backdrop;
            previous.phase = ws_nw_phase_backdrop;
            gpu_ws_set_gte_game_mode(1);
            gpu_ws_set_nw_flat_backdrop(0);
        } else {
            gpu_ws_set_full_2d(previous.full_2d);
            gpu_ws_set_gte_game_mode(previous.gte);
            gpu_ws_set_nw_backdrop(previous.backdrop);
            gpu_ws_set_nw_flat_backdrop(previous.flat);
            gpu_ws_set_nw_phase_backdrop(previous.phase);
        }
        sfex_video_reset_scene();
        sfex_video_enabled = enabled;
    }
    if (enabled) {
        const uint8_t *ram = memory_get_ram_ptr();
        if (ram)
            sfex_wide_frame(ram);
    }
}

PSX_MOD_CONSTRUCTOR(register_sfex_stage_camera) {
    psx_mod_register_instruction_plugin("sfex.local-enhancements.panorama", 0x801118C4u,
                                        0x3C031F80u, sfex_record_stage_camera);
}
