#ifndef SFEX_MENU_BACKGROUND_H
#define SFEX_MENU_BACKGROUND_H
#include <stdint.h>

/* Lookup a validated 4-, 8- or 16-bit PS1 page. X wraps independently
 * within its row when a page near the right edge crosses VRAM column 1023. */
static inline unsigned sfex_texel(const uint16_t *v, unsigned page, int u, int y) {
    unsigned d = (page >> 7) & 3u;
    unsigned ppw = 4u >> d;
    unsigned x = ((page & 15u) * 64u + (u & 255) / ppw) & 1023u;
    unsigned row = ((page & 16u) << 4) + (y & 255);
    unsigned word = v[row * 1024 + x];
    return (word >> (((u & 255) % ppw) * (4u << d))) & ((1u << (4u << d)) - 1u);
}
/* These are identities of PSX background textures, not rules for whole frames.
 * The caller must also filter for a UI scene and a displayed framebuffer draw. */
enum SfexBackground { SFEX_NONE, SFEX_TILE, SFEX_RAYS, SFEX_FLAMES, SFEX_CLOUDS, SFEX_SPLASH };
struct SfexTexture {
    unsigned short kind, depth, x, y, words, rows, clut_x, clut_y, clut_rows;
    uint32_t fingerprint;
};
static const struct SfexTexture sfex_backgrounds[] = {
#include "backgrounds.inc"
};

/* Sample the live uploaded VRAM so that textures reusing the same address do
 * not match. u/v are unwrapped PSX packet coordinates before texture window. */
static inline const struct SfexTexture *
sfex_find_background(const uint16_t *vram, unsigned tpage, unsigned clut, unsigned u, unsigned v) {
    if (!vram)
        return 0;
    const unsigned depth = (tpage >> 7) & 3u;
    if (depth > 1)
        return 0;
    const unsigned sx = (tpage & 15u) * 64u + ((u & 255u) >> (2 - depth));
    const unsigned sy = ((tpage & 16u) << 4) + (v & 255u);
    const unsigned cx = (clut & 63u) * 16u, cy = (clut >> 6) & 511u;
    for (unsigned i = 0; i < sizeof(sfex_backgrounds) / sizeof(sfex_backgrounds[0]); ++i) {
        const struct SfexTexture *t = sfex_backgrounds + i;
        if (depth != t->depth || sx < t->x || sx >= t->x + t->words || sy < t->y ||
            sy >= t->y + t->rows || cx != t->clut_x || cy < t->clut_y ||
            cy >= t->clut_y + t->clut_rows)
            continue;
        uint32_t hash = 2166136261u;
        for (unsigned k = 0; k < 8; ++k) {
            const unsigned x = ((k * 17 + 7) % 31) * t->words / 31;
            const unsigned y = ((k * 13 + 5) % 29) * t->rows / 29;
            hash = (hash ^ vram[(t->y + y) * 1024 + t->x + x]) * 16777619u;
        }
        if (hash == t->fingerprint)
            return t;
    }
    return 0;
}

#endif
