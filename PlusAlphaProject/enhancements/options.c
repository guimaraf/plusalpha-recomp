#include "options.h"
#include "mod_plugins.h"
#include <stdatomic.h>
#include <string.h>

/* Menu edits execute on the game thread. The renderer may read the current
 * presentation setting on its own thread. */
static atomic_int right_stick_moves, r3_pause, panorama;

int sfex_option_moves(void) { return atomic_load(&right_stick_moves); }
int sfex_option_r3(void) { return atomic_load(&r3_pause); }
int sfex_option_panorama(void) { return atomic_load(&panorama); }

static const struct {
    const char *id;
    atomic_int *value;
} options[] = {
    { "right_stick_moves", &right_stick_moves },
    { "r3_pause", &r3_pause },
    { "panorama", &panorama },
};

/* A return to the launcher can start another session in the same process.
 * Reset before the host activates the next session's selected packages. */
void sfex_options_reset(void) {
    for (unsigned i = 0; i < sizeof options / sizeof options[0]; ++i)
        atomic_store(options[i].value, 0);
}

static int apply_option(const char *id, const char *text) {
    if (!id || !text || (strcmp(text, "true") && strcmp(text, "false")))
        return 0;
    for (unsigned i = 0; i < sizeof options / sizeof options[0]; ++i) {
        if (strcmp(id, options[i].id) == 0) {
            atomic_store(options[i].value, strcmp(text, "true") == 0);
            return 1;
        }
    }
    return 0;
}

static void load_options(void) {
    for (unsigned i = 0; i < sizeof options / sizeof options[0]; ++i) {
        char value[8];
        int on = psx_mod_current_option_value(options[i].id, value, sizeof value)
                 && strcmp(value, "true") == 0;
        atomic_store(options[i].value, on);
    }
}

PSX_MOD_CONSTRUCTOR(sfex_register_local_settings) {
    const char *plugin = "sfex.local-enhancements.settings";
    psx_mod_register_activation_plugin(plugin, load_options);
    psx_mod_register_option_changed_plugin(plugin, apply_option);
}
