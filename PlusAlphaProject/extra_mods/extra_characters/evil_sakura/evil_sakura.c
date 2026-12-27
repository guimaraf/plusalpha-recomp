/* Evil Sakura (Select on Sakura, id 0x19), part of the Extra Characters plugin.
 *
 *   - colors: right after the fighter PAC is read (before its texture goes to
 *     VRAM) the three costume palettes are replaced by darker ones and the
 *     eyes are filled with red, as Evil Ryu's are;
 *   - teleport: right after the fighter overlay is read, Evil Ryu's teleport
 *     (command tables, decision blocks, per-frame handler and the three
 *     animations) is copied from Ryu's files on the player's own disc into
 *     the unused tail of Sakura's overlay window and hooked into her code;
 *   - air Hadouken: in the same step, Akuma's Zanku Hadouken handler is
 *     copied from Akuma's overlay and wired to a new air command (236+P while
 *     airborne). It plays Sakura's own animation 0x308 and throws her own small
 *     fireball, angled down like Akuma's, with her ground fireball's speed and
 *     lifetime. Some animation data goes into the parts of Sakura's PAC that
 *     held poses the variant no longer plays (listed in es_pac_free) and into
 *     the unused tail of the overlay file;
 *   - Shakunetsu Hadouken: Akuma's handler and animation (63214+P on the
 *     ground, special id 0xF) with Sakura's purple fireball, three hits;
 *   - growl: she growls while she gathers it instead of saying "Hadouken"
 *     (evil_sakura_growl.h): right after her sound bank is read, a sample built
 *     from her own voice goes into the bank's empty slot, which her line 6 plays;
 *   - normals: the standing medium kick uses the common animation 0x202, the
 *     standing heavy kick uses Blair's animation and hit spheres (PL/P05.PAC)
 *     and the jumping light punch uses the common animation 0x20B. Spheres,
 *     records and box entries are patched in place (es_pac_patch), each
 *     guarded by the CRC of the bytes it replaces.
 *
 * Everything written is listed in evil_sakura_recipe.h (generated and checked
 * by tools/evil_sakura_recipe.py). The entry points are called from
 * extra_characters.c. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "../extra_characters.h"
#include "evil_sakura_recipe.h"
#include "evil_sakura_growl.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define ES_OVL_SIZE      0x8000u     /* Sakura's overlay; the rest of the window is unused */

static uint8_t* s_src[ES_SRC_COUNT];

static uint32_t es_crc32(uint32_t crc, const uint8_t* p, uint32_t n) {
    crc = ~crc;
    while (n--) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

/* --- colors: fighter PAC, right after the read ---------------------------- */

static uint32_t es_ram_crc(uint32_t address, uint32_t bytes) {
    uint32_t crc = 0;
    for (uint32_t i = 0; i < bytes; ++i) {
        const uint8_t b = psx_mod_read_byte(address + i);
        crc = es_crc32(crc, &b, 1);
    }
    return crc;
}

void es_apply_colors(uint32_t side) {
    const uint32_t base = es_pac_base[side];
    const uint32_t count = (uint32_t)(sizeof(es_pac_ops) / sizeof(es_pac_ops[0]));
    for (uint32_t i = 0; i < count; ++i) {      /* every palette is stock or already ours */
        const EsOp* op = &es_pac_ops[i];
        if (op->op != ES_OP_PAL) continue;
        const uint32_t now = es_ram_crc(base + op->a, op->b * 2);
        if (now != op->d &&
            now != es_crc32(0, (const uint8_t*)&es_colors[op->c], op->b * 2)) {
            psx_mod_counter_add("evil_sakura.colors_guard", 1);
            return;
        }
    }
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &es_pac_ops[i];
        if (op->op == ES_OP_PAL) {
            for (uint32_t k = 0; k < op->b; ++k)
                psx_mod_write_half(base + op->a + 2 * k, es_colors[op->c + k]);
        } else if (op->op == ES_OP_NIB) {       /* texels b..c of one row -> palette index d */
            for (uint32_t x = op->b; x <= op->c; ++x) {
                const uint32_t at = base + op->a + (x >> 1);
                const uint8_t old = psx_mod_read_byte(at);
                psx_mod_write_byte(at, (x & 1u) ? (uint8_t)((old & 0x0Fu) | (op->d << 4))
                                                : (uint8_t)((old & 0xF0u) | op->d));
            }
        }
    }
    psx_mod_counter_add("evil_sakura.colors_applied", 1);
}

