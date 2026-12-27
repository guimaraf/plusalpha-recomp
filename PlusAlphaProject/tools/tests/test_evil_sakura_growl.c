/* Teste isolado de evil_sakura_growl.h (compilado e executado por test_evil_sakura_growl.py): aplica o rosnado no banco
 * de som passado e grava o resultado. Uso: t <banco> <saida> */
#include <stdio.h>
#include <stdlib.h>

#include "../../extra_mods/extra_characters/evil_sakura/evil_sakura_growl.h"

int main(int argc, char** argv) {
    static uint8_t bank[EG_BANK_BYTES + EG_BYTES], again[EG_BANK_BYTES + EG_BYTES];
    FILE* f = argc == 3 ? fopen(argv[1], "rb") : NULL;
    if (!f || fread(bank, 1, EG_BANK_BYTES, f) != EG_BANK_BYTES) return 2;
    fclose(f);
    memcpy(again, bank, sizeof(bank));
    if (!eg_patch_bank(bank) || !eg_patch_bank(again)) return 3;
    if (memcmp(bank, again, sizeof(bank))) return 4;               /* sempre o mesmo som */
    if (eg_patch_bank(again)) return 5;                            /* um banco ja alterado e recusado */
    f = fopen(argv[2], "wb");
    if (!f || fwrite(bank, 1, sizeof(bank), f) != sizeof(bank)) return 6;
    fclose(f);
    return 0;
}
