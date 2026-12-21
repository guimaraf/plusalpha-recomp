/* Harness for tools/tests/test_costume_texture_recipe.py: applies costume_texture_apply() with the generated CJack entry to the TIM
 * of one section of a PAC file, twice, and writes the result. Usage: harness in.pac out.pac section
 * Prints "<first code> <second code>". */
#include "costume_texture.h"
#include "costume_textures_recipe.h"

#include <stdio.h>
#include <stdlib.h>

int main(int argc, char** argv) {
    FILE* f;
    long n;
    unsigned char* b;
    unsigned sec, off;
    int r1, r2;
    if (argc != 4) return 2;
    f = fopen(argv[1], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    n = ftell(f);
    fseek(f, 0, SEEK_SET);
    b = (unsigned char*)malloc((size_t)n);
    if (!b || fread(b, 1, (size_t)n, f) != (size_t)n) return 2;
    fclose(f);
    sec = (unsigned)atoi(argv[3]);
    off = (unsigned)b[4 * sec] | (unsigned)b[4 * sec + 1] << 8 | (unsigned)b[4 * sec + 2] << 16 | (unsigned)b[4 * sec + 3] << 24;
    if (off >= (unsigned long)n) return 2;
    r1 = costume_texture_apply(b + off, (uint32_t)((unsigned long)n - off), &ctx_cjack3);
    r2 = costume_texture_apply(b + off, (uint32_t)((unsigned long)n - off), &ctx_cjack3);
    f = fopen(argv[2], "wb");
    if (!f || fwrite(b, 1, (size_t)n, f) != (size_t)n) return 2;
    fclose(f);
    printf("%d %d\n", r1, r2);
    return 0;
}
