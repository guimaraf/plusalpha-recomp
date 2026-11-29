#ifndef SFEX_INTRO_MOON_H
#define SFEX_INTRO_MOON_H

/* In the scripted title sequence, MOON.TIM occupies the 4-bit page at
   (896,0) with its only CLUT at (352,496). Its 256x256 image is submitted
   as one flat textured quad. Both host backdrop passes would widen the
   moon. Suppress these passes only for this command, preserving its original
   game-authored diameter, position and UV coordinates. */
static unsigned sfex_restore_moon_backdrop;
static void sfex_intro_moon(const unsigned *w, unsigned count) {
    if (sfex_restore_moon_backdrop) {
        gpu_ws_set_nw_backdrop(!sfex_is_menu());
        sfex_restore_moon_backdrop = 0;
    }
    if (w != gp0_cmd_buf || count != 9 || w[0] >> 24 != 0x2c || w[2] >> 16 != 0x7c16 ||
        ((w[4] >> 16) & 0x19fu) != 0x0e || gp0_cmd_source_addr < 4 || gp0_cmd_source_addr == ~0u ||
        sfex_is_menu() || memory_get_ram_ptr()[0x1d39c0] != 0x0d || psx_ws_x_margin() <= 0)
        return;
    gpu_ws_tag_world_primitive(gp0_cmd_source_addr - 4, 1);
    gpu_ws_set_nw_backdrop(0);
    sfex_restore_moon_backdrop = 1;
}
#endif
