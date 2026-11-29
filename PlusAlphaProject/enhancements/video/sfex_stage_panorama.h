#ifndef SFEX_STAGE_PANORAMA_H
#define SFEX_STAGE_PANORAMA_H
static int sfex_stage_i16(const unsigned char *p) { return (int16_t)(p[0] | p[1] << 8); }
struct SfexStageCamera {
    int x, y;
    unsigned valid, frame;
};
static struct SfexStageCamera stage_camera[2];
static unsigned stage_frame = ~0u;
static void sfex_record_stage_camera(struct CPUState *cpu, uint32_t pc) {
    (void)pc;
    if (!sfex_video_enabled)
        return;
    unsigned bank = (cpu->gpr[5] & 0x1fffffffu) - 0x35800u;
    if (bank != 0 && bank != 45 * 40)
        return;
    const unsigned char *ram = memory_get_ram_ptr();
    stage_camera[bank != 0] =
        (struct SfexStageCamera){sfex_stage_i16(ram + 0x1d4dfe), sfex_stage_i16(ram + 0x1d4e02), 1,
                                 ((uint32_t)s_frame_count)};
}
static void sfex_reset_stage_camera(void) {
    stage_camera[0].valid = stage_camera[1].valid = 0;
    stage_frame = ~0u;
}
static void sfex_stage_column(const unsigned char *tiles, int column, int x, int y, int first_row,
                              int row_count) {
    const unsigned char *cells = tiles + column * 13 * 8;
    for (int k = 0; k < row_count; ++k, y += 32) {
        int row = first_row + k;
        const unsigned char *t = cells + 8 * (row < 0 ? 0 : row > 12 ? 12 : row);
        if (t[1] == 255)
            continue;
        int u0 = t[0], u1 = u0 + 63, v0 = t[2], v1 = v0 == 224 ? 255 : v0 + 32;
        if (t[6] || t[7]) {
            int tmp = u1;
            u1 = u0;
            u0 = tmp;
        }
        unsigned clut = t[4] | t[5] << 8, cx = (clut & 63) * 16, cy = clut >> 6;
        gr_draw_textured_rect_scaled(x, y, 128, 32, u0, v0, u1, v1, cx, cy, t[1]);
    }
}
/* SLUS-00548 function 0x801118C4 emits five 128x32 tile columns. The panorama in
   STG2 has 13 rows per column and wraps horizontally. Read the neighbouring
   columns in the same order, with the same UV, palette and row clamp. */
static int sfex_stage_panorama(const unsigned *w, unsigned count) {
    unsigned index = gp0_cmd_source_addr - 4u - 0x35800u;
    unsigned ground = gp0_cmd_source_addr - 4u - 0x37cd0u;
    int tile = index < 90 * 40 && index % 40 == 0 && count == 9 && (w[0] >> 24) == 0x2c &&
               (int16_t)w[3] - (int16_t)w[1] == 128 &&
               (int16_t)(w[5] >> 16) - (int16_t)(w[1] >> 16) == 32;
    /* Transparent cells emit no GPU command. In a frame with an entirely
       transparent middle, use the first floor quad as the draw-order marker. */
    if (!tile && (stage_frame == ((uint32_t)s_frame_count) || ground >= 100 * 112 ||
                  (w[0] >> 24) != 0x3c || (ground % 112 != 8 && ground % 112 != 60)))
        return 0;
    if (tile && stage_frame == ((uint32_t)s_frame_count))
        return 1;
    unsigned bank = tile ? index / (45 * 40) : ground % 112 == 60;
    struct SfexStageCamera cam = stage_camera[bank];
    if (!tile && (!cam.valid || ((uint32_t)s_frame_count) - cam.frame > 2u))
        return 0;
    const unsigned char *ram = memory_get_ram_ptr(), *pack = ram + 0x20800;
    unsigned first, limit, ptr;
    memcpy(&first, pack, 4);
    memcpy(&limit, pack + 4, 4);
    memcpy(&ptr, ram + 0x1d4df4, 4);
    unsigned cols = (limit - first) / 104;
    if (first != 20 || (ptr & 0x1fffffffu) != 0x20800 + first || (cols != 16 && cols != 32) ||
        limit - first != cols * 104)
        return 0;
    int width = gpu_ws_display_width(), margin = psx_ws_x_margin();
    if (width != 512 || margin <= 0)
        return 0;
    int x = tile ? (int16_t)w[1] : -2 * (cam.x & 63);
    int y = tile ? (int16_t)(w[1] >> 16) : -(cam.y & 31);
    int fine_x = ((-x) & 127) / 2, fine_y = (-y) & 31;
    /* The game alternates between two packet lists. The simulation can
       already be preparing a new camera angle while drawing the older list. */
    int scroll_x = cam.valid ? cam.x : sfex_stage_i16(ram + 0x1d4dfe);
    int scroll_y = cam.valid ? cam.y : sfex_stage_i16(ram + 0x1d4e02);
    int col0 = (scroll_x - fine_x + 32) >> 6;
    int row0 = (scroll_y - fine_y + 16) >> 5;
    int rows = 6 - row0;
    if (rows > 9)
        rows = 9;
    if (!tile) {
        for (int i = 0; i < 5; ++i)
            for (int j = 0; j < rows; ++j) {
                int row = row0 + 7 + j;
                int cell = ((col0 + i) & (cols - 1)) * 13 + (row < 0 ? 0 : row > 12 ? 12 : row);
                if (pack[first + cell * 8 + 1] != 255)
                    return 0;
            }
    }
    stage_frame = ((uint32_t)s_frame_count);
    ws_bg_phase_note(0x30u);
    unsigned color;
    memcpy(&color, ram + 0x1d4e10, 4);
    if (tile)
        color = w[0];
    gr_set_color_modulation(color & 255, (color >> 8) & 255, (color >> 16) & 255, 0);
    gr_set_semi_transparency(0, 0);
    int origin = -fine_x * 2;
    for (int i = -1; origin + (i + 1) * 128 > -margin; --i)
        sfex_stage_column(pack + first, (col0 + i) & (cols - 1), draw_offset_x + origin + i * 128,
                          draw_offset_y - fine_y, row0 + 7, rows);
    for (int i = 5; origin + i * 128 < width + margin; ++i)
        sfex_stage_column(pack + first, (col0 + i) & (cols - 1), draw_offset_x + origin + i * 128,
                          draw_offset_y - fine_y, row0 + 7, rows);
    return 1;
}
#endif