/* --- teleport: fighter overlay, right after the read ---------------------- */

static int es_load_sources(void) {
    for (int i = 0; i < ES_SRC_COUNT; ++i) {
        uint32_t size = 0;
        uint8_t* buffer;
        if (s_src[i]) continue;
        buffer = (uint8_t*)malloc(es_src_size[i]);
        if (!buffer) return 0;
        if (!psx_mod_read_disc_file(es_src_path[i], buffer, es_src_size[i], &size) ||
            size != es_src_size[i]) {
            free(buffer);
            return 0;
        }
        s_src[i] = buffer;
    }
    return 1;
}

/* Ryu's stock PAC, read from the player's disc: the template Sagat's PAC is built from. */
int es_ryu_pac(const uint8_t** data, uint32_t* size) {
    if (!es_load_sources()) return 0;
    *data = s_src[ES_SRC_RYU_PAC];
    *size = es_src_size[ES_SRC_RYU_PAC];
    return 1;
}

/* A copy lands in the unused tail of the overlay file, in the unused tail of the
 * overlay window or in a freed part of the side's PAC, never anywhere else. */
static int es_copy_target_ok(uint32_t side, uint32_t dst, uint32_t bytes) {
    const uint32_t gap = es_ovl_base[side] + ES_OVL_SIZE;
    const uint32_t ranges = (uint32_t)(sizeof(es_pac_free) / sizeof(es_pac_free[0]));
    if (dst >= gap && dst - gap <= ES_OVL_WINDOW - ES_OVL_SIZE &&
        bytes <= ES_OVL_WINDOW - ES_OVL_SIZE - (dst - gap))
        return 1;
    if (dst >= gap - ES_OVL_TAIL && dst < gap && bytes <= gap - dst) return 1;
    for (uint32_t i = 0; i < ranges; ++i) {
        const uint32_t lo = es_pac_base[side] + es_pac_free[i][0];
        const uint32_t hi = es_pac_base[side] + es_pac_free[i][1];
        if (dst >= lo && dst <= hi && bytes <= hi - dst) return 1;
    }
    return 0;
}

/* A byte patch lands only in a listed part of the side's PAC (hit spheres, damage
 * records, box entries). */
static int es_patch_target_ok(uint32_t side, uint32_t dst, uint32_t bytes) {
    const uint32_t ranges = (uint32_t)(sizeof(es_pac_patch) / sizeof(es_pac_patch[0]));
    for (uint32_t i = 0; i < ranges; ++i) {
        const uint32_t lo = es_pac_base[side] + es_pac_patch[i][0];
        const uint32_t hi = es_pac_base[side] + es_pac_patch[i][1];
        if (dst >= lo && dst <= hi && bytes <= hi - dst) return 1;
    }
    return 0;
}

static int es_recipe_ok(uint32_t side, const EsOp* ops, uint32_t count) {
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &ops[i];
        if (op->op == ES_OP_COPY) {
            if (op->src >= ES_SRC_COUNT || (op->b & 3u) || (op->c & 3u) ||
                op->a > es_src_size[op->src] || op->b > es_src_size[op->src] - op->a ||
                !es_copy_target_ok(side, op->c, op->b) ||
                es_crc32(0, s_src[op->src] + op->a, op->b) != op->d)
                return 0;
        } else if (op->op == ES_OP_W32_GUARD) {
            const uint32_t now = psx_mod_read_word(op->a);
            if (now != op->c && now != op->b) return 0;
        } else if (op->op == ES_OP_PATCH) {
            if (op->src >= ES_SRC_COUNT || op->a > es_src_size[op->src] ||
                op->b > es_src_size[op->src] - op->a || !es_patch_target_ok(side, op->c, op->b) ||
                es_crc32(0, s_src[op->src] + op->a, op->b) != op->d)
                return 0;
        } else if (op->op == ES_OP_W8) {
            if (!es_patch_target_ok(side, op->a, 1)) return 0;
        } else if (op->op == ES_OP_CRC) {      /* the bytes about to be replaced are the disc's (or already ours) */
            const uint32_t now = es_ram_crc(op->a, op->b);
            if (now != op->c && now != op->d) return 0;
        }
    }
    return 1;
}


