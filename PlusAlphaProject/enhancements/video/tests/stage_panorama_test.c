/* Synthetic STG2 data only. Build as a standalone C11 translation unit. */
#include <assert.h>
#include <stdint.h>
#include <string.h>

struct CPUState {
    uint32_t gpr[32];
};
static uint8_t ram[2 << 20];
static unsigned gp0_cmd_source_addr, s_frame_count;
static int draw_offset_x, draw_offset_y, sfex_video_enabled, draws, saw_left, saw_right;
static int view_margin = 86;
static uint8_t *memory_get_ram_ptr(void) { return ram; }
static int gpu_ws_display_width(void) { return 512; }
static int psx_ws_x_margin(void) { return view_margin; }
static void ws_bg_phase_note(unsigned op) { assert(op == 0x30); }
static void gr_set_color_modulation(int r, int g, int b, int raw) {
    assert(r == 0x60 && g == r && b == r && raw == 0);
}
static void gr_set_semi_transparency(int on, int mode) { assert(!on && !mode); }
static int left_column, right_column;
static void gr_draw_textured_rect_scaled(int x, int y, int w, int h, int u0, int v0, int u1, int v1,
                                         int cx, int cy, int page) {
    assert(w == 128 && h == 32 && v0 == 224 && v1 == 255);
    assert(cx == 16 && cy == 2 && y >= 0 && y <= 160 && page == 1);
    /* The left tile is flipped, the right tile is unflipped. */
    if (x < 0) {
        assert(u0 == left_column + 63 && u1 == left_column);
        saw_left++;
    } else {
        assert(x >= 512 && u0 == right_column && u1 == right_column + 63);
        saw_right++;
    }
    draws++;
}
#include "../sfex_stage_panorama.h"

static void write32(unsigned offset, uint32_t val) { memcpy(ram + offset, &val, sizeof(val)); }
static void setup(unsigned columns, unsigned camera_column, unsigned bank) {
    memset(ram, 0, sizeof ram);
    sfex_reset_stage_camera();
    write32(0x20800, 20);
    write32(0x20804, 20 + 104 * columns);
    write32(0x1d4df4, 0x80020814);
    write32(0x1d4e10, 0x606060);
    /* Last fine position before the five middle columns would be shifted.
     * At x=-64, both neighboring columns intersect a margin of 86. */
    write32(0x1d4dfe, camera_column * 64 + 32);
    struct CPUState cpu = {0};
    cpu.gpr[5] = 0x80035800 + bank * 45 * 40;
    sfex_record_stage_camera(&cpu, 0x801118c4);
    left_column = (camera_column - 1) & (columns - 1);
    right_column = (camera_column + 5) & (columns - 1);
    for (unsigned c = 0; c < columns; ++c) {
        for (unsigned r = 0; r < 13; ++r) {
            uint8_t *t = ram + 0x20814 + 8 * (c * 13 + r);
            t[0] = c;
            t[1] = 1;
            t[2] = 224;
            t[4] = 129;
            t[6] = (int)c == left_column;
        }
    }
    draws = saw_left = saw_right = 0;
}
int main(void) {
    sfex_video_enabled = 1;
    for (unsigned cols = 16; cols <= 32; cols *= 2)
        for (unsigned c = 0; c < cols; ++c) {
            for (unsigned bank = 0; bank < 2; ++bank) {
                ++s_frame_count;
                setup(cols, c, bank);
                unsigned cmd[9] = {0x2c606060u, (uint16_t)-64, 0, 64, 0, 32u << 16};
                gp0_cmd_source_addr = 0x35804 + bank * 45 * 40;
                assert(sfex_stage_panorama(cmd, 9));
                assert(saw_left == 6 && saw_right == 6 && draws == 12);
                assert(sfex_stage_panorama(cmd, 9) && draws == 12);
                ++s_frame_count;
                /* No center sky packets at all. Only the correct floor bank and a
                 * freshly recorded camera may anchor the two visible sky columns. */
                for (unsigned i = 0; i < 5; ++i)
                    for (unsigned r = 0; r < 13; ++r)
                        ram[0x20815 + 8 * (((c + i) & (cols - 1)) * 13 + r)] = 255;
                cmd[0] = 0x3c606060;
                gp0_cmd_source_addr = 0x37cd4 + (bank ? 60 : 8);
                assert(sfex_stage_panorama(cmd, 9) && draws == 24);
                s_frame_count += 3;
                assert(!sfex_stage_panorama(cmd, 9) && draws == 24);
            }
        }
    return 0;
}
