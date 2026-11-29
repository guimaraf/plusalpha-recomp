/* Runs on the emulation thread, at the same presentation boundary as the
 * framework's aspect controls. Restore the user's exact mode, including
 * window-following ratios and native-wide preferences, when leaving Panorama. */
#include "../options.h"
extern "C" int gl_renderer_get_wide_fast(void);
extern "C" void sfex_video_set_gpu_mode(int enabled);
static bool sfex_panorama_requested() {
    return sfex_option_panorama() && !psx_netplay_active();
}
static void sfex_video_present_frame(bool requested) {
    static struct {
        int numerator, denominator, native_wide, fast_mirror;
        bool adaptive;
    } previous{};
    static bool active = false;
    sfex_video_set_gpu_mode(requested);
    // Preserve a new aspect explicitly selected by another host control while
    // Panorama is active. It becomes the mode restored when Panorama is disabled.
    const bool changed_by_host =
        active && (g_video_aspect_num != 16 || g_video_aspect_den != 9 || g_ws_adaptive_view);
    if (changed_by_host) {
        previous.numerator = g_video_aspect_num;
        previous.denominator = g_video_aspect_den;
        previous.adaptive = g_ws_adaptive_view;
    }
    if (requested == active && !changed_by_host)
        return;
    if (requested && !active) {
        previous = {g_video_aspect_num, g_video_aspect_den, g_ws_native_wide,
                    gl_renderer_get_wide_fast(), g_ws_adaptive_view};
    }
    const bool valid_previous = previous.numerator > 0 && previous.denominator > 0;
    const int num = requested ? 16 : (valid_previous ? previous.numerator : 4);
    const int den = requested ? 9 : (valid_previous ? previous.denominator : 3);
    g_video_aspect_num = num;
    g_video_aspect_den = den;
    g_ws_native_wide = requested ? 1 : previous.native_wide;
    g_ws_adaptive_view = requested ? false : previous.adaptive;
    gl_renderer_set_wide_fast(requested ? 0 : previous.fast_mirror);
    gl_renderer_set_display_aspect(num, den);
    vk_renderer_set_display_aspect(num, den);
    if (sdl_renderer) {
        g_logical_w = static_cast<int>(static_cast<int64_t>(480) * num * g_video_scale / den);
        SDL_RenderSetLogicalSize(sdl_renderer, g_logical_w, 480 * g_video_scale);
    }
    g_ws_projection_mode = -1;
    refresh_widescreen_projection();
    if (g_ws_adaptive_view)
        update_adaptive_widescreen();
    active = requested;
}