void es_apply_teleport(uint32_t side) {
    const EsOp* ops = side ? es_ops_side2 : es_ops_side1;
    const uint32_t count = side ? (uint32_t)(sizeof(es_ops_side2) / sizeof(es_ops_side2[0]))
                                : (uint32_t)(sizeof(es_ops_side1) / sizeof(es_ops_side1[0]));
    if (!es_load_sources()) {
        psx_mod_counter_add("evil_sakura.teleport_no_source", 1);
        return;
    }
    if (!es_recipe_ok(side, ops, count)) {
        psx_mod_counter_add("evil_sakura.teleport_guard", 1);
        return;
    }
    for (uint32_t i = 0; i < count; ++i) {
        const EsOp* op = &ops[i];
        switch (op->op) {
        case ES_OP_COPY:
            for (uint32_t k = 0; k < op->b; k += 4) {
                uint32_t word;
                memcpy(&word, s_src[op->src] + op->a + k, 4);
                es_store(side, op->c + k, word);
            }
            break;
        case ES_OP_RAMCOPY:
            for (uint32_t k = 0; k < op->b; k += 4)
                es_store(side, op->c + k, psx_mod_read_word(op->a + k));
            break;
        case ES_OP_W32:
        case ES_OP_W32_GUARD:
            es_store(side, op->a, op->b);
            break;
        case ES_OP_REBASE:
            for (uint32_t k = 0; k < op->b; ++k)
                es_store(side, op->a + 8 * k, psx_mod_read_word(op->a + 8 * k) + op->c);
            break;
        case ES_OP_PATCH:
            for (uint32_t k = 0; k < op->b; ++k)
                psx_mod_write_byte(op->c + k, s_src[op->src][op->a + k]);
            break;
        case ES_OP_W8:
            psx_mod_write_byte(op->a, (uint8_t)op->b);
            break;
        default:
            break;
        }
    }
    psx_mod_counter_add("evil_sakura.teleport_applied", 1);
}

/* --- growl: sound bank, right after the read ------------------------------ */

#define ES_SITE_BANK     0x801683D8u /* bank loader (0x80168348), right after the read: s1 = slot (2 + side), s3 = fighter id */
#define ES_WORD_BANK     0x3C128008u /* lui s2,0x8008 */
#define ES_SND_BUFFER    0x8008CA00u
#define ES_ID            0x19u

static void es_bank_hook(struct CPUState* cpu, uint32_t address) {
    static uint8_t bank[EG_BANK_BYTES + EG_BYTES];  /* the patched bank, always the same: built once */
    static uint8_t ready;
    const uint32_t slot = cpu->gpr[17];
    (void)address;
    if ((slot != 2u && slot != 3u) || (cpu->gpr[19] & 0xFFFFu) != ES_ID || !xc_loading(slot - 2u, XC_EVIL_SAKURA)) return;
    if (es_ram_crc(ES_SND_BUFFER, EG_BANK_BYTES) != EG_BANK_CRC) {
        psx_mod_counter_add("evil_sakura.growl_guard", 1);          /* the bank stays as it is: the move has no voice */
        return;
    }
    if (!ready) {
        for (uint32_t i = 0; i < EG_BANK_BYTES; ++i) bank[i] = psx_mod_read_byte(ES_SND_BUFFER + i);
        ready = (uint8_t)eg_patch_bank(bank);
    }
    if (!ready || !psx_mod_host_write_ram(ES_SND_BUFFER, bank, sizeof(bank))) {
        psx_mod_counter_add("evil_sakura.growl_failed", 1);
        return;
    }
    psx_mod_counter_add("evil_sakura.growl_applied", 1);
}

void evil_sakura_register(const char* id) {
    xc_site(id, ES_SITE_BANK, ES_WORD_BANK, es_bank_hook);
}
