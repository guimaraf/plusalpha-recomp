#ifndef PLUS_ALPHA_R3_PAUSE_H
#define PLUS_ALPHA_R3_PAUSE_H

extern "C" int sfex_option_r3(void);

/* Included next to the host's event-thread service, which runs in both the
 * normal frame loop and the audio-suspended pause loop. The PS1 pad mode
 * may be digital, so read the assigned P1 host device directly. */
static void sfex_service_r3_pause() {
    static constexpr char reason[] = "Right-stick pause";
    static SDL_JoystickID previous_device;
    static bool armed;
    static bool release_when_exposed;

    const auto& player = g_players[0];
    const bool connected = host_pad_layer(nullptr, nullptr, nullptr, nullptr) ||
                           (player.kind == 2 && player.handle &&
                            SDL_GameControllerGetAttached(player.handle));
    const bool changed = connected && player.instance != previous_device;
    previous_device = player.instance;
    const bool enabled = sfex_option_r3() && !psx_netplay_active() &&
                         !psx_netplay_is_resimulating() &&
                         !psx_selfcheck_input_locked() && !psx_selfcheck_resim_active();
    const bool captured = ovl_open() || psx_host_ui_capture_active() ||
                          savestate_menu_open || psx_rewind_is_open();
    const bool held = connected &&
                      p1_host_button_down(nullptr, SDL_CONTROLLER_BUTTON_RIGHTSTICK);
    const bool click = armed && held && !changed && enabled && !captured;
    armed = connected && enabled && !captured && !held;

    // A menu or debug pause can sit above ours on the host's shared stack.
    // Remember a disconnect or a disabled option until our entry is on top.
    if (!connected || changed || !enabled)
        release_when_exposed = true;
    if (psx_host_pause_reason() == reason) {
        if (click || release_when_exposed) {
            psx_host_pause_pop();
            release_when_exposed = false;
        }
    } else if (!psx_host_pause_depth()) {
        release_when_exposed = false;
        if (click)
            psx_host_pause_push(reason);
    }
}

#endif
