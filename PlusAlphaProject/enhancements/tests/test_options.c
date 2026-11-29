#include "options.h"
#include "mod_plugins.h"
#include <assert.h>
#include <string.h>

static PSXModActivationCallback activate;
static PSXModOptionChangedCallback change;
static const char *const keys[] = {"right_stick_moves", "r3_pause", "panorama"};
static unsigned selected;

int psx_mod_register_activation_plugin(const char *id, PSXModActivationCallback cb) {
    assert(strcmp(id, "sfex.local-enhancements.settings") == 0);
    activate = cb;
    return 1;
}
int psx_mod_register_option_changed_plugin(const char *id, PSXModOptionChangedCallback cb) {
    assert(strcmp(id, "sfex.local-enhancements.settings") == 0);
    change = cb;
    return 1;
}
int psx_mod_current_option_value(const char *id, char *out, uint32_t size) {
    for (unsigned i = 0; i < 3; ++i) {
        if (strcmp(id, keys[i]) == 0) {
            assert(size >= 6);
            strcpy(out, selected & (1u << i) ? "true" : "false");
            return 1;
        }
    }
    return 0;
}
static unsigned current(void) {
    return sfex_option_moves() | (sfex_option_r3() << 1) | (sfex_option_panorama() << 2);
}
int main(void) {
    assert(activate && change && current() == 0);
    for (selected = 0; selected < 8; ++selected) {
        activate();
        assert(current() == selected);
        for (unsigned i = 0; i < 3; ++i) {
            const unsigned bit = 1u << i;
            assert(change(keys[i], selected & bit ? "false" : "true"));
            assert(current() == (selected ^ bit));
            assert(change(keys[i], selected & bit ? "true" : "false"));
        }
        assert(!change("unknown", "true") && !change(keys[0], "invalid"));
        assert(current() == selected);
        sfex_options_reset();
        assert(current() == 0);
    }
}
