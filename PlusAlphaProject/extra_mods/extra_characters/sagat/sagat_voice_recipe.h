/* Gerado por tools/sagat_voice_recipe.py: nao editar. */
/* Receita das vozes do Sagat: bloco de codigo dos normais, trocas e tabela das chamadas. Sem bytes do jogo. */
#ifndef SAGAT_VOICE_RECIPE_H
#define SAGAT_VOICE_RECIPE_H

#include <stdint.h>

typedef struct { uint32_t addr, value, old; } SvPatch;
typedef struct { uint32_t addr, value; } SvGuard;
typedef struct { uint32_t ra; uint8_t in, out; } SvRemap;

#define SV_DATA_OFF 0x120u      /* celula, dor e linhas depois do codigo do bloco */
#define SV_CELL_OFF 0x0u
#define SV_PAIN_OFF 0x10u
#define SV_LINES_OFF 0x20u
#define SV_LINES_MAX 20u      /* linhas de voz do bloco (as do EX2 e as mudas) */
#define SV_DATA_BYTES 0x70u
#define SV_SILENT 19u
#define SV_ROUND 0xF0u
#define SV_FIGHT 0xF1u
#define SV_VOICE_SHOT 4u
#define SV_VOICE_CANNON 5u
#define SV_SITE_VOICE 0x801687A8u    /* lw a0,($at) */
#define SV_WORD_VOICE 0x8C240000u
#define SV_SITE_PAIN 0x80168A4Cu     /* addiu a1,a1,0x4E64 */
#define SV_WORD_PAIN 0x24A54E64u
#define SV_SITE_BANK 0x801683D8u     /* lui s2,0x8008, logo depois da leitura do banco */
#define SV_WORD_BANK 0x3C128008u

static const uint8_t sv_win_round[3] = {0, 1, 3};
static const uint8_t sv_win_fight[5] = {1, 2, 3, 4, 5};

/* Faixas de codigo das receitas (lado 1; o lado 2 soma 0x49A00): as chamadas de voz delas passam sem mudar. */
static const uint32_t sv_own[3][2] = {
    {0x80046C20u, 0x80047970u},
    {0x8004C800u, 0x8004E800u},
    {0x80045480u, 0x80046C1Cu},
};

/* Chamadas do codigo do alpha que o Sagat alcanca: endereco de retorno do jal (lado 1), indice pedido -> indice dele. */
static const SvRemap sv_remap[12] = {
    {0x80048414u, 0x13u, 0x13u},   /* overlay 0x8004823C estado 2 (pose 0x324 -> 0x306), contador 1: fala do Ryu, desviada por win_leg */
    {0x80048608u, 0x15u, 0x13u},   /* overlay 0x8004823C estado 1 (pose 0x324 -> 0x306), contador 0xA: fala do Ryu, desviada por win_leg */
    {0x80048608u, 0x14u, 0x13u},   /* overlay 0x8004823C estado 2, contador 0x3C: 2a fala do Ryu, desviada por win_leg */
    {0x80048608u, 0x13u, 0x13u},   /* overlay 0x8004823C estado 2, outro lutador (id != 0xC): inalcancavel para o Sagat */
    {0x80048608u, 0x11u, 0x13u},   /* overlay 0x8004823C estado 1, outro lutador (id != 0xC): inalcancavel para o Sagat */
    {0x80048608u, 0x08u, 0x13u},   /* overlay 0x8004823C estados 3/4, fim da 0x328: 2a fala (o EX2 tem uma so) */
    {0x80048590u, 0x05u, 0x13u},   /* overlay 0x8004823C estados 3/4 (pose 0x327 -> 0x307), quadro 0x17: fala do Ryu, desviada por win_a */
    {0x80048590u, 0x12u, 0x13u},   /* overlay 0x8004823C estado 8, contador 0x25: 2a fala */
    {0x800484C8u, 0x11u, 0x13u},   /* overlay 0x8004823C estado 8, contador 1: muda */
    {0x801428C8u, 0x07u, 0x13u},   /* executavel 0x801427EC objeto de efeito do super (+0xB8 = lutador): grito do super */
    {0x80162EC0u, 0x07u, 0x13u},   /* executavel 0x80162D68 objeto de corte do super (modo 0x13): grito do super */
    {0x80155508u, 0x11u, 0x12u},   /* executavel 0x8015547C estado 16 do modo 0x13 (anim 0x324, 80 quadros): provocacao */
};

