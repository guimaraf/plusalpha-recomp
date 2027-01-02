/* EX2 Plus fighter -> EX Plus Alpha fighter PAC (C port of
 * tools/model_view2/ex2_to_alpha.py, which documents the format decisions).
 *
 * The donor disc is the player's own Street Fighter EX2 Plus, handed over by
 * the mod framework as verified files (installed disc) or verified canonical
 * 2048-byte sectors (disc image). Nothing from it is stored in the port. */
#pragma once

#include <stdint.h>

typedef struct Ex2Disc {
    const uint8_t* bytes;   /* canonical sectors: sector n at n * 2048 */
    uint64_t size;
    /* When set, files come from here and bytes/size are unused. */
    int (*file)(const char* path, const uint8_t** data, uint32_t* size);
} Ex2Disc;

typedef struct Ex2Slot {
    const uint8_t* pac;     /* the slot fighter's stock alpha PAC (template) */
    uint32_t pac_size;
    uint8_t parent[32];     /* slot skeleton parents (alpha EXE), 0xFF = root */
    uint8_t bone_part[32];  /* alpha bone -> mesh part table, 0xFF = none */
    uint32_t bones;
    uint32_t parts;         /* parts of the slot's main mesh (alpha EXE 0x801B3510); used when the bone tree differs */
    uint32_t id;            /* slot fighter id in the alpha (picks the animation mapping) */
} Ex2Slot;

/* A joint-skin vertex whose original bone (src) is not the bone of the part
 * it was placed in (target). Each frame the plugin rewrites it in the PAC:
 * position = inverse(M_target) * M_src * p, normal likewise without the
 * translation, with the frame's bone matrices. Offsets are from the PAC start. */
typedef struct Ex2SkinVertex {
    uint32_t pos;           /* s16 x, y, z */
    uint32_t norm;          /* s16 nx, ny, nz */
    uint8_t target, src;
    float p[3], n[3];       /* in the src bone's space */
} Ex2SkinVertex;

#define EX2_DAMAGE_LEVELS 0x40u
#define EX2_DAMAGE_RANKS  32u

typedef struct Ex2Pac {
    uint8_t* data;          /* malloc'ed; free with ex2_pac_free */
    uint32_t size;
    uint32_t resident;      /* bytes that must stay in RAM after the load */
    uint32_t skeleton;      /* offset of the raw bone offsets (6 bytes per bone) */
    uint32_t tree;          /* offset of the fighter's own children table (8 bytes per bone), 0 = the slot's tree */
    uint32_t packet_extra;  /* bytes the main mesh's packet area grows by (the 0xF180 and 0xF1C0 of 0x80163CB0) */
    uint32_t polygons;
    Ex2SkinVertex* skin;    /* malloc'ed */
    uint32_t nskin;
    /* Animation bank (tools/model_view2/ex2_anims.py). Section 0 keeps only
     * records and frames; each frame's pose word is EX2_POSE_TOKEN | index into
     * `poses`. Before the game reads a pose the plugin copies it to `stage`
     * (offset from the PAC start) and points the reader there. */
    uint32_t stage;
    uint8_t* poses;         /* malloc'ed: every pose, alpha format, back to back */
    uint32_t* pose_off;     /* malloc'ed: npose + 1 offsets into `poses` */
    uint32_t npose;
    /* ids outside bank 3 the slot asks for and the EX2 fighter replaces:
     * served instead, without changing the id the game stores */
    uint16_t redir_from[32], redir_to[32];
    uint32_t nredir;
    uint16_t ex2_of[0x100];             /* EX2 id behind each id 0x300 + i of the bank, 0 = the slot's own animation */
    /* What the Sagat throw code (tools/sagat_throw_recipe.py) cites by number: the ids served for the EX2
     * animations 0x326, 0x327, 0x329 and 0x32A (knee loop and finish, thrower and opponent) and the slot indices
     * the EX2 hit records 0, 1, 2 and 0x11 were copied to. All zero when the pair has no throw data. */
    uint16_t throw_anim[4];
    uint8_t throw_rec[4];
    /* What the Sagat special moves (tools/sagat_special_recipe.py) cite by number: the ids served for the EX2
     * animations 0x317 (Tiger Shot), 0x31A (Ground), 0x31D (Blow), 0x320 (Crush) and 0x338 (Fake), then the three
     * extra ids that repeat the Blow's animation record (EX2 0x31E, 0x31F and 0x339, which only differ in their hit
     * entries); and the slots the EX2 hit records 0x30..0x35 and 0x52..0x54 (the Blow variants') were copied to.
     * All zero when the pair has no special data. */
    uint16_t special_anim[8];
    uint8_t special_rec[9];
    /* What the Sagat Guard Break, Cannon, Raid and Cyclone (tools/sagat_super_recipe.py) cite by number: the ids
     * served for the EX2 animations 0x30A (Guard Break), 0x32D (Tiger Raid), 0x32E (its second part, an extra id),
     * 0x32F (Tiger Cyclone, round 0), 0x330 and 0x331 (rounds 1 and 2, extra ids) and 0x33A (the end of round 2, an
     * extra id), then 0x332 and 0x336 (Tiger Storm: the kicks and the final pose); and the slot the EX2 hit record 9 (the Tiger Cannon ball) was copied to, after every other record.
     * All zero when the pair has no such data. */
    uint16_t super_anim[9];
    uint8_t super_rec[1];
    /* The first slot of the pair of hit records (the same record in both slots) the Sagat Tiger Storm holds the ball
     * in his hand with (tools/sagat_super_recipe.py, HOLD_REC): the EX2 record 0x0B, ex2_hits rule 13. Zero when the pair
     * has none. */
    uint8_t hold_rec[1];
    /* Damage in EX2 terms: the level (byte 1) each hit record of the slot had before hit_translate, and the EX2 table of
     * points by level and rank (0x801D83E8). A record that is still the slot's keeps its own level, unless both
     * fighters have a record for the same common animation (0x200..0x2FF): then it is the EX2 one's. */
    uint8_t hit_level[256];
    uint8_t level_points[EX2_DAMAGE_LEVELS][EX2_DAMAGE_RANKS];
} Ex2Pac;

