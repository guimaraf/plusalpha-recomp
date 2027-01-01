/* Paridade C x Python do conversor do Sagat (extra_mods/extra_characters/ex2/ex2_fighter.c x tools/model_view2/ex2_to_alpha.py).
 *   t.exe <disco do EX2 (.bin, setores de 2352)> <PL/P0C.PAC do alpha> <SLUS_005.48> <pasta com P0C_EX2_16_<roupa>.PAC do Python>
 * Imprime, por roupa, o tamanho, o numero de bytes diferentes do PAC do Python e os ids e slots que as receitas citam.
 * Saida 0 so se as tres roupas sairem identicas. A textura propria (ex2_texture.c) e conferida a parte: depois da conversao pura,
 * aplica-se ex2_texture_apply e compara-se com P0C_EX2_16_<roupa>_tex.PAC (Python com a textura), e confere-se que uma TIM adulterada
 * nao recebe nada (guarda). Compilar com: gcc -I<PlusAlphaProject>/extra_mods/extra_characters/ex2 -I<...>/sagat ex2_fighter.c
 * ex2_texture.c este.c -lm */
#include "ex2_fighter.h"
#include "sagat_texture_recipe.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t* slurp(const char* p, long* n) {
    FILE* f = fopen(p, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    *n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t* b = (uint8_t*)malloc((size_t)*n);
    if (fread(b, 1, (size_t)*n, f) != (size_t)*n) { fclose(f); free(b); return NULL; }
    fclose(f);
    return b;
}

