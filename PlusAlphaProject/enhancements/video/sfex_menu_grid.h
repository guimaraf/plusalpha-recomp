/* The scrolling menus submit a second page one viewport width away.
 * Clip its foreground polygons to the same 512 pixels as the matching
 * foreground sprites. The backdrop is submitted and widened separately. */
static void sfex_clip_grid_polygon(unsigned *w, unsigned op, int width) {
    if (sfex_tile_frame != ((uint32_t)s_frame_count) || width != 512)
        return;
    int gouraud = (op >> 4) & 1, textured = (op >> 2) & 1;
    int count = (op & 8) ? 4 : 3;
    int stride = 1 + gouraud + textured;
    int x[4], lo = 32767, hi = -32768;
    for (int i = 0; i < count; ++i) {
        x[i] = (int16_t)w[1 + i * stride] + draw_offset_x - (int)draw_area_left;
        if (x[i] < lo)
            lo = x[i];
        if (x[i] > hi)
            hi = x[i];
    }
    if (lo >= 0 && hi <= width)
        return;
    if (hi <= 0 || lo >= width) {
        for (int i = 0; i < count; ++i)
            sfex_offset_x(w + 1 + i * stride, lo - x[i]);
        return;
    }
    if (count != 4 || gouraud || hi == lo)
        return;
    /* All portraits and colour swatches on sliding pages are axis-aligned
       quads, with two vertices on either side. Interpolate U along each row
       when a partially visible card crosses the page boundary. */
    for (int i = 0; i < 4; ++i)
        if (x[i] != lo && x[i] != hi)
            return;
    int adjustments[4] = {0};
    for (int i = 0; i < 4; ++i) {
        if (x[i] >= 0 && x[i] <= width)
            continue;
        int edge = x[i] < 0 ? 0 : width, j;
        if (textured) {
            unsigned y = w[1 + i * stride] >> 16;
            for (j = 0; j < 4; ++j)
                if (x[i] != x[j] && (w[1 + j * stride] >> 16) == y)
                    break;
            if (j == 4)
                return;
            int u0 = w[2 + i * stride] & 255u, u1 = w[2 + j * stride] & 255u;
            adjustments[i] = (edge - x[i]) * (u1 - u0) / (x[j] - x[i]);
        }
    }
    for (int i = 0; i < 4; ++i) {
        int edge = x[i] < 0 ? 0 : x[i] > width ? width : x[i];
        if (edge == x[i])
            continue;
        sfex_offset_x(w + 1 + i * stride, edge - x[i]);
        if (textured) {
            unsigned uv = w[2 + i * stride];
            w[2 + i * stride] = (uv & ~255u) | ((uv + adjustments[i]) & 255u);
        }
    }
}

static void sfex_draw_menu_polyline(int x0, int y0, int x1, int y1, unsigned short color) {
    if (sfex_is_menu() && sfex_tile_frame == ((uint32_t)s_frame_count) &&
        draw_area_right + 1u - draw_area_left == 512u) {
        const int left = (int)draw_area_left, right = (int)draw_area_right;
        if ((x0 < left && x1 < left) || (x0 > right && x1 > right))
            return;
        if (x0 != x1) {
            int dx = x1 - x0, dy = y1 - y0;
            int a = x0 < left ? left : x0 > right ? right : x0;
            int b = x1 < left ? left : x1 > right ? right : x1;
            y0 += (a - x0) * dy / dx;
            y1 += (b - x1) * dy / dx;
            x0 = a;
            x1 = b;
        }
    }
    gr_draw_line(x0, y0, x1, y1, color);
}
