/* An EX2 fighter living on a side: what every imported fighter shares (Sagat, Hayate). ex2_fighter.c builds the PAC; this
 * keeps one per costume, writes it over the slot fighter's, and serves the skeleton, the joint skin, the animation bank
 * and the poses from it. The instruction hooks call these from one place (extra_characters.c or the fighter's own file). */
#pragma once

#include <stdint.h>

#include "ex2_fighter.h"

struct CPUState;

/* Counter names must be literals (psx_mod_counter_add keeps the pointer). */
typedef struct Ex2SideCounters {
    const char *build_failed, *built, *write_failed, *pac_applied, *skin_frames, *seam_vertices, *seam_exact,
        *skeleton_applied, *anim_redirects, *pose_missing, *poses_served;
} Ex2SideCounters;

#define EX2_SIDE_COUNTERS(name) \
    {name ".build_failed", name ".built", name ".write_failed", name ".pac_applied", name ".skin_frames", \
     name ".seam_vertices", name ".seam_exact", name ".skeleton_applied", name ".anim_redirects", name ".pose_missing", \
     name ".poses_served"}

typedef struct Ex2Mat { float m[3][4]; } Ex2Mat;

typedef struct Ex2Side {
    uint32_t ex2_id, slot_id;           /* fighter in the EX2, fighter whose cell and code he uses in the alpha */
    Ex2Pac* pacs;                       /* [3], one per costume, built on first use */
    uint8_t* live;                      /* [2], the side's PAC in RAM is his */
    uint8_t* failed;                    /* building failed: the variant is withdrawn */
    int (*slot_pac)(const uint8_t** data, uint32_t* size);      /* the slot fighter's stock PAC */
    void (*finish)(Ex2Pac* pac, uint32_t costume);              /* own texture and the like, once per build (or NULL) */
    /* Matrices (camera included, like the game's) of the frames the alpha's skeleton does not have
     * (EX2_LINK_FIRST on, `nlinks` of them), given the real bones'; NULL when he has none. */
    void (*links)(uint32_t side, uint32_t fighter, const Ex2Mat* bones, Ex2Mat links[EX2_LINKS]);
    uint32_t nlinks;
    Ex2SideCounters count;
    uint32_t bones;                     /* of the slot, set when the first PAC is built */
} Ex2Side;

void ex2_side_reset(Ex2Side* s);
void ex2_side_apply_pac(Ex2Side* s, uint32_t side);             /* fighter PAC, right after the read */
int ex2_side_pac_live(const Ex2Side* s, uint32_t side);         /* 1..3 = costume + 1 of the PAC in RAM, 0 = not his */
void ex2_side_sync(Ex2Side* s, uint32_t side);                  /* after a state load: `live` from what is in RAM */
/* The side a live fighter struct belongs to, or -1 (not a side, not his, another fighter id). */
int ex2_side_of(const Ex2Side* s, uint32_t fighter);

/* Hook bodies: 1 when this fighter handled the call. */
int ex2_side_skeleton(Ex2Side* s, struct CPUState* cpu);        /* 0x80163DDC */
int ex2_side_draw(Ex2Side* s, struct CPUState* cpu);            /* 0x8010C1E0 */
int ex2_side_anim_lookup(Ex2Side* s, struct CPUState* cpu, uint32_t address);   /* 0x8011562C, 0x80115870 */
int ex2_side_pose(Ex2Side* s, struct CPUState* cpu, uint32_t address);          /* the four pose readers */

/* A sample on a private voice of the SPU, as loud as the game would play the same line. The fighters that talk at the end of the
 * match use it: the EX2 keeps those lines in a second bank, with no room in the sound memory next to the fight's. */
#define EX2_PHASE       0x801D39B9u     /* phase of the match (EX2 0x801E6671): 7 = end of the round, 8 = end of the match */
#define EX2_PHASE_MATCH 8u
int ex2_private_play(unsigned slot, uint32_t bank, const Ex2Sample* sample);

void ex2_mat_mul(const Ex2Mat* a, const Ex2Mat* b, Ex2Mat* o);
int ex2_mat_inverse(const Ex2Mat* a, Ex2Mat* o);
