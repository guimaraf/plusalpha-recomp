#include <cassert>
#include <cstdint>
#include <initializer_list>
#include "host_overlay.h"

// Drive the title's actual controller poll against the runtime pause stack.
using SDL_JoystickID = int32_t;
struct TestPad { bool attached = true; bool held = false; };
struct TestPlayer { int kind; TestPad* handle; SDL_JoystickID instance; };
static TestPad pad;
static TestPlayer g_players[] = {{2, &pad, 1}};
enum { SDL_CONTROLLER_BUTTON_RIGHTSTICK = 8 };
static bool SDL_GameControllerGetAttached(TestPad* p) { return p->attached; }
static bool virtual_pad;
static int host_pad_layer(uint16_t*, uint8_t*, uint8_t*, uint8_t*) { return virtual_pad; }
static bool p1_host_button_down(void*, int button) {
    assert(button == SDL_CONTROLLER_BUTTON_RIGHTSTICK);
    return pad.held;
}
static bool enabled = true, online, resim, input_locked, selfcheck, overlay, rewind_open;
static bool savestate_menu_open;
extern "C" int sfex_option_r3() { return enabled; }
static bool psx_netplay_active() { return online; }
static bool psx_netplay_is_resimulating() { return resim; }
static bool psx_selfcheck_input_locked() { return input_locked; }
static bool psx_selfcheck_resim_active() { return selfcheck; }
static bool ovl_open() { return overlay; }
static bool psx_rewind_is_open() { return rewind_open; }

#include "r3_pause.h"

static void poll(bool held) { pad.held = held; sfex_service_r3_pause(); }
static void click() { poll(false); poll(true); }
static int refuse() { return 1; }
int main() {
    // A button already held at launch must be released before arming.
    poll(true);
    assert(!psx_host_pause_depth());
    click();
    poll(true);
    assert(psx_host_pause_depth() == 1);
    click();
    assert(!psx_host_pause_depth());

    // Closing an overlay with R3 must not also pause the game.
    overlay = true;
    click();
    overlay = false;
    poll(true);
    assert(!psx_host_pause_depth());
    psx_host_set_ui_capture(1);
    click();
    psx_host_set_ui_capture(0);
    poll(true);
    assert(!psx_host_pause_depth());

    for (bool* guard : {&online, &resim, &input_locked, &selfcheck,
                        &savestate_menu_open, &rewind_open}) {
        *guard = true;
        click();
        *guard = false;
        poll(true);
        assert(!psx_host_pause_depth());
    }
    psx_host_pause_set_refuse_probe(refuse);
    click();
    assert(!psx_host_pause_depth());
    psx_host_pause_set_refuse_probe(nullptr);

    // An outside pause always owns its pop, including nested pauses.
    const char other[] = "test overlay";
    assert(psx_host_pause_push(other));
    click();
    assert(psx_host_pause_reason() == other);
    psx_host_pause_pop();
    click();
    assert(psx_host_pause_depth() == 1);
    assert(psx_host_pause_push(other));
    enabled = false;
    poll(false);
    assert(psx_host_pause_reason() == other);
    psx_host_pause_pop();
    poll(false);
    assert(!psx_host_pause_depth());
    click();
    enabled = true;
    poll(true);
    assert(!psx_host_pause_depth());

    click();
    assert(psx_host_pause_depth() == 1);
    pad.attached = false;
    poll(false);
    assert(!psx_host_pause_depth());
    pad.attached = true;
    g_players[0].instance = 2;
    poll(true);
    assert(!psx_host_pause_depth());
    click();
    assert(psx_host_pause_depth() == 1);
    g_players[0].instance = 3;
    poll(true);
    assert(!psx_host_pause_depth());

    g_players[0].kind = 1;
    click();
    assert(!psx_host_pause_depth());
    g_players[0].kind = 2;
    g_players[0].handle = nullptr;
    click();
    assert(!psx_host_pause_depth());
    virtual_pad = true;
    click();
    assert(psx_host_pause_depth() == 1);
    click();
    assert(!psx_host_pause_depth());
}