int main(int argc, char** argv) {
    if (argc < 5) return 2;
    long bn, pn, en;
    uint8_t* bin = slurp(argv[1], &bn);
    uint8_t* pac = slurp(argv[2], &pn);
    uint8_t* exe = slurp(argv[3], &en);
    if (!bin || !pac || !exe) return 2;
    const long sectors = bn / 2352;
    uint8_t* canon = (uint8_t*)malloc((size_t)sectors * 2048);
    for (long i = 0; i < sectors; ++i) memcpy(canon + i * 2048, bin + i * 2352 + 24, 2048);
    free(bin);
    Ex2Disc d = {canon, (uint64_t)sectors * 2048, NULL};
    Ex2Slot s;
    memset(&s, 0, sizeof(s));
    s.pac = pac;
    s.pac_size = (uint32_t)pn;
    s.bones = 19;
    s.id = 0x0C;
    const uint32_t load = 0x80101000, hdr = 0x800;
    const uint8_t* sk = exe + 0x801B4230 + 12 * 0x0C - load + hdr;
    uint32_t kids = *(const uint32_t*)(sk + 4);
    memset(s.parent, 0xFF, sizeof(s.parent));
    for (int b = 0; b < 19; ++b) {
        const uint8_t* row = exe + kids + 8 * b - load + hdr;
        for (int k = 0; k < row[0]; ++k)
            if (row[1 + k] < 19) s.parent[row[1 + k]] = (uint8_t)b;
    }
    memcpy(s.bone_part, exe + 0x801B4368 - load + hdr, 19);
    int bad = 0;
    for (int c = 0; c < 3; ++c) {
        Ex2Pac out;
        const char* why;
        if (!ex2_build_pac(&d, 0x16, (uint32_t)c, &s, &out, &why)) {
            printf("falhou: %s\n", why);
            return 1;
        }
        char path[1024];
        snprintf(path, sizeof(path), "%s/P0C_EX2_16_%d.PAC", argv[4], c);
        long rn = 0;
        uint8_t* ref = slurp(path, &rn);
        long diff = 0;
        for (long i = 0; ref && i < rn && i < (long)out.size; ++i)
            if (ref[i] != out.data[i]) ++diff;
        printf("roupa %d: tamanho %u python %ld diferencas %ld\n", c, out.size, rn, diff);
        bad |= !ref || diff || rn != (long)out.size;
        {   /* textura propria: aplicada na copia, igual ao Python; adulterada, recusada sem tocar no PAC */
            snprintf(path, sizeof(path), "%s/P0C_EX2_16_%d_tex.PAC", argv[4], c);
            long tn = 0;
            uint8_t* tex = slurp(path, &tn);
            uint8_t* copy = (uint8_t*)malloc(out.size);
            memcpy(copy, out.data, out.size);
            const int applied = ex2_texture_apply(copy, out.size, (uint32_t)c, &sagat_texture);
            long tdiff = 0;
            for (long i = 0; tex && i < tn && i < (long)out.size; ++i)
                if (tex[i] != copy[i]) ++tdiff;
            uint32_t tim;
            memcpy(&tim, copy + 12, 4);
            const int again = ex2_texture_apply(copy, out.size, (uint32_t)c, &sagat_texture);      /* ja aplicada: nao e mais a original */
            memcpy(copy, out.data, out.size);
            copy[tim + 8 + 12 + 512 + 12 + 5000] ^= 0x11;                              /* um texel da pagina original adulterado */
            uint8_t* tampered = (uint8_t*)malloc(out.size);
            memcpy(tampered, copy, out.size);
            const int refused = !ex2_texture_apply(copy, out.size, (uint32_t)c, &sagat_texture) && memcmp(copy, tampered, out.size) == 0;
            printf("  textura aplicada %d diferencas %ld tamanho %u python %ld de_novo %d adulterada_recusada %d\n", applied, tdiff, out.size, tn, again, refused);
            bad |= !tex || !applied || tdiff || tn != (long)out.size || again || !refused;
            free(tex);
            free(copy);
            free(tampered);
        }
        printf("  throw_anim");
        for (int k = 0; k < 4; ++k) printf(" 0x%X", out.throw_anim[k]);
        printf(" throw_rec");
        for (int k = 0; k < 4; ++k) printf(" %u", out.throw_rec[k]);
        printf("\n  special_anim");
        for (int k = 0; k < 8; ++k) printf(" 0x%X", out.special_anim[k]);
        printf(" special_rec");
        for (int k = 0; k < 9; ++k) printf(" %u", out.special_rec[k]);
        printf("\n  super_anim");
        for (int k = 0; k < (int)EX2_SUPER_ANIMS; ++k) printf(" 0x%X", out.super_anim[k]);
        printf(" super_rec");
        for (int k = 0; k < (int)EX2_SUPER_RECS; ++k) printf(" %u", out.super_rec[k]);
        printf(" hold_rec");
        for (int k = 0; k < (int)EX2_HOLD_RECS; ++k) printf(" %u", out.hold_rec[k]);
        printf("\n");
        uint32_t points = 0;                                    /* tabela de pontos por nivel e rank (conferida no .py) */
        for (uint32_t l = 0; l < EX2_DAMAGE_LEVELS; ++l)
            for (uint32_t r = 0; r < EX2_DAMAGE_RANKS; ++r) points = points * 31u + out.level_points[l][r];
        fprintf(stderr, "niveis %d %u", c, points);
        for (int k = 0; k < 256; ++k) fprintf(stderr, " %u", out.hit_level[k]);
        fprintf(stderr, "\n");
        free(ref);
        ex2_pac_free(&out);
    }
    {   /* voz do Sagat: banco e linhas (ex2_voice) */
        Ex2Voice v;
        const char* why;
        if (!ex2_voice(&d, 0x16, &v, &why)) {
            printf("voz falhou: %s\n", why);
            return 1;
        }
        printf("voz banco %u vh %u linhas %u\n", v.bank_size, v.vh_size, v.nlines);
        printf("voz_linhas");
        for (uint32_t i = 0; i < v.nlines; ++i) printf(" %02X%02X%02X%02X", v.line[i][0], v.line[i][1], v.line[i][2], v.line[i][3]);
        printf("\nvoz_dor");
        for (int i = 0; i < 4; ++i) printf(" %02X%02X%02X%02X", v.pain[i][0], v.pain[i][1], v.pain[i][2], v.pain[i][3]);
        printf("\n");
        const char* none;
        Ex2Voice bad_voice;
        printf("voz_id_invalido %d\n", ex2_voice(&d, 0x40, &bad_voice, &none));
        /* as falas de vitoria (Sagat, Blanka e Hayate) e o som de disparo: amostra, tom e soma dos bytes */
        static const uint32_t ids[3] = {0x16, 0x10, 0x1E};
        for (int k = 0; k < 3; ++k) {
            Ex2Victory w;
            if (!ex2_victory(&d, ids[k], &w, &none)) { printf("vitoria falhou: %s\n", none); return 1; }
            printf("vitoria");
            for (uint32_t i = 0; i < w.nlines; ++i) {
                uint32_t sum = 0;
                for (uint32_t b = 0; b < w.line[i].size; ++b) sum += w.body[w.line[i].offset + b];
                printf(" %X:%X:%X:%X:%X:%X:%X:%X", w.line[i].offset, w.line[i].size, w.line[i].pitch, w.line[i].adsr_lo,
                       w.line[i].adsr_hi, w.line[i].volume, w.line[i].tone_volume, sum);
            }
            printf("\n");
        }
        const uint8_t* body;
        Ex2Sample fx;
        if (!ex2_effect(&d, 0x2A, &body, &fx, &none)) { printf("efeito falhou: %s\n", none); return 1; }
        uint32_t sum = 0;
        for (uint32_t b = 0; b < fx.size; ++b) sum += body[fx.offset + b];
        printf("efeito %X:%X:%X:%X:%X:%X:%X:%X\n", fx.offset, fx.size, fx.pitch, fx.adsr_lo, fx.adsr_hi, fx.volume, fx.tone_volume, sum);
        Ex2Victory bad_victory;
        printf("vitoria_invalida %d %d\n", ex2_victory(&d, 0x40, &bad_victory, &none), ex2_effect(&d, 0x99, &body, &fx, &none));
    }
    return bad;
}