/* Frames of the pieces an EX2 overlay moves by itself (Hayate's ponytail, Kairi's hair): skin vertices may follow these "bones", which
 * the alpha's skeleton does not have; the plugin gives them a matrix every frame. */
#define EX2_LINK_FIRST   24u
#define EX2_LINKS        4u      /* the most a fighter has */
#define EX2_LINKS_HAYATE 2u
#define EX2_LINKS_KAIRI  4u
typedef struct Ex2Link { uint8_t head; int16_t rest[6]; } Ex2Link;   /* real bone; angles x, y, z and position at rest */
extern const Ex2Link ex2_links_hayate[EX2_LINKS_HAYATE], ex2_links_kairi[EX2_LINKS_KAIRI];

#define EX2_POSE_TOKEN   0x04000000u
#define EX2_STAGE_BYTES  0x60u
#define EX2_EXTRA_IDS    32u     /* most extra ids that repeat an owner's animation record (ex2_anims.EXTRA_ALIASES) */
#define EX2_SPECIAL_RECS 9u
#define EX2_SUPER_RECS   1u
#define EX2_HOLD_RECS    1u
#define EX2_SUPER_ANIMS  9u

/* Find a file ("PL/P16X.PAC") on the donor disc. Returns 1 and the span. */
int ex2_find_file(const Ex2Disc* disc, const char* path, const uint8_t** data, uint32_t* size);

/* Build the PAC of EX2 fighter `ex2_id` for costume 0..2 over the slot's PAC.
 * Returns 0 (and a short reason) when anything does not match expectations. */
int ex2_build_pac(const Ex2Disc* disc, uint32_t ex2_id, uint32_t costume, const Ex2Slot* slot,
                  Ex2Pac* out, const char** reason);

/* The voice of EX2 fighter `ex2_id` (docs/IMPORTAR_LUTADOR_EX2.md, stage 6): his sound bank as the alpha's loader reads
 * it (`PLSND/PxxS.PAC`: u32 8, u32 offset of the body, VAB header, VAB body) and the lines his code plays, taken from the EX2
 * executable (voice lines: `0x801D7CF8 + 4 * id` -> 4 bytes each {program, tone, note, volume}, ended by 0xFF; pain lines:
 * `0x801D7E24 + 16 * id`, four of them: light, medium, heavy, knockout). `bank` points into the disc image. Fails (0 and a
 * short reason) when anything is not what the plugin was built for: the bank must fit the loader's scratch buffer. */
#define EX2_VOICE_LINES_MAX 0x20u
#define EX2_BANK_MAX        0x1E800u   /* 61 sectors: the largest bank the alpha reads into 0x8008CA00 */
#define EX2_VH_MAX          0x1020u   /* three programs, the largest VAB header of the alpha's own banks (its buffer is 0x2000 bytes) */

