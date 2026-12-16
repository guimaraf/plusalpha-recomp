/* Evil Sakura (offline Versus only).
 *
 * A Sakura variant picked like the game's own hidden variants: hold Select on
 * Sakura's cell (the cursor turns yellow) and confirm with any button. She
 * keeps fighter id 0x19, so stage, music, voice, portrait and name stay
 * Sakura's; the plugin remembers the choice per side and changes what the
 * game loaded for that side only:
 *
 *   - colors: right after the fighter PAC is read (before its texture goes to
 *     VRAM) the three costume palettes are replaced by darker ones and the
 *     eyes are filled with red, as Evil Ryu's are;
 *   - teleport: right after the fighter overlay is read, Evil Ryu's teleport
 *     (command tables, decision blocks, per-frame handler and the three
 *     animations) is copied from Ryu's files on the player's own disc into
 *     the unused tail of Sakura's overlay window and hooked into her code;
 *   - air Hadouken: in the same step, Akuma's Zanku Hadouken handler and
 *     animation are copied from Akuma's files and wired to a new air command
 *     (236+P while airborne). It throws Sakura's own small fireball, angled
 *     down like Akuma's, with her ground fireball's speed and lifetime. Some
 *     animation data goes into the parts of Sakura's PAC that held poses the
 *     variant no longer plays (listed in es_pac_free).
 *
 * Everything the plugin writes is listed in evil_sakura_recipe.h, generated
 * and checked by tools/evil_sakura_recipe.py. The recipe holds positions,
 * sizes, CRCs and new words only; no game bytes are stored in the port.
 * Inactive plans (and online matches, where the mod plan is cleared) leave
 * the stock behavior. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "evil_sakura_recipe.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define ES_MODE_ADDR     0x801DC9D0u /* game mode byte: 1 = Versus */
#define ES_MODE_VERSUS   1u
#define ES_SAKURA        0x19u
#define ES_PLAYER        0x801D4EA0u /* fighter struct, side 1; +2 = fighter id */
#define ES_PLAYER_STEP   0x1528u
#define ES_CELL          0x801DC9D1u /* + side: select-screen cell under the cursor */
#define ES_CELL_RANDOM   0x17u
#define ES_HOVER_ID      0x801D39C8u /* + side: fighter id under the cursor */
#define ES_PAD_HELD      0x801E9970u /* + 2 * pad: buttons held */
#define ES_PAD_SELECT    0x0100u

#define ES_SITE_HOVER    0x80178E38u /* sb v0,(at): hover id; s0 = side, s4 = pad */
#define ES_WORD_HOVER    0xA0220000u
#define ES_SITE_CONFIRM  0x80178EACu /* sb v1,(at): confirmed id; s0 = side, s4 = pad */
#define ES_WORD_CONFIRM  0xA0230000u
#define ES_SITE_CURSOR   0x8017AC60u /* lui v1: s1 = cursor color index, s6 = side */
#define ES_WORD_CURSOR   0x3C03801Du
#define ES_CURSOR_YELLOW 2u
#define ES_SITE_PAC1     0x8018E4F0u /* first instruction after the side 1 PAC read */
#define ES_SITE_PAC2     0x8018E5D0u /* same, side 2 */
#define ES_WORD_PAC      0x3C03801Du
#define ES_SITE_OVL      0x8018ED60u /* first instruction after the overlay read; s0 = fighter */
#define ES_WORD_OVL      0x0C064C9Bu

#define ES_OVL_WINDOW    0xB800u     /* overlay base .. fighter PAC base */
#define ES_OVL_SIZE      0x8000u     /* Sakura's overlay; the rest of the window is unused */

static const uint32_t es_ovl_base[2] = {0x80043000u, 0x8008CA00u};
static const uint32_t es_pac_base[2] = {0x8004E800u, 0x80098200u};

static uint8_t s_hover[2];  /* Select held on Sakura's cell (cursor color) */
static uint8_t s_final[2];  /* the side confirmed the variant */
static uint8_t* s_src[ES_SRC_COUNT];

