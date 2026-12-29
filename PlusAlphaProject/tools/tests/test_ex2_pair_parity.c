/* Paridade C x Python do conversor para um par qualquer (lutador do EX2, slot do alpha):
 *   t.exe <disco do EX2 (.bin, setores de 2352)> <PL/Pxx.PAC do slot> <SLUS_005.48> <pasta> <id EX2 hexa> <slot hexa>
 * Compara, por roupa, o PAC, as poses e os desvios com <pasta>/<roupa>.pac, .poses e .redir gravados pelo Python; depois aplica a
 * textura propria do lutador e compara com <roupa>.tex. */
#include "ex2_fighter.h"
#include "../../extra_mods/extra_characters/blanka/blanka_texture_recipe.h"
#include "../../extra_mods/extra_characters/hayate/hayate_texture_recipe.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t* slurp(const char* p, long* n) {
    FILE* f = fopen(p, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    *n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t* b = (uint8_t*)malloc((size_t)*n + 1);
    if (fread(b, 1, (size_t)*n, f) != (size_t)*n) { fclose(f); free(b); return NULL; }
    fclose(f);
    return b;
}

static long compare(const char* dir, int c, const char* ext, const void* got, uint32_t size) {
    char path[1024];
    long n = 0, diff = 0;
    snprintf(path, sizeof(path), "%s/%d.%s", dir, c, ext);
    uint8_t* ref = slurp(path, &n);
    if (!ref) return -1;
    if (n != (long)size) diff = labs(n - (long)size) + 1000000;
    for (long i = 0; i < n && i < (long)size; ++i)
        if (ref[i] != ((const uint8_t*)got)[i]) ++diff;
    free(ref);
    return diff;
}

int main(int argc, char** argv) {
    if (argc < 7) return 2;
    long bn, pn, en;
    uint8_t* bin = slurp(argv[1], &bn);
    uint8_t* pac = slurp(argv[2], &pn);
    uint8_t* exe = slurp(argv[3], &en);
    if (!bin || !pac || !exe) return 2;
    const uint32_t ex2_id = (uint32_t)strtoul(argv[5], NULL, 16), slot = (uint32_t)strtoul(argv[6], NULL, 16);
    const long sectors = bn / 2352;
    uint8_t* canon = (uint8_t*)malloc((size_t)sectors * 2048);
    for (long i = 0; i < sectors; ++i) memcpy(canon + i * 2048, bin + i * 2352 + 24, 2048);
    free(bin);
    Ex2Disc d = {canon, (uint64_t)sectors * 2048};
    Ex2Slot s;
    memset(&s, 0, sizeof(s));
    const uint32_t load = 0x80101000, hdr = 0x800;
    const uint8_t* sk = exe + 0x801B4230 + 12 * slot - load + hdr;
    uint32_t kids;
    memcpy(&kids, sk + 4, 4);
    s.pac = pac;
    s.pac_size = (uint32_t)pn;
    s.bones = sk[8];
    s.id = slot;
    s.parts = exe[0x801B3510 + slot - load + hdr];
    memset(s.parent, 0xFF, sizeof(s.parent));
    for (uint32_t b = 0; b < s.bones; ++b) {
        const uint8_t* row = exe + kids + 8 * b - load + hdr;
        for (int k = 0; k < row[0]; ++k)
            if (row[1 + k] < s.bones) s.parent[row[1 + k]] = (uint8_t)b;
    }
    memcpy(s.bone_part, exe + 0x801B4368 - load + hdr, s.bones);
    int bad = 0;
    for (int c = 0; c < 3; ++c) {
        Ex2Pac out;
        const char* why;
        if (!ex2_build_pac(&d, ex2_id, (uint32_t)c, &s, &out, &why)) {
            printf("falhou: %s\n", why);
            return 1;
        }
        uint16_t redir[64];
        for (uint32_t k = 0; k < out.nredir; ++k) { redir[2 * k] = out.redir_from[k]; redir[2 * k + 1] = out.redir_to[k]; }
        const long dp = compare(argv[4], c, "pac", out.data, out.size);
        const long ds = compare(argv[4], c, "poses", out.poses, out.npose ? out.pose_off[out.npose] : 0);
        const long dr = compare(argv[4], c, "redir", redir, out.nredir * 4);
        printf("roupa %d pac %ld poses %ld desvios %ld tamanho 0x%X residente 0x%X esqueleto 0x%X arvore 0x%X pacotes_extra 0x%X pele %u npose %u\n",
               c, dp, ds, dr, out.size, out.resident, out.skeleton, out.tree, out.packet_extra, out.nskin, out.npose);
        for (int k = 0; c == 0 && k < 0x100; ++k)
            if (out.ex2_of[k]) printf("id %X=%X\n", 0x300 + k, out.ex2_of[k]);
        if (ex2_id == 0) {                                                  /* Kairi: no texture of his own */
            bad |= dp || ds || dr;
            ex2_pac_free(&out);
            continue;
        }
        const Ex2Texture* texture = ex2_id == 0x10 ? &blanka_texture : &hayate_texture;
        uint8_t* page = ex2_texture_page(out.data, out.size);
        page[5000] ^= 0x11;                                                 /* pagina adulterada: recusada */
        const int refused = !ex2_texture_apply(out.data, out.size, (uint32_t)c, texture);
        page[5000] ^= 0x11;
        const int intact = compare(argv[4], c, "pac", out.data, out.size) == 0;
        const int applied = ex2_texture_apply(out.data, out.size, (uint32_t)c, texture);
        const long dt = compare(argv[4], c, "tex", out.data, out.size);
        printf("textura %d aplicada %d diferencas %ld adulterada_recusada %d\n", c, applied, dt, refused && intact);
        bad |= dp || ds || dr || !applied || dt || !refused || !intact;
        ex2_pac_free(&out);
    }
    free(canon);
    free(pac);
    free(exe);
    return bad;
}