typedef struct Ex2Voice {
    const uint8_t* bank;
    uint32_t bank_size;
    uint32_t vh_size;                   /* bytes of the VAB header (offset of the body - 8) */
    uint8_t line[EX2_VOICE_LINES_MAX][4];
    uint32_t nlines;
    uint8_t pain[4][4];
} Ex2Voice;

int ex2_voice(const Ex2Disc* disc, uint32_t ex2_id, Ex2Voice* out, const char** reason);

/* One sample of an EX2 bank with what the SPU needs to play it (a tone of the VAB at the line's note). */
typedef struct Ex2Sample {
    uint32_t offset, size;              /* in the VAB body, multiples of 16 */
    uint16_t pitch;                     /* 0x1000 = 44.1 kHz */
    uint16_t adsr_lo, adsr_hi;
    uint8_t volume;                     /* of the line, as in the EX2 table (bit 7 = the fighter's fixed voice) */
    uint8_t tone_volume;                /* program volume * tone volume, 0..127 */
} Ex2Sample;

/* What the fighter says when he wins the match. The EX2's voice function (0x801B6488) looks at the phase of the match
 * (0x801E6671): 7, the end of a round, is silent; 8, the end of the match, uses a second list of lines (`id + 0x1F` of the
 * same table) over a second bank (`PLWSND/PxxW.PAC`). An index of a victory routine means nothing in the fight's list. */
#define EX2_VICTORY_LINES_MAX 12u

typedef struct Ex2Victory {
    const uint8_t* body;                /* VAB body, inside the disc image */
    uint32_t body_size;
    Ex2Sample line[EX2_VICTORY_LINES_MAX];
    uint32_t nlines;
} Ex2Victory;

int ex2_victory(const Ex2Disc* disc, uint32_t ex2_id, Ex2Victory* out, const char** reason);

/* Effect `index` of the EX2's fight bank (SND3/PLAY.PAC, table 0x801D7054); `*body` gets the bank's VAB body. */
int ex2_effect(const Ex2Disc* disc, uint32_t index, const uint8_t** body, Ex2Sample* out, const char** reason);

void ex2_pac_free(Ex2Pac* pac);

/* One EX2 move for a stock alpha fighter (Character Patches): his EX2 animations in the alpha format, with what they hit.
 * `data` is one block for the guest: the animation records, their poses and the hit entries, back to back in the order of
 * `anims`; `at` is where the block goes, counted from the fighter's animation bank (it wraps when it is below the bank).
 * `records` and `spheres` say which slot of the alpha's tables each EX2 hit record and attack sphere takes; `hits` gets
 * them, translated, in the same order. Reference: move_data in tools/chunli_patch_recipe.py. */
typedef struct Ex2MoveSpec {
    uint32_t ex2_id, at;
    const uint16_t* anims;
    uint32_t nanims;
    const uint8_t (*records)[2];        /* EX2 index, alpha slot */
    uint32_t nrecords;
    const uint8_t (*spheres)[2];
    uint32_t nspheres;
    const uint8_t* levels;              /* damage level of each record in the alpha's table; EX2_LEVEL_KEEP = as it comes */
    const uint8_t (*bodies)[2];         /* extra body spheres; without them a move that has one is refused */
    uint32_t nbodies;
    const uint16_t* aliases;            /* animations that repeat another's record: only their hit entries are built */
    uint32_t naliases;
    const uint32_t (*rooms)[2];         /* places for the poses before `data`, one after the other: from the bank, bytes */
    uint32_t nrooms;
} Ex2MoveSpec;

#define EX2_LEVEL_KEEP 0xFFu

#define EX2_MOVE_ROOMS 8u

typedef struct Ex2Move {
    uint8_t* data;                      /* malloc'ed; free with ex2_move_free */
    uint32_t size;
    uint8_t* hits;                      /* inside `data`'s allocation: 32 bytes per record, then 8 per sphere and per body */
    uint32_t hits_size;
    uint8_t* rooms;                     /* inside `data`'s allocation: what goes to each room, one after the other */
    uint32_t room_bytes[EX2_MOVE_ROOMS];
} Ex2Move;

int ex2_move_build(const Ex2Disc* disc, const Ex2MoveSpec* spec, Ex2Move* out);
void ex2_move_free(Ex2Move* move);
