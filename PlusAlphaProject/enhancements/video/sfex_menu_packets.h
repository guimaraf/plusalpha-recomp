#ifndef SFEX_MENU_PACKETS_H
#define SFEX_MENU_PACKETS_H
#include "sfex_menu_background.h"
/* Flat logos and legal graphics can contain lettering in the same packet as
   the background. Extend only an edge proven uniform over four texels on
   every scanline of that packet. Never scale the authored rectangle. */
static void sfex_splash_edges(const unsigned *w, int rect, unsigned page, unsigned clut, int width,
                              const uint16_t *vram) {
    unsigned op = w[0] >> 24;
    if (((page >> 7) & 3u) == 3u || (!rect && (op & 0xfcu) != 0x2cu))
        return;
    int x = (int16_t)w[1] + draw_offset_x - (int)draw_area_left;
    int y = (int16_t)(w[1] >> 16) + draw_offset_y;
    int u0 = w[2] & 255u, v0 = (w[2] >> 8) & 255u;
    int dx, dy, u1, v1;
    if (rect) {
        dx = w[3] & 1023u;
        dy = (w[3] >> 16) & 511u;
        u1 = u0 + dx;
        v1 = v0 + dy;
    } else {
        dx = (int16_t)w[3] - (int16_t)w[1];
        dy = (int16_t)(w[5] >> 16) - (int16_t)(w[1] >> 16);
        if ((int16_t)w[1] != (int16_t)w[5] || (int16_t)w[3] != (int16_t)w[7] ||
            (w[1] >> 16) != (w[3] >> 16) || (w[5] >> 16) != (w[7] >> 16))
            return;
        u1 = w[4] & 255u;
        v1 = (w[6] >> 8) & 255u;
    }
    if (dx < 4 || dy < 1 || u1 <= u0 + 2 || u1 > 256 || v1 <= v0 || v1 > 256)
        return;
    int margin = psx_ws_x_margin();
    if (margin <= 0)
        return;
    for (unsigned side = 0; side < 2; ++side) {
        if ((!side && x != 0) || (side && x + dx != width))
            continue;
        int u = side ? u1 - 1 : u0, step = side ? -1 : 1, solid = 1;
        for (int v = v0; v < v1 && solid; ++v) {
            unsigned outer = sfex_texel(vram, page, u, v);
            for (int i = 1; i < 4; i++)
                if (sfex_texel(vram, page, u + step * i, v) != outer) {
                    solid = 0;
                    break;
                }
        }
        if (!solid)
            continue;
        gr_set_color_modulation(w[0] & 255u, (w[0] >> 8) & 255u, (w[0] >> 16) & 255u,
                                (w[0] >> 24) & 1u);
        gr_set_semi_transparency((w[0] >> 25) & 1u, (page >> 5) & 3u);
        gr_draw_textured_rect_scaled((int)draw_area_left + (side ? width : -margin), y, margin, dy, u,
                                     v0, u, v1, (clut & 63u) * 16u, clut >> 6, page);
    }
}
static unsigned sfex_tile_frame = UINT32_MAX, sfex_tile_fingerprint;
static void sfex_offset_x(unsigned *word, int delta) {
    *word = (*word & 0xffff0000u) | (uint16_t)((int16_t)*word + delta);
}
/* SLUS-00548 scrolls neighboring menu pages off the 512-wide viewport.
   Their draw packets remain present. Keep the authored clipping for those
   labels, then move the two visible option columns and their underlines as
   groups. Only touch the host's per-command scratch buffer. */
static void sfex_tile_front(unsigned *w, unsigned op, int width, int margin, unsigned page) {
    if (sfex_tile_frame != ((uint32_t)s_frame_count) || width != 512 || margin <= 0)
        return;
    if ((op & 0xfcu) == 0x64u) {
        int x = (int16_t)w[1] + draw_offset_x - (int)draw_area_left, y = (int16_t)(w[1] >> 16);
        int size = w[3] & 1023u, end = x + size;
        if (x >= width || end <= 0) {
            w[3] &= 0xffff0000u;
            return;
        }
        if (x < 0) {
            sfex_offset_x(w + 1, -x);
            w[2] = (w[2] & ~255u) | ((w[2] - x) & 255u);
            size += x;
            x = 0;
        }
        if (x + size > width)
            size = width - x;
        w[3] = (w[3] & 0xffff0000u) | (unsigned)size;
        if (sfex_tile_fingerprint == 0x0865f4d5u && (page & 0x19fu) == 0x19u &&
            (w[3] >> 16) == 16u && y >= 76 && y <= 178 && ((y - 76) % 34) == 0) {
            if (x + size <= width / 2)
                sfex_offset_x(w + 1, -margin / 2);
            else if (x >= width / 2)
                sfex_offset_x(w + 1, margin / 2);
        }
    } else if (op == 0x28u && w[0] == 0x28c00000u) {
        int x[4];
        for (int i = 0; i < 4; i++)
            x[i] = (int16_t)w[1 + i] + draw_offset_x - (int)draw_area_left;
        if (x[0] == 0 && x[1] == 0 && x[2] == width && x[3] == width) {
            for (int i = 0; i < 4; i++)
                sfex_offset_x(w + i + 1, i < 2 ? -margin : margin);
        } else if (sfex_tile_fingerprint == 0x0865f4d5u && (x[0] == 71 || x[0] == 281) &&
                   x[1] == x[0] - 8 && x[2] == x[0] + 168 && x[3] == x[0] + 160) {
            for (int i = 0; i < 4; i++)
                sfex_offset_x(w + i + 1, x[0] == 71 ? -margin / 2 : margin / 2);
        } else {
            /* Underlines from an adjacent sliding page are submitted even
               while their labels are outside the original clipping area. */
            for (int i = 0; i < 4; i++) {
                if (x[i] < 0)
                    sfex_offset_x(w + i + 1, -x[i]);
                else if (x[i] > width)
                    sfex_offset_x(w + i + 1, width - x[i]);
            }
        }
    }
}
#include "sfex_menu_grid.h"
#include "sfex_stage_panorama.h"
#include "sfex_intro_moon.h"
/* The game draws both fighters with flat-textured faces before its first
   Gouraud face. In that interval the host still stretches polygons as sky.
   P1 and P2 own the palettes at CLUT rows 480 and 482; the K.O. flash
   and the stage use separate palettes. Mark the start of the world pass
   using the same latch as the host's first Gouraud polygon. */