/* Lado 1: codigo em 0x8004E300 (70 palavras), dados em 0x8004E420 ate 0x8004E490; troca em 0x8004477C. */
#define SV_BLOCK_BASE_SIDE1 0x8004E300u
static const uint32_t sv_block_side1[70] = {
    0x92021517u, 0x00000000u, 0x24030002u, 0x1043000Au, 0x2406000Du, 0x24030005u,
    0x10430007u, 0x00000000u, 0x24030010u, 0x1443000Eu, 0x00000000u, 0x2406000Eu,
    0x080138CFu, 0x24030003u, 0x24030006u, 0x860201DAu, 0x00000000u, 0x14430006u,
    0x00000000u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x92021517u, 0x00000000u, 0x080111E1u, 0x00000000u, 0x860301DAu, 0x2402001Au,
    0x1462000Bu, 0x92020006u, 0x00000000u, 0x14400008u, 0x24020001u, 0xA2020006u,
    0x240600F0u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x08012186u, 0x00000000u, 0x860301DAu, 0x2402003Cu, 0x14620007u, 0x00000000u,
    0x240600F1u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x08012164u, 0x00000000u, 0x0C045863u, 0x00000000u, 0x860301DAu, 0x2402003Cu,
    0x14620007u, 0x00000000u, 0x240600F1u, 0x00003821u, 0x96050070u, 0x92040002u,
    0x0C05A1E2u, 0x30A50001u, 0x08012186u, 0x00000000u,
};
static const SvGuard sv_guards_side1[8] = {
    {0x80044780u, 0x00000000u},
    {0x80044784u, 0x00021080u},
    {0x80048548u, 0x34020001u},
    {0x80048590u, 0x920201D5u},
    {0x80048614u, 0x02002021u},
    {0x80048374u, 0x00000000u},
    {0x800483E0u, 0x92040002u},
    {0x80048618u, 0x8FBF0018u},
};
static const SvPatch sv_patches_side1[5] = {
    {0x8004477Cu, 0x080138C0u, 0x92021517u},
    {0x80048544u, 0x080138ECu, 0x860301DAu},
    {0x80048610u, 0x080138F8u, 0x0C045863u},
    {0x80048370u, 0x080138DCu, 0x8E02139Cu},
    {0x800483DCu, 0x080138DCu, 0x8E02139Cu},
};

/* Lado 2: codigo em 0x80097D00 (70 palavras), dados em 0x80097E20 ate 0x80097E90; troca em 0x8008E17C. */
#define SV_BLOCK_BASE_SIDE2 0x80097D00u
static const uint32_t sv_block_side2[70] = {
    0x92021517u, 0x00000000u, 0x24030002u, 0x1043000Au, 0x2406000Du, 0x24030005u,
    0x10430007u, 0x00000000u, 0x24030010u, 0x1443000Eu, 0x00000000u, 0x2406000Eu,
    0x08025F4Fu, 0x24030003u, 0x24030006u, 0x860201DAu, 0x00000000u, 0x14430006u,
    0x00000000u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x92021517u, 0x00000000u, 0x08023861u, 0x00000000u, 0x860301DAu, 0x2402001Au,
    0x1462000Bu, 0x92020006u, 0x00000000u, 0x14400008u, 0x24020001u, 0xA2020006u,
    0x240600F0u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x08024806u, 0x00000000u, 0x860301DAu, 0x2402003Cu, 0x14620007u, 0x00000000u,
    0x240600F1u, 0x00003821u, 0x96050070u, 0x92040002u, 0x0C05A1E2u, 0x30A50001u,
    0x080247E4u, 0x00000000u, 0x0C045863u, 0x00000000u, 0x860301DAu, 0x2402003Cu,
    0x14620007u, 0x00000000u, 0x240600F1u, 0x00003821u, 0x96050070u, 0x92040002u,
    0x0C05A1E2u, 0x30A50001u, 0x08024806u, 0x00000000u,
};
static const SvGuard sv_guards_side2[8] = {
    {0x8008E180u, 0x00000000u},
    {0x8008E184u, 0x00021080u},
    {0x80091F48u, 0x34020001u},
    {0x80091F90u, 0x920201D5u},
    {0x80092014u, 0x02002021u},
    {0x80091D74u, 0x00000000u},
    {0x80091DE0u, 0x92040002u},
    {0x80092018u, 0x8FBF0018u},
};
static const SvPatch sv_patches_side2[5] = {
    {0x8008E17Cu, 0x08025F40u, 0x92021517u},
    {0x80091F44u, 0x08025F6Cu, 0x860301DAu},
    {0x80092010u, 0x08025F78u, 0x0C045863u},
    {0x80091D70u, 0x08025F5Cu, 0x8E02139Cu},
    {0x80091DDCu, 0x08025F5Cu, 0x8E02139Cu},
};

#endif