static uint32_t es_crc32(uint32_t crc, const uint8_t* p, uint32_t n) {
    crc = ~crc;
    while (n--) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static int es_versus(void) {
    return psx_mod_read_byte(ES_MODE_ADDR) == ES_MODE_VERSUS;
}

/* Select held by `pad` with the cursor of `side` resting on Sakura's own cell. */
static int es_picking(uint32_t side, uint32_t pad, uint32_t id) {
    return side < 2 && pad < 2 && id == ES_SAKURA && es_versus() &&
           psx_mod_read_byte(ES_CELL + side) != ES_CELL_RANDOM &&
           (psx_mod_read_half(ES_PAD_HELD + 2 * pad) & ES_PAD_SELECT) != 0;
}

static int es_variant_loading(uint32_t side) {
    return side < 2 && s_final[side] && es_versus() &&
           psx_mod_read_byte(ES_PLAYER + side * ES_PLAYER_STEP + 2) == ES_SAKURA;
}

static void evil_sakura_activate(void) {
    memset(s_hover, 0, sizeof(s_hover));
    memset(s_final, 0, sizeof(s_final));
}

/* --- select screen ------------------------------------------------------ */

static void evil_sakura_hover(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[16];
    (void)address;
    if (side < 2) s_hover[side] = (uint8_t)es_picking(side, cpu->gpr[20], cpu->gpr[2] & 0xFFu);
}

static void evil_sakura_confirm(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[16];
    (void)address;
    if (side >= 2) return;
    s_final[side] = (uint8_t)es_picking(side, cpu->gpr[20], cpu->gpr[3] & 0xFFu);
    s_hover[side] = s_final[side];
    if (s_final[side]) psx_mod_counter_add("evil_sakura.selected", 1);
}

static void evil_sakura_cursor(struct CPUState* cpu, uint32_t address) {
    const uint32_t side = cpu->gpr[22];
    (void)address;
    if (side < 2 && s_hover[side] && es_versus() &&
        psx_mod_read_byte(ES_HOVER_ID + side) == ES_SAKURA &&
        psx_mod_read_byte(ES_CELL + side) != ES_CELL_RANDOM)
        cpu->gpr[17] = ES_CURSOR_YELLOW;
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

static void es_apply_colors(uint32_t side) {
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

static void evil_sakura_pac1(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    if (es_variant_loading(0)) es_apply_colors(0);
}

static void evil_sakura_pac2(struct CPUState* cpu, uint32_t address) {
    (void)cpu; (void)address;
    if (es_variant_loading(1)) es_apply_colors(1);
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

static int es_in_overlay(uint32_t side, uint32_t address) {
    return address - es_ovl_base[side] < ES_OVL_WINDOW;
}

/* A copy lands in the unused tail of the overlay window or in a freed part of
 * the side's PAC, never anywhere else. */
static int es_copy_target_ok(uint32_t side, uint32_t dst, uint32_t bytes) {
    const uint32_t gap = es_ovl_base[side] + ES_OVL_SIZE;
    const uint32_t ranges = (uint32_t)(sizeof(es_pac_free) / sizeof(es_pac_free[0]));
    if (dst >= gap && dst - gap <= ES_OVL_WINDOW - ES_OVL_SIZE &&
        bytes <= ES_OVL_WINDOW - ES_OVL_SIZE - (dst - gap))
        return 1;
    for (uint32_t i = 0; i < ranges; ++i) {
        const uint32_t lo = es_pac_base[side] + es_pac_free[i][0];
        const uint32_t hi = es_pac_base[side] + es_pac_free[i][1];
        if (dst >= lo && dst <= hi && bytes <= hi - dst) return 1;
    }
    return 0;
}

/* Words inside the overlay window go through the executable-RAM path. */
static void es_store(uint32_t side, uint32_t address, uint32_t value) {
    if (es_in_overlay(side, address)) psx_mod_write_code_word(address, value);
    else psx_mod_write_word(address, value);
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
        }
    }
    return 1;
}

static void es_apply_teleport(uint32_t side) {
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
        default:
            break;
        }
    }
    psx_mod_counter_add("evil_sakura.teleport_applied", 1);
}

static void evil_sakura_overlay(struct CPUState* cpu, uint32_t address) {
    const uint32_t offset = cpu->gpr[16] - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    (void)address;
    if (offset % ES_PLAYER_STEP || side >= 2 || cpu->gpr[17] != es_ovl_base[side]) return;
    if (es_variant_loading(side)) es_apply_teleport(side);
}

PSX_MOD_CONSTRUCTOR(psx_register_evil_sakura_plugin) {
    static const char id[] = "explusalpha.evil-sakura";
    (void)psx_mod_register_activation_plugin(id, evil_sakura_activate);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_HOVER, ES_WORD_HOVER, evil_sakura_hover);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_CONFIRM, ES_WORD_CONFIRM,
                                              evil_sakura_confirm);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_CURSOR, ES_WORD_CURSOR,
                                              evil_sakura_cursor);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_PAC1, ES_WORD_PAC, evil_sakura_pac1);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_PAC2, ES_WORD_PAC, evil_sakura_pac2);
    (void)psx_mod_register_instruction_plugin(id, ES_SITE_OVL, ES_WORD_OVL, evil_sakura_overlay);
}
