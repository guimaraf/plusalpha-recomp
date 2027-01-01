/* The player's EX2 Plus disc as the current plugin sees it ("ex2-disc"),
 * installed in the ex2 folder or, for development, selected as an image. */
#pragma once

#include "mod_plugins.h"
#include "ex2_fighter.h"

static inline int ex2_disc_file(const char* path, const uint8_t** data, uint32_t* size) {
    uint64_t bytes = 0;
    if (!psx_mod_current_resource_file("ex2-disc", path, data, &bytes) || bytes > 0xFFFFFFFFu) return 0;
    *size = (uint32_t)bytes;
    return 1;
}

/* 1 when the disc is available to this plugin; disc may be NULL to only ask. */
static inline int ex2_disc_open(Ex2Disc* disc) {
    const uint8_t* data = NULL;
    uint32_t size = 0;
    if (!ex2_disc_file("SYSTEM.CNF", &data, &size)) return 0;
    if (disc) { disc->bytes = NULL; disc->size = 0; disc->file = ex2_disc_file; }
    return 1;
}
