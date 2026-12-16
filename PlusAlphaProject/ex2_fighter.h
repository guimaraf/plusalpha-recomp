/* EX2 Plus fighter -> EX Plus Alpha fighter PAC (C port of
 * tools/model_view2/ex2_to_alpha.py, which documents the format decisions).
 *
 * The donor disc is the player's own Street Fighter EX2 Plus, handed over by
 * the mod framework as verified canonical 2048-byte sectors. Nothing from it
 * is stored in the port. */
#pragma once

#include <stdint.h>

typedef struct Ex2Disc {
    const uint8_t* bytes;   /* canonical sectors: sector n at n * 2048 */
    uint64_t size;
} Ex2Disc;

typedef struct Ex2Slot {
    const uint8_t* pac;     /* the slot fighter's stock alpha PAC (template) */
    uint32_t pac_size;
    uint8_t parent[32];     /* slot skeleton parents (alpha EXE), 0xFF = root */
    uint8_t bone_part[32];  /* alpha bone -> mesh part table, 0xFF = none */
    uint32_t bones;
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

typedef struct Ex2Pac {
    uint8_t* data;          /* malloc'ed; free with ex2_pac_free */
    uint32_t size;
    uint32_t resident;      /* bytes that must stay in RAM after the load */
    uint32_t skeleton;      /* offset of the raw bone offsets (6 bytes per bone) */
    uint32_t polygons;
    Ex2SkinVertex* skin;    /* malloc'ed */
    uint32_t nskin;
} Ex2Pac;

/* Find a file ("PL/P16X.PAC") on the donor disc. Returns 1 and the span. */
int ex2_find_file(const Ex2Disc* disc, const char* path, const uint8_t** data, uint32_t* size);

/* Build the PAC of EX2 fighter `ex2_id` for costume 0..2 over the slot's PAC.
 * Returns 0 (and a short reason) when anything does not match expectations. */
int ex2_build_pac(const Ex2Disc* disc, uint32_t ex2_id, uint32_t costume, const Ex2Slot* slot,
                  Ex2Pac* out, const char** reason);

void ex2_pac_free(Ex2Pac* pac);
