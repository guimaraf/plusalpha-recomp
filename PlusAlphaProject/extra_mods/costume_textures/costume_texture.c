/* Costume texture swap (see costume_texture.h). Python reference: tools/costume_texture_recipe.py apply(). */
#include "costume_texture.h"

#include <string.h>

#define CT_STRIDE 128u

static uint32_t ct_crc32(const uint8_t* p, uint32_t n) {
    uint32_t crc = 0xFFFFFFFFu;
    while (n--) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static uint32_t ct_rd32(const uint8_t* p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint32_t ct_rd16(const uint8_t* p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8;
}

static int ct_hex(char c) {
    return c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

int costume_texture_apply(uint8_t* tim, uint32_t size, const CostumeTextureEntry* e) {
    if (!tim || !e || !e->pals || !e->colors || !e->page || size < COSTUME_TEX_BYTES) return COSTUME_TEX_INVALID;
    /* 4 bpp with palette; palette block 12 + 512 (256 x 1); image block 12 + 32768 (64 x 256 halfwords) */
    if (ct_rd32(tim) != 0x10u || ct_rd32(tim + 4) != 8u || ct_rd32(tim + 8) != 12u + COSTUME_TEX_CLUT_BYTES ||
        ct_rd16(tim + 16) * ct_rd16(tim + 18) != 256u || ct_rd32(tim + 8 + 12 + COSTUME_TEX_CLUT_BYTES) != 12u + COSTUME_TEX_PAGE_BYTES ||
        ct_rd16(tim + 8 + 12 + COSTUME_TEX_CLUT_BYTES + 8) != 64u || ct_rd16(tim + 8 + 12 + COSTUME_TEX_CLUT_BYTES + 10) != 256u)
        return COSTUME_TEX_INVALID;
    uint8_t* const clut = tim + COSTUME_TEX_CLUT_AT;
    uint8_t* const page = tim + COSTUME_TEX_PAGE_AT;
    const uint32_t page_now = ct_crc32(page, COSTUME_TEX_PAGE_BYTES);
    const uint32_t pals_now = ct_crc32(clut, COSTUME_TEX_CLUT_BYTES);
    if (page_now == e->page_crc_after && pals_now == e->pals_crc_after) return COSTUME_TEX_ALREADY;
    if (page_now != e->page_crc || pals_now != e->pals_crc) return COSTUME_TEX_GUARD;

    static uint8_t backup[COSTUME_TEX_CLUT_BYTES + COSTUME_TEX_PAGE_BYTES];   /* the result must match the CRCs or nothing stays */
    memcpy(backup, clut, COSTUME_TEX_CLUT_BYTES);
    memcpy(backup + COSTUME_TEX_CLUT_BYTES, page, COSTUME_TEX_PAGE_BYTES);
    int ok = 1;
    for (uint32_t i = 0; ok && i < e->npals; ++i) {
        if (e->pals[i] > 15u) { ok = 0; break; }
        for (uint32_t k = 0; k < 16u; ++k) {
            clut[32u * e->pals[i] + 2u * k] = (uint8_t)(e->colors[k] & 0xFFu);
            clut[32u * e->pals[i] + 2u * k + 1u] = (uint8_t)(e->colors[k] >> 8);
        }
    }
    for (uint32_t y = 0; ok && y < 256u; ++y) {
        for (uint32_t x = 0; x < 256u; x += 2u) {
            const int lo = ct_hex(e->page[y][x]), hi = ct_hex(e->page[y][x + 1u]);
            if (lo < 0 || hi < 0) { ok = 0; break; }
            page[y * CT_STRIDE + (x >> 1)] = (uint8_t)(lo | hi << 4);
        }
    }
    if (ok && (ct_crc32(page, COSTUME_TEX_PAGE_BYTES) != e->page_crc_after || ct_crc32(clut, COSTUME_TEX_CLUT_BYTES) != e->pals_crc_after))
        ok = 0;
    if (!ok) {
        memcpy(clut, backup, COSTUME_TEX_CLUT_BYTES);
        memcpy(page, backup + COSTUME_TEX_CLUT_BYTES, COSTUME_TEX_PAGE_BYTES);
        return COSTUME_TEX_GUARD;
    }
    return COSTUME_TEX_APPLIED;
}
