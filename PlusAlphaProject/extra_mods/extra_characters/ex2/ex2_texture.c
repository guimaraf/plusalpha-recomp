/* Own texture of an imported fighter: repainted palettes and indices over the EX2's page, applied to the costume TIM of the
 * PAC that ex2_build_pac just built (the player's disc supplies the page; the repository only holds the differences,
 * tools/ex2_texture_recipe.py). The Python reference is tools/model_view2/ex2_texture.py; parity: tools/tests. */
#include "ex2_texture.h"

#include <string.h>

#define TX_CLUT_AT     20u                     /* first palette of the slot's TIM: 8 + 12 header bytes */
#define TX_CLUT_BYTES  512u                    /* 16 palettes of 16 colors */
#define TX_PAGE_AT     (8u + 12u + TX_CLUT_BYTES + 12u)
#define TX_PAGE_BYTES  0x8000u                 /* 256 x 256, 4 bpp, 128 bytes per row, left texel in the low nibble */
#define TX_STRIDE      128u

static uint32_t tx_crc32(const uint8_t* p, uint32_t n) {
    uint32_t crc = 0xFFFFFFFFu;
    while (n--) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static uint32_t tx_rd32(const uint8_t* p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int tx_hex(char c) {
    return c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

uint8_t* ex2_texture_page(uint8_t* pac, uint32_t size) {
    if (!pac || size < 16u) return NULL;
    const uint32_t tim = tx_rd32(pac + 12);                       /* section 3: the costume's TIM */
    if (tim > size || size - tim < TX_PAGE_AT + TX_PAGE_BYTES || tx_rd32(pac + tim + 8) != 12u + TX_CLUT_BYTES) return NULL;
    return pac + tim + TX_PAGE_AT;
}

int ex2_texture_apply(uint8_t* pac, uint32_t size, uint32_t costume, const Ex2Texture* t) {
    uint8_t* const page = ex2_texture_page(pac, size);
    if (!page || costume > 2) return 0;
    uint8_t* const clut = page - TX_PAGE_AT + TX_CLUT_AT;
    if (tx_crc32(page, TX_PAGE_BYTES) != t->page_crc || tx_crc32(clut, TX_CLUT_BYTES) != t->pals_crc[costume])
        return 0;

    uint8_t backup[TX_CLUT_BYTES + TX_PAGE_BYTES];                /* the result must match the recorded CRCs or nothing stays */
    memcpy(backup, clut, TX_CLUT_BYTES);
    memcpy(backup + TX_CLUT_BYTES, page, TX_PAGE_BYTES);
    int ok = 1;
    for (uint32_t i = 0; i < t->npals; ++i) {
        const Ex2TexPal* p = &t->pals[i];
        if (p->costume != costume) continue;
        if (p->pal > 15u) { ok = 0; break; }
        for (uint32_t k = 0; k < 16u; ++k) {
            clut[32u * p->pal + 2u * k] = (uint8_t)(p->color[k] & 0xFFu);
            clut[32u * p->pal + 2u * k + 1u] = (uint8_t)(p->color[k] >> 8);
        }
    }
    const char* digits = t->hex[costume];
    uint32_t at = 0;
    for (uint32_t i = 0; ok && i < t->nruns; ++i) {
        const Ex2TexRun* r = &t->runs[i];
        if (r->costume != costume) continue;
        if ((uint32_t)r->x0 + r->len > 256u) { ok = 0; break; }
        for (uint32_t k = 0; k < r->len; ++k) {
            const int v = tx_hex(digits[at++]);
            if (v < 0) { ok = 0; break; }
            const uint32_t x = (uint32_t)r->x0 + k;
            uint8_t* b = &page[(uint32_t)r->y * TX_STRIDE + (x >> 1)];
            *b = (x & 1u) ? (uint8_t)((*b & 0x0Fu) | ((uint32_t)v << 4)) : (uint8_t)((*b & 0xF0u) | (uint32_t)v);
        }
    }
    if (ok && (tx_crc32(page, TX_PAGE_BYTES) != t->page_crc_after[costume] ||
               tx_crc32(clut, TX_CLUT_BYTES) != t->pals_crc_after[costume]))
        ok = 0;
    if (!ok) {
        memcpy(clut, backup, TX_CLUT_BYTES);
        memcpy(page, backup + TX_CLUT_BYTES, TX_PAGE_BYTES);
        return 0;
    }
    return 1;
}