static void sfex_note_fighter_geometry(const unsigned *w, unsigned count) {
    /* In this title the shadow mesh uses small solid black quads in the
       same guest geometry arenas as the two fighters. It is drawn first. */
    if (count == 5 && w[0] == 0x28000000u && gp0_cmd_source_addr >= 0x70000 &&
        gp0_cmd_source_addr < 0xe0000) {
        ws_bg_phase_note(0x30u);
        return;
    }
    if (count < 7 || ((w[0] >> 24) & 0xe4u) != 0x24u)
        return;
    unsigned row = (w[2] >> 16) >> 6;
    if (row == 480 || row == 482)
        ws_bg_phase_note(0x30u);
}
static void sfex_menu_observe(const unsigned *w, unsigned count) {
    sfex_intro_moon(w, count);
    if (gp0_cmd_source_addr < 4 || gp0_cmd_source_addr == ~0u)
        return;
    if (!sfex_is_menu()) {
        if (sfex_stage_panorama(w, count))
            return;
        sfex_note_fighter_geometry(w, count);
        return;
    }
    unsigned op = w[0] >> 24, page = texpage_x | (texpage_y << 4) | (texpage_colors << 7), clut;
    int width = gpu_ws_display_width();
    if (!width || draw_area_right + 1u - draw_area_left != (unsigned)width)
        return;
    if ((op & 0xe4u) == 0x20u &&
        count == ((op & 8u) ? 4u : 3u) * ((op & 16u) ? 2u : 1u) + ((op & 16u) ? 0u : 1u)) {
        sfex_clip_grid_polygon(gp0_cmd_buf, op, width);
    }
    if (op == 0x28u && count == 5) {
        sfex_tile_front(gp0_cmd_buf, op, width, psx_ws_x_margin(), page);
        return;
    }
    int rect = (op & 0xfcu) == 0x64u && count == 4;
    if (rect)
        page = texpage_x | (texpage_y << 4) | (texpage_colors << 7);
    else if ((op & 0xe4u) == 0x24u &&
             count == ((op & 8u) ? 4u : 3u) * ((op & 16u) ? 3u : 2u) + ((op & 16u) ? 0u : 1u))
        page = w[(op & 0x10) ? 5 : 4] >> 16;
    else
        return;
    clut = w[2] >> 16;
    const uint16_t *vram = gpu_get_vram_ptr();
    unsigned u = w[2] & 255u, v = (w[2] >> 8) & 255u;
    if (rect && (w[3] & 1023u) == (unsigned)width && width == 512 &&
        (int16_t)w[1] + draw_offset_x == (int)draw_area_left) {
        /* Match the actual wrapped texel, including scrolling menu tiles. */
        unsigned window = texture_window_value;
        unsigned mask_x = (window & 31u) * 8u, mask_y = ((window >> 5) & 31u) * 8u;
        u = (u & ~mask_x) | (((window >> 10) * 8u) & mask_x);
        v = (v & ~mask_y) | (((window >> 15) * 8u) & mask_y);
    }
    const struct SfexTexture *bg = sfex_find_background(vram, page, clut, u, v);
    if (!bg) {
        if (rect)
            sfex_tile_front(gp0_cmd_buf, op, width, psx_ws_x_margin(), page);
        else
            sfex_clip_grid_polygon(gp0_cmd_buf, op, width);
        return;
    }

    if (bg->kind == SFEX_TILE) {
        if (rect && (int16_t)w[1] + draw_offset_x == (int)draw_area_left &&
            (w[3] & 1023u) == (unsigned)width) {
            int margin = psx_ws_x_margin();
            if (margin <= 0 || width + 2 * margin > 1023)
                return;
            sfex_tile_frame = ((uint32_t)s_frame_count);
            sfex_tile_fingerprint = bg->fingerprint;
            /* The original full-width SPRT uses E2's texture-window repeat.
               Starting earlier with the same UV phase preserves the native
               tile pitch in both center and reveal. */
            sfex_offset_x(gp0_cmd_buf + 1, -margin);
            gp0_cmd_buf[2] = (w[2] & ~255u) | ((w[2] - margin) & 255u);
            gp0_cmd_buf[3] = (w[3] & 0xffff0000u) | (unsigned)(width + 2 * margin);

        } else if (rect)
            gpu_ws_tag_repeat_rect(gp0_cmd_source_addr - 4, 128);
        else
            gpu_ws_tag_background_prim(gp0_cmd_source_addr - 4);
    } else if (bg->kind == SFEX_SPLASH) {
        sfex_splash_edges(w, rect, page, clut, width, vram);
    } else if (bg->kind == SFEX_RAYS || bg->kind == SFEX_FLAMES || bg->kind == SFEX_CLOUDS) {
        gpu_ws_tag_background_prim(gp0_cmd_source_addr - 4);
    }
}
#endif
