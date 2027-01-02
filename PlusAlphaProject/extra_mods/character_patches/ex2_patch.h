/* Moves from Street Fighter EX2 Plus for the game's own fighters (Character Patches): what is common to Pullum, Guile, Ryu and
 * C. Jack. Each fighter's recipe (tools/<fighter>_*_recipe.py over tools/ex2_patch.py) becomes an `Ex2Patch`: words, positions and
 * CRCs, no disc data. The animations, hit records, textures and the EX2 tables of the new routines come from the player's own EX2
 * disc ("ex2-disc" resource). */
#pragma once

#include "character_patches.h"
#include "../extra_characters/ex2/ex2_fighter.h"

#include <stdint.h>

typedef struct Ex2PatchCopy {           /* rows of an EX2 file into the fighter's effect sheet (PAC section 4) */
    const char* file;
    uint32_t src, src_step, dst, dst_step, bytes, rows;
} Ex2PatchCopy;

#define EX2_PATCH_FILL_MAX 256u

typedef struct Ex2PatchFill {           /* a table of the EX2 overlay: its words are zero in the recipe */
    const char* file;
    uint32_t src, bytes, word;          /* position in the file, size, first word of `words` it goes to */
} Ex2PatchFill;

typedef struct Ex2PatchCounters {       /* the runtime keeps the pointers: literals only */
    const char *applied, *guard, *no_disc, *build_failed, *sheet, *list;
} Ex2PatchCounters;
#define EX2_PATCH_COUNTERS(name) {"patch." name "_applied", "patch." name "_guard", "patch." name "_no_disc", \
                                  "patch." name "_build_failed", "patch." name "_sheet", "patch." name "_list"}

typedef struct Ex2Patch {
    Ex2PatchCounters count;
    uint8_t fighter, ex2_id;
    uint32_t bank, rec0, rec0_bytes, rec0_crc;          /* in the PAC: animation bank and the record that makes room for its index */
    uint32_t records_at, spheres_at, bodies_at;         /* in the PAC: consecutive free slots */
    uint32_t filler[8];                 /* a free record */
    const uint16_t* anims;
    uint32_t nanims;
    const uint8_t (*records)[2];
    uint32_t nrecords;
    const uint8_t (*spheres)[2];
    uint32_t nspheres;
    const uint8_t (*bodies)[2];
    uint32_t nbodies;
    const uint8_t (*changes)[3];        /* record (position in the list), byte, value */
    uint32_t nchanges;
    const uint16_t* aliases;            /* animations with the record of another one and their own hit entry */
    uint32_t naliases;
    const uint32_t (*rooms)[3];         /* dead areas that take poses: side 1 address, bytes, CRC of what the disc has there, 0 = not checked */
    uint32_t nrooms;
    const Ex2PatchCopy* sheet;
    uint32_t nsheet, sheet_crc;
    uint32_t data_bytes, data_crc, hits_crc;
    uint32_t still;                     /* a bit for each of `anims`: its poses keep the body in place (the hip's z is zero) */
    uint8_t guest_id;                   /* a second EX2 fighter: the last ones of each list come from him; none without guest_anims */
    uint32_t guest_anims, guest_records, guest_spheres, guest_bodies;
    const uint32_t *own, *own_hits;     /* a move with nothing from EX2: its data (the rest is zero) and hit records; NULL = read the disc */
    uint32_t own_bytes;
    const Ex2PatchFill* fill;           /* NULL without tables */
    uint32_t nfill, fill_crc;           /* CRC of the tables, one after the other */
    uint32_t nwords, npatches, nentries;                /* the last `nentries` patches are overlay words */
    struct {
        uint32_t base, copy, data;
        const uint32_t* words;
        const uint32_t (*patches)[3];   /* address, new word, original word */
    } side[2];
} Ex2Patch;

typedef struct Ex2PatchState {
    Ex2Move move;
    uint8_t fill[EX2_PATCH_FILL_MAX];   /* the tables read from the disc; valid while `move` is */
    int failed;
} Ex2PatchState;

typedef struct Ex2PatchRow {            /* a new line of the pause menu's Command List */
    uint8_t row[12];                    /* 0 special, 1 super; icons up to 0xFF */
    const char* name;
} Ex2PatchRow;

#define EP_SITE_PAC1    0x8018E4F0u     /* first instruction after the side 1 PAC read, before its textures go to VRAM */
#define EP_SITE_PAC2    0x8018E5D0u
#define EP_WORD_PAC     0x3C03801Du
#define EP_SITE_LIST    0x8018B3E8u     /* addu at,at,v1: at = 0x801B7CCC, v1 = 4 * id, v0 = side * 0x1528 */
#define EP_WORD_LIST    0x00230821u

void ex2_patch_reset(Ex2PatchState* state);             /* activation: the donor may have changed */
void ex2_patch_sheet(const Ex2Patch* patch, uint32_t side);                         /* EP_SITE_PAC1/2 */
int ex2_patch_overlay(const Ex2Patch* patch, Ex2PatchState* state, uint32_t side);  /* CP_SITE_OVL; 1 = the side has the moves */
/* EP_SITE_LIST: the fighter's list with the new lines, the first `nspecials` before the supers. A row with the name of one of the
 * game's supers changes its command in place. */
void ex2_patch_list(const Ex2Patch* patch, struct CPUState* cpu, const Ex2PatchRow* rows, uint32_t nrows, uint32_t nspecials);
