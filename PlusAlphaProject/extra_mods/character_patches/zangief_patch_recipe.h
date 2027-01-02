/* Gerado por tools/zangief_patch_recipe.py: nao edite. Posicoes, CRCs e palavras; nenhum dado dos discos. */
#pragma once

#include "ex2_patch.h"

#define ZGP_STATE 0x9u
#define ZGP_ACTIVE 0xBu
#define ZGP_USED 0x148Cu
#define ZGP_PARRY 0x148Du
#define ZGP_BALL 0x148Eu
static const uint16_t zgp_anims[] = {0x329};
/* registro ou esfera do EX2, vaga no alpha */
static const uint8_t zgp_records[][2] = {{63, 240}};
static const uint8_t zgp_spheres[][2] = {{70, 240}, {71, 241}};
static const uint8_t zgp_bodies[][2] = {{6, 240}, {7, 241}, {8, 242}, {9, 243}};
/* registro (posicao na lista), byte, valor */
static const uint8_t zgp_changes[][3] = {{0, 0, 0x0}, {0, 13, 0x40}};
/* arquivo do EX2, posicao, passo, posicao no PAC, passo, bytes por linha, linhas */
static const Ex2PatchCopy zgp_sheet[] = {
    {0}
};
static const uint16_t zgp_aliases[] = {0};
/* area morta do lado 1: endereco, bytes, CRC do que o disco tem nela (0: nao confere) */
static const uint32_t zgp_rooms[][3] = {
    {0, 0, 0}
};
static const uint32_t zgp_words_side1[] = {
    0x27BDFFE8u, 0xAFBF0014u, 0xAFB00010u, 0x00808021u, 0x96020070u, 0x96031500u, 0x30420002u, 0x14400026u,
    0x96041502u, 0x96051504u, 0x00641026u, 0x00431024u, 0x00853026u, 0x00C43024u, 0x00461025u, 0x30420FC0u,
    0x38420500u, 0x1440001Cu, 0x92031513u, 0x34020003u, 0x10620019u, 0x96021512u, 0x92031517u, 0x304200FFu,
    0x38420013u, 0x38630009u, 0x00431025u, 0x14400004u, 0x9202148Cu, 0x00000000u, 0x14400007u, 0x00000000u,
    0x02002021u, 0x34050006u, 0x0C0575C6u, 0x34060009u, 0x10400009u, 0x00000000u, 0x02002021u, 0x0C05784Bu,
    0x34050013u, 0xA200148Cu, 0x34020009u, 0xA2021517u, 0x10000003u, 0xA2001518u, 0x0C011185u, 0x02002021u,
    0x8FBF0014u, 0x8FB00010u, 0x03E00008u, 0x27BD0018u, 0x90821517u, 0x34030009u, 0x10430003u, 0x00000000u,
    0x08011307u, 0x00000000u, 0x08011E3Cu, 0x00000000u, 0x27BDFFE8u, 0xAFB00010u, 0x00808021u, 0xAFBF0014u,
    0x9202148Cu, 0x34030001u, 0x1043002Fu, 0x92020005u, 0x00000000u, 0x14400025u, 0x00000000u, 0xA2030005u,
    0xA2001513u, 0xA200148Du, 0x0C056860u, 0x34050800u, 0x96030070u, 0x00000000u, 0x30620080u, 0x14400002u,
    0x34620004u, 0x3062FFFBu, 0x3042FFE7u, 0xA6020070u, 0x34030000u, 0xA2031519u, 0x0C0567C6u, 0x02002021u,
    0x02002021u, 0x0C04553Bu, 0x34050331u, 0x02002021u, 0x0C056BFBu, 0x3C051F80u, 0x3C031F80u, 0x94620000u,
    0x94630008u, 0xA6020012u, 0xA603001Au, 0x96050070u, 0x92040002u, 0x34060008u, 0x00003821u, 0x0C05A1E2u,
    0x30A50001u, 0x1000000Bu, 0x00000000u, 0x0C045863u, 0x02002021u, 0x920201D5u, 0x00000000u, 0x30420001u,
    0x10400004u, 0x00000000u, 0xA200148Du, 0x0C056791u, 0x02002021u, 0x8FBF0014u, 0x8FB00010u, 0x03E00008u,
    0x27BD0018u,
};
/* endereco, palavra nova, palavra original; as ultimas 2 sao do overlay */
static const uint32_t zgp_patches_side1[][3] = {
    {0x8004E8F0u, 0xFFFF92F4u, 0x08000000u},
    {0x8004E8F4u, 0x08000000u, 0x00000022u},
    {0x8004E82Cu, 0xFFFF91C4u, 0x000000C8u},
    {0x8008976Cu, 0xFFFBFABDu, 0x00000000u},
    {0x80043004u, 0x80047800u, 0x80044614u},
    {0x80043008u, 0x800478D0u, 0x80044C1Cu},
};
static const uint32_t zgp_words_side2[] = {
    0x27BDFFE8u, 0xAFBF0014u, 0xAFB00010u, 0x00808021u, 0x96020070u, 0x96031500u, 0x30420002u, 0x14400026u,
    0x96041502u, 0x96051504u, 0x00641026u, 0x00431024u, 0x00853026u, 0x00C43024u, 0x00461025u, 0x30420FC0u,
    0x38420500u, 0x1440001Cu, 0x92031513u, 0x34020003u, 0x10620019u, 0x96021512u, 0x92031517u, 0x304200FFu,
    0x38420013u, 0x38630009u, 0x00431025u, 0x14400004u, 0x9202148Cu, 0x00000000u, 0x14400007u, 0x00000000u,
    0x02002021u, 0x34050006u, 0x0C0575C6u, 0x34060009u, 0x10400009u, 0x00000000u, 0x02002021u, 0x0C05784Bu,
    0x34050013u, 0xA200148Cu, 0x34020009u, 0xA2021517u, 0x10000003u, 0xA2001518u, 0x0C023805u, 0x02002021u,
    0x8FBF0014u, 0x8FB00010u, 0x03E00008u, 0x27BD0018u, 0x90821517u, 0x34030009u, 0x10430003u, 0x00000000u,
    0x08023987u, 0x00000000u, 0x080244BCu, 0x00000000u, 0x27BDFFE8u, 0xAFB00010u, 0x00808021u, 0xAFBF0014u,
    0x9202148Cu, 0x34030001u, 0x1043002Fu, 0x92020005u, 0x00000000u, 0x14400025u, 0x00000000u, 0xA2030005u,
    0xA2001513u, 0xA200148Du, 0x0C056860u, 0x34050800u, 0x96030070u, 0x00000000u, 0x30620080u, 0x14400002u,
    0x34620004u, 0x3062FFFBu, 0x3042FFE7u, 0xA6020070u, 0x34030000u, 0xA2031519u, 0x0C0567C6u, 0x02002021u,
    0x02002021u, 0x0C04553Bu, 0x34050331u, 0x02002021u, 0x0C056BFBu, 0x3C051F80u, 0x3C031F80u, 0x94620000u,
    0x94630008u, 0xA6020012u, 0xA603001Au, 0x96050070u, 0x92040002u, 0x34060008u, 0x00003821u, 0x0C05A1E2u,
    0x30A50001u, 0x1000000Bu, 0x00000000u, 0x0C045863u, 0x02002021u, 0x920201D5u, 0x00000000u, 0x30420001u,
    0x10400004u, 0x00000000u, 0xA200148Du, 0x0C056791u, 0x02002021u, 0x8FBF0014u, 0x8FB00010u, 0x03E00008u,
    0x27BD0018u,
};
/* endereco, palavra nova, palavra original; as ultimas 2 sao do overlay */
static const uint32_t zgp_patches_side2[][3] = {
    {0x800982F0u, 0xFFFF92F4u, 0x08000000u},
    {0x800982F4u, 0x08000000u, 0x00000022u},
    {0x8009822Cu, 0xFFFF91C4u, 0x000000C8u},
    {0x800D316Cu, 0xFFFBFABDu, 0x00000000u},
    {0x8008CA04u, 0x80091200u, 0x8008E014u},
    {0x8008CA08u, 0x800912D0u, 0x8008E61Cu},
};
static const Ex2Patch zgp_patch = {
    .count = EX2_PATCH_COUNTERS("zangief"), .fighter = 0x0F, .ex2_id = 0x17,
    .bank = 0x2Cu, .rec0 = 0xF4u, .rec0_bytes = 296u, .rec0_crc = 0xAFEDBEF3u,
    .records_at = 0x390A8u, .spheres_at = 0x39A28u, .filler = {0xFFu, 0x0u, 0x0u, 0x0u, 0x0u, 0x0u, 0x0u, 0x0u},
    .anims = zgp_anims, .nanims = 1u, .records = zgp_records, .nrecords = 1u, .spheres = zgp_spheres, .nspheres = 2u, .bodies = zgp_bodies, .nbodies = 4u, .bodies_at = 0x3A228u, .changes = zgp_changes, .nchanges = 2u,
    .aliases = zgp_aliases, .naliases = 0u, .rooms = zgp_rooms, .nrooms = 0u,
    .sheet = zgp_sheet, .nsheet = 0u, .sheet_crc = 0x00000000u,
    .data_bytes = 2656u, .data_crc = 0x2BD49984u, .hits_crc = 0xEDA82FA9u,
    .still = 1u,
    .nwords = 121u, .npatches = 6u, .nentries = 2u,
    .side = {
        {0x80047800u, 0x800479F0u, 0x80047B20u, zgp_words_side1, zgp_patches_side1},
        {0x80091200u, 0x800913F0u, 0x80091520u, zgp_words_side2, zgp_patches_side2},
    },
};
#ifdef EX2_PATCH_BLOCKS   /* so para tools/xc_variant_images.py, do lado 1: codigo, copia do registro, fim dos dados */
static const uint32_t zgp_layout[5] = {0x80047800u, 0x80047800u, 0x800479E4u, 0x800479F0u, 0x80048580u};
static const uint32_t zgp_entries[3] = {0x80047800u, 0x800478D0u, 0x800478F0u};
#endif
