/* Exercise the same aspect transition used by the runtime without opening a window. */
#include <cassert>
#include <cstdint>
static int g_video_aspect_num = 4, g_video_aspect_den = 3, g_ws_native_wide = 0;
static int g_logical_w = 0, g_video_scale = 2, g_ws_projection_mode = 0;
static bool g_ws_adaptive_view = false;
static int renderer;
static int *sdl_renderer = &renderer;
static int mirror = 1, projection_updates, last_width, adaptive_updates;
static bool option, online, gpu_mode;
extern "C" int sfex_option_panorama() { return option; }
static int psx_netplay_active() { return online; }
extern "C" int gl_renderer_get_wide_fast() { return mirror; }
static void gl_renderer_set_wide_fast(int fast) { mirror = fast; }
static void gl_renderer_set_display_aspect(int n, int d) { assert(n > 0 && d > 0); }
static void vk_renderer_set_display_aspect(int n, int d) { assert(n > 0 && d > 0); }
static void SDL_RenderSetLogicalSize(int *, int w, int h) {
    assert(w > 0 && h > 0);
    last_width = w;
}
static void refresh_widescreen_projection() { ++projection_updates; }
static void update_adaptive_widescreen() { ++adaptive_updates; }
extern "C" void sfex_video_set_gpu_mode(int enabled) { gpu_mode = enabled; }
#include "../sfex_present.inc"

int main() {
    sfex_video_present_frame(sfex_panorama_requested());
    assert(!gpu_mode && projection_updates == 0);
    option = true;
    assert(sfex_panorama_requested());
    sfex_video_present_frame(sfex_panorama_requested());
    assert(gpu_mode && g_video_aspect_num == 16 && g_video_aspect_den == 9 && mirror == 0);
    assert(g_ws_native_wide && last_width == 480 * 2 * 16 / 9);
    sfex_video_present_frame(true);
    assert(projection_updates == 1);
    online = true;
    sfex_video_present_frame(sfex_panorama_requested());
    assert(!gpu_mode && g_video_aspect_num == 4 && g_video_aspect_den == 3 && mirror == 1);
    // Window-following mode may use a reduced ratio other than a launcher preset.
    online = false;
    g_ws_adaptive_view = true;
    g_video_aspect_num = 128;
    g_video_aspect_den = 73;
    sfex_video_present_frame(true);
    sfex_video_present_frame(false);
    assert(g_ws_adaptive_view && g_video_aspect_num == 128 && g_video_aspect_den == 73);
    assert(adaptive_updates == 1);
    // Retain aspect changes made with another host control during the override.
    sfex_video_present_frame(true);
    g_video_aspect_num = 21;
    g_video_aspect_den = 9;
    sfex_video_present_frame(true);
    assert(g_video_aspect_num == 16);
    sfex_video_present_frame(false);
    assert(g_video_aspect_num == 21 && g_video_aspect_den == 9);
    g_video_aspect_den = 0;
    sfex_video_present_frame(true);
    sfex_video_present_frame(false);
    assert(g_video_aspect_num == 4 && g_video_aspect_den == 3);
}
