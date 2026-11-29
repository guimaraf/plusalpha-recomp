#ifndef SFEX_WIDE_SCENE_H
#define SFEX_WIDE_SCENE_H

static int sfex_menu_scene = -1;

static int sfex_is_menu(void) { return sfex_menu_scene == 1; }

static void sfex_wide_frame(const unsigned char *ram) {
    /* Same MDEC grace as gpu_ws_present_native_43(). Keep its normal
     * decision for decoded video, including 15-bit movies and transitions. */
    /* The attract-mode fight and mode select both report scene 7, phase 4.
     * The renderer stamps a scene after 48 projected vertices, which the
     * actual menu tiles do not generate. Keep its 3D paths for that vignette. */
    int has_world = (unsigned)s_frame_count - ws_last_world3d_stamp <= 2u;
    /* Phases 0 and 1 inside scene 1 draw the flat stage/versus card.
     * Other match
     * phases include the 3D fighter-intro camera, rounds, replay and poses. */
    int frontend = ram[0x1d39b8] != 1 || ram[0x1d39b9] <= 1;
    int menu = fntrace_is_game_started() && frontend && !has_world && !gpu_display_is_depth24() &&
               !mdec_recently_active(30);
    if (menu == sfex_menu_scene)
        return;
    sfex_menu_scene = menu;
    /* During matches the base game.toml enables the two stage-backdrop
     * helpers. Neither helper can tell menu lettering from stage sky. */
    gpu_ws_set_nw_backdrop(!menu);
    gpu_ws_set_nw_phase_backdrop(!menu);
    gpu_ws_set_full_2d(menu);
}

#endif
