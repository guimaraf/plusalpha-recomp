#include <assert.h>
#include "../sfex_menu_background.h"

int main(void) {
    static uint16_t vram[512 * 1024];
    const unsigned page = 15u | 16u, last = 511u * 1024u;
    /* 16-bit: X=960+255 wraps to 191 on the last VRAM row. */
    vram[last + 191] = 0x8c79;
    assert(sfex_texel(vram, page | (2u << 7), 255, 255) == 0x8c79);
    /* 8-bit: X=960+127 also wraps; odd U selects the high byte. */
    vram[last + 63] = 0xac41;
    assert(sfex_texel(vram, page | (1u << 7), 255, 255) == 0xac);
    assert(sfex_texel(vram, page | (1u << 7), 254, 255) == 0x41);
    /* 4-bit: last word stays on column 1023. */
    vram[last + 1023] = 0x4321;
    for (unsigned u = 252; u < 256; ++u)
        assert(sfex_texel(vram, page, u, 255) == u - 251);
}
