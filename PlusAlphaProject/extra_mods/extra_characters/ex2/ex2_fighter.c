/* EX2 Plus fighter -> EX Plus Alpha fighter PAC. C port of
 * tools/model_view2/ex2_to_alpha.py; the tool's docstring explains every
 * decision (part mapping, joint skin, recomputed normals, texture, layout).
 * Keep both in step: `python tools/model_view2/ex2_to_alpha.py --out DIR`
 * writes the reference bytes that this file must reproduce. */
#include "ex2_fighter.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SECTOR           2048u
#define EX2_EXE          "SLUS_011.05"
#define EX2_EXE_LOAD     0x80130000u
#define EX2_EXE_HEADER   0x800u
#define EX2_SKELETONS    0x801D6CA8u
#define EX2_KAO_TABLE    0x801D9548u
#define EX2_KAO_SIZE     43520u
#define EX2_KAO_SET0     0xA000u
#define EX2_PART_SHIFT   2u
#define EX2_BONE_STRIDE  216u
#define EX2_COMMON_BANK  "PL2/BAS.PAC"

#define A_SECTIONS       11u
#define A_PARTS          20u
#define A_PARTS_MAX      24u
#define A_ANIM_BONES     19u
#define A_PAC_MAX        0x4D0A4u  /* largest stock fighter PAC */
#define A_RESIDENT_MAX   0x3E200u  /* side 1 PAC base .. side 2 overlay */
#define A_TPAGE          0x28u
#define A_CLUT_BASE      0x7800u
#define A_PACKET_ROOM    0xF180u   /* main mesh packets; section 2's table follows */

static const uint8_t k_resident[] = {0, 1, 2, 6, 7, 8};
static const uint8_t k_transient[] = {3, 4, 5, 9, 10};

/* ------------------------------------------------------------------ bytes */

static uint16_t rd16(const uint8_t* p) { return (uint16_t)(p[0] | p[1] << 8); }
static int16_t rds16(const uint8_t* p) { return (int16_t)rd16(p); }
static uint32_t rd32(const uint8_t* p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

typedef struct Buf {
    uint8_t* p;
    uint32_t n, cap;
    int fail;
} Buf;

static void buf_put(Buf* b, const void* src, uint32_t n) {
    if (b->fail) return;
    if (b->n + n > b->cap) {
        uint32_t cap = b->cap ? b->cap : 4096;
        while (cap < b->n + n) cap *= 2;
        uint8_t* p = (uint8_t*)realloc(b->p, cap);
        if (!p) { b->fail = 1; return; }
        b->p = p;
        b->cap = cap;
    }
    memcpy(b->p + b->n, src, n);
    b->n += n;
}

static void buf_u16(Buf* b, uint32_t v) { uint8_t x[2] = {(uint8_t)v, (uint8_t)(v >> 8)}; buf_put(b, x, 2); }
static void buf_u32(Buf* b, uint32_t v) { buf_u16(b, v & 0xFFFFu); buf_u16(b, v >> 16); }
static void buf_pad4(Buf* b) { static const uint8_t z[4]; buf_put(b, z, (4u - (b->n & 3u)) & 3u); }

/* ------------------------------------------------------------------ ISO 9660 */

static int iso_lookup(const Ex2Disc* d, uint32_t lba, uint32_t size, const char* name, uint32_t len,
                      uint32_t* out_lba, uint32_t* out_size) {
    uint64_t at = (uint64_t)lba * SECTOR, end = at + size;
    if (end > d->size) return 0;
    while (at < end) {
        const uint8_t* r = d->bytes + at;
        if (r[0] == 0) {                                     /* records never cross a sector */
            at = (at / SECTOR + 1) * SECTOR;
            continue;
        }
        uint32_t nlen = r[32], k = 0;
        while (k < nlen && r[33 + k] != ';') ++k;
        if (k == len) {
            uint32_t i = 0;
            while (i < len) {
                char a = (char)r[33 + i], b = name[i];
                if (a >= 'a' && a <= 'z') a = (char)(a - 32);
                if (b >= 'a' && b <= 'z') b = (char)(b - 32);
                if (a != b) break;
                ++i;
            }
            if (i == len) {
                *out_lba = rd32(r + 2);
                *out_size = rd32(r + 10);
                return 1;
            }
        }
        at += r[0];
    }
    return 0;
}

int ex2_find_file(const Ex2Disc* d, const char* path, const uint8_t** data, uint32_t* size) {
    if (d->file) return d->file(path, data, size);
    if (!d->bytes || d->size < 17u * SECTOR) return 0;
    const uint8_t* pvd = d->bytes + 16u * SECTOR;
    if (pvd[0] != 1 || memcmp(pvd + 1, "CD001", 5) != 0) return 0;
    uint32_t lba = rd32(pvd + 156 + 2), sz = rd32(pvd + 156 + 10);
    while (*path) {
        const char* slash = strchr(path, '/');
        uint32_t len = slash ? (uint32_t)(slash - path) : (uint32_t)strlen(path);
        if (!iso_lookup(d, lba, sz, path, len, &lba, &sz)) return 0;
        path += len + (slash ? 1 : 0);
    }
    if ((uint64_t)lba * SECTOR + sz > d->size) return 0;
    *data = d->bytes + (uint64_t)lba * SECTOR;
    *size = sz;
    return 1;
}

/* ------------------------------------------------------------------ geometry */

typedef double Mat[3][4];

static void bone_matrix(int rx, int ry, int rz, const double t[3], Mat m) {
    const double k = 3.14159265358979323846 / 2048.0;
    const double sx = sin(rx * k), cx = cos(rx * k), sy = sin(ry * k), cy = cos(ry * k);
    const double sz = sin(rz * k), cz = cos(rz * k);
    m[0][0] = cy * cz; m[0][1] = sx * sy * cz - sz * cx; m[0][2] = sy * cx * cz + sx * sz; m[0][3] = t[0];
    m[1][0] = sz * cy; m[1][1] = sx * sy * sz + cx * cz; m[1][2] = cx * sy * sz - sx * cz; m[1][3] = t[1];
    m[2][0] = -sy;     m[2][1] = sx * cy;                m[2][2] = cx * cy;                m[2][3] = t[2];
}

static void mat_mul(Mat a, Mat b, Mat o) {
    Mat r;
    for (int i = 0; i < 3; ++i) {
        for (int c = 0; c < 3; ++c) r[i][c] = a[i][0] * b[0][c] + a[i][1] * b[1][c] + a[i][2] * b[2][c];
        r[i][3] = a[i][0] * b[0][3] + a[i][1] * b[1][3] + a[i][2] * b[2][3] + a[i][3];
    }
    memcpy(o, r, sizeof(Mat));
}

static void mat_inverse(Mat m, Mat o) {
    Mat r;
    for (int i = 0; i < 3; ++i)
        for (int c = 0; c < 3; ++c) r[i][c] = m[c][i];
    for (int i = 0; i < 3; ++i) r[i][3] = -(r[i][0] * m[0][3] + r[i][1] * m[1][3] + r[i][2] * m[2][3]);
    memcpy(o, r, sizeof(Mat));
}

static void mat_apply(Mat m, const double v[3], double o[3]) {
    for (int i = 0; i < 3; ++i) o[i] = m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] + m[i][3];
}

static void cross3(const double* a, const double* b, const double* c, double o[3]) {
    const double u[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]};
    const double v[3] = {c[0] - a[0], c[1] - a[1], c[2] - a[2]};
    o[0] = u[1] * v[2] - u[2] * v[1];
    o[1] = u[2] * v[0] - u[0] * v[2];
    o[2] = u[0] * v[1] - u[1] * v[0];
}

/* Python's round(): halves to even, as nearbyint does in the default mode. */
static int clamp16(double v, int* ok) {
    const double r = nearbyint(v);
    if (r < -32768.0 || r > 32767.0) { *ok = 0; return 0; }
    return (int)r;
}

/* ------------------------------------------------------------------ mesh */

typedef struct Poly {
    uint8_t code, n, pal;
    uint8_t uv[4][2];
    double v[4][3];
    int iv[4][3];
    int in[4][3];
    /* joint skin: dyn[k] = vertex k follows bone src[k] (not the part's bone
     * `target`); sp/sn = its position and bind normal in that bone's space */
    uint8_t dyn[4], src[4], target;
    double sp[4][3], sn[4][3];
} Poly;

typedef struct Part {
    Poly* p;
    uint32_t n, cap;
} Part;

static Poly* part_add(Part* part) {
    if (part->n == part->cap) {
        uint32_t cap = part->cap ? part->cap * 2 : 64;
        Poly* p = (Poly*)realloc(part->p, cap * sizeof(Poly));
        if (!p) return NULL;
        part->p = p;
        part->cap = cap;
    }
    memset(&part->p[part->n], 0, sizeof(Poly));
    return &part->p[part->n++];
}

typedef struct SkinPoly {
    uint8_t pal, uv[3][2], bone[3];
    double v[3][3];
} SkinPoly;

typedef struct Mesh {
    Part parts[64];
    uint32_t nparts;
    SkinPoly* skin;
    uint32_t nskin, capskin;
} Mesh;

static void mesh_free(Mesh* m) {
    for (uint32_t i = 0; i < 64; ++i) free(m->parts[i].p);
    free(m->skin);
}

/* Sections of an EX2 PAC: absent entries are 0xFFFFFFFF. */
static int ex2_section(const uint8_t* pac, uint32_t size, uint32_t index, uint32_t* start, uint32_t* end) {
    if (size < 4) return 0;
    const uint32_t n = rd32(pac) / 4;
    if (index >= n || 4 * n > size) return 0;
    const uint32_t o = rd32(pac + 4 * index);
    if (o == 0xFFFFFFFFu || o >= size) return 0;
    uint32_t e = size;
    for (uint32_t i = 0; i < n; ++i) {
        const uint32_t x = rd32(pac + 4 * i);
        if (x != 0xFFFFFFFFu && x > o && x < e) e = x;
    }
    *start = o;
    *end = e;
    return 1;
}

typedef struct Take {
    const uint8_t* uv;
    uint32_t uvlen, uvo;
} Take;

static int take_uv(Take* t, uint8_t uv[4][2], uint8_t* pal) {
    if (t->uvo + 12 > t->uvlen) return 0;
    const uint8_t* r = t->uv + t->uvo;
    uv[0][0] = r[0]; uv[0][1] = r[1];
    *pal = (uint8_t)(rd16(r + 2) & 0x3Fu);
    uv[1][0] = r[4]; uv[1][1] = r[5];
    uv[2][0] = r[8]; uv[2][1] = r[9];
    uv[3][0] = r[10]; uv[3][1] = r[11];
    t->uvo += 12;
    return 1;
}

static int decode_mesh(const uint8_t* pac, uint32_t pac_size, Mesh* m) {
    uint32_t s0, s1;
    if (!ex2_section(pac, pac_size, 4, &s0, &s1) || s1 - s0 < 12) return 0;
    const uint8_t* sec = pac + s0;
    const uint32_t len = s1 - s0, uv_base = rd32(sec);
    if (rd32(sec + 4) != len || uv_base > len) return 0;
    const uint32_t nparts = (rd32(sec + 8) - 8) / 4;
    if (nparts == 0 || nparts > 64 || 8 + 4 * nparts > len) return 0;
    uint32_t table[65];
    for (uint32_t i = 0; i < nparts; ++i) table[i] = rd32(sec + 8 + 4 * i);
    table[nparts] = uv_base;
    Take t = {sec + uv_base, len - uv_base, 0};
    m->nparts = nparts;
    static int16_t vs[256][6];
    for (uint32_t pi = 0; pi < nparts; ++pi) {
        if (table[pi] > table[pi + 1] || table[pi + 1] > len || table[pi + 1] - table[pi] < 4) return 0;
        const uint8_t* p = sec + table[pi];
        const uint32_t plen = table[pi + 1] - table[pi];
        int empty4 = 0;
        t.uvo = rd32(p);
        const int special = plen >= 8 && rd16(p + 6) != 0;
        if (pi == 1 && special) {
            /* drive units: not drawn, no UVs */
        } else if (pi == 0 && special) {
            uint32_t q = 4;
            for (;;) {
                if (q + 8 > plen) return 0;
                const uint32_t n = rd16(p + q), a = rd16(p + q + 2), n2 = rd16(p + q + 4), b = rd16(p + q + 6);
                if (n == 0) { q += 8; break; }
                if (!(n < 40 && n2 > 0 && n2 < 40) || a % EX2_BONE_STRIDE || b % EX2_BONE_STRIDE) return 0;
                q += 8;
                if (q + 12 * (n + n2) + 4 > plen) return 0;
                for (uint32_t k = 0; k < n + n2; ++k)
                    for (int c = 0; c < 6; ++c) vs[k][c] = rds16(p + q + 12 * k + 2 * c);
                q += 12 * (n + n2);
                const uint32_t cnt = rd16(p + q), code = rd16(p + q + 2);
                if (code != 0x34) return 0;
                q += 4;
                if (q + 8 * cnt > plen) return 0;
                for (uint32_t r = 0; r < cnt; ++r, q += 8) {
                    if (m->nskin == m->capskin) {
                        uint32_t cap = m->capskin ? m->capskin * 2 : 64;
                        SkinPoly* s = (SkinPoly*)realloc(m->skin, cap * sizeof(SkinPoly));
                        if (!s) return 0;
                        m->skin = s;
                        m->capskin = cap;
                    }
                    SkinPoly* sp = &m->skin[m->nskin];
                    Poly* pp = part_add(&m->parts[0]);
                    uint8_t uv[4][2];
                    if (!pp || !take_uv(&t, uv, &sp->pal)) return 0;
                    for (int k = 0; k < 3; ++k) {
                        const uint32_t idx = rd16(p + q + 2 * k);
                        if (idx % 12 || idx / 12 >= n + n2) return 0;
                        const uint32_t vi = idx / 12;
                        sp->bone[k] = (uint8_t)((vi < n ? a : b) / EX2_BONE_STRIDE);
                        for (int c = 0; c < 3; ++c) sp->v[k][c] = vs[vi][c];
                        sp->uv[k][0] = uv[k][0];
                        sp->uv[k][1] = uv[k][1];
                    }
                    m->nskin++;
                    pp->code = 0x34;
                    pp->n = 3;
                }
            }
            if (q != plen) return 0;
        } else if (plen == 4 || (plen == 8 && rd16(p + 4) == 0 && rd16(p + 6) == 0xFFFF)) {
            empty4 = plen == 4;
        } else {
            uint32_t nv = rd16(p + 4);
            if (rd16(p + 6) != 0 || nv > 256 || 8 + 12 * nv > plen) return 0;
            for (uint32_t k = 0; k < nv; ++k)
                for (int c = 0; c < 6; ++c) vs[k][c] = rds16(p + 8 + 12 * k + 2 * c);
            uint32_t q = 8 + 12 * nv;
            for (;;) {
                if (q + 4 > plen) return 0;
                const uint32_t cnt = rd16(p + q), code = rd16(p + q + 2);
                q += 4;
                if (code == 0xFFFF && cnt == 0) break;
                const int poly = code == 0x3400 || code == 0x3C00 || code == 0x2400 || code == 0x2C00;
                if (!poly && code < 0x2000) {                  /* new vertex block: overwrites the start */
                    if (cnt > 256 || q + 12 * cnt > plen) return 0;
                    for (uint32_t k = 0; k < cnt; ++k)
                        for (int c = 0; c < 6; ++c) vs[k][c] = rds16(p + q + 12 * k + 2 * c);
                    if (cnt > nv) nv = cnt;
                    q += 12 * cnt;
                    continue;
                }
                if (!poly) return 0;
                const int quad = code == 0x3C00 || code == 0x2C00;
                if (q + 8 * cnt > plen) return 0;
                for (uint32_t r = 0; r < cnt; ++r, q += 8) {
                    Poly* pp = part_add(&m->parts[pi]);
                    if (!pp || !take_uv(&t, pp->uv, &pp->pal)) return 0;
                    pp->code = (uint8_t)(code >> 8);
                    pp->n = (uint8_t)(quad ? 4 : 3);
                    for (int k = 0; k < pp->n; ++k) {
                        const uint32_t idx = rd16(p + q + 2 * k);
                        if (idx % 12 || idx / 12 >= nv) return 0;
                        for (int c = 0; c < 3; ++c) pp->v[k][c] = vs[idx / 12][c];
                    }
                }
            }
            if (q != plen) return 0;
        }
        const uint32_t nxt = pi + 1 < nparts ? rd32(sec + table[pi + 1]) : len - uv_base;
        if (empty4 && t.uvo < nxt) t.uvo = nxt;              /* code-built cloth: leftover UVs */
        if (t.uvo != nxt) return 0;
    }
    return 1;
}

/* ------------------------------------------------------------------ cloth built by the overlay (ex2_extra_cloth.py) */

#define EX2_OVL_LOAD     0x8002C000u
#define CLOTH_MAX_QUADS  32u
#define CLOTH_MAX_POINTS 32u

typedef struct ClothQuad {
    uint8_t uv[4][2], pal, target, bone[4];
    double v[4][3];
} ClothQuad;

/* Hayate's ponytail at rest (TAIL_REST in ex2_extra_cloth.py): angles x, y, z and position in the head bone. */
const Ex2Link ex2_links_hayate[EX2_LINKS_HAYATE] = {
    {3, {467, 4, -636, -47, -21, -7}}, {3, {166, 29, -562, -56, -32, 47}},
};
/* Kairi's hair down his back (HAIR_REST). */
const Ex2Link ex2_links_kairi[EX2_LINKS_KAIRI] = {
    {3, {471, 58, -740, -26, 1, -50}}, {3, {58, 74, -707, -63, -21, -2}},
    {3, {-32, -259, -1508, -65, -30, 61}}, {3, {26, -285, -1646, -45, -14, 120}},
};

static const uint8_t* ovl_ptr(const uint8_t* ovl, uint32_t size, uint32_t addr, uint32_t n) {
    const uint32_t o = addr - EX2_OVL_LOAD;
    return o < size && n <= size - o ? ovl + o : NULL;
}

/* GPU packet molds of a 4-byte part, from byte `skip` on: uv and palette of `count` textured quads, flat (0x2C) or with a color
 * per corner (0x3C). */
static int cloth_mold(const uint8_t* pac, uint32_t pac_size, uint32_t part, uint32_t code, uint32_t skip, ClothQuad* q,
                      uint32_t count) {
    const uint32_t words = code == 0x3Cu ? 12u : 9u, step = code == 0x3Cu ? 3u : 2u;
    uint32_t s0, s1;
    if (!ex2_section(pac, pac_size, 4, &s0, &s1) || s1 - s0 < 12) return 0;
    const uint8_t* sec = pac + s0;
    const uint32_t len = s1 - s0, uv_base = rd32(sec), nparts = (rd32(sec + 8) - 8) / 4;
    if (part >= nparts || nparts > 64 || 8 + 4 * nparts > len || uv_base > len) return 0;
    const uint32_t at = rd32(sec + 8 + 4 * part);
    if (at + 4 > len) return 0;
    uint32_t o = uv_base + rd32(sec + at) + skip;
    for (uint32_t i = 0; i < count; ++i) {
        if (o + 4 > len) return 0;
        const uint32_t nw = rd32(sec + o) >> 24;
        if (nw != words || o + 4 + 4 * words > len || (sec[o + 7] & 0xFCu) != code) return 0;
        for (int k = 0; k < 4; ++k) {
            const uint8_t* w = sec + o + 4 + 4 * (2 + step * (uint32_t)k);
            q[i].uv[k][0] = w[0];
            q[i].uv[k][1] = w[1];
            if (!k) q[i].pal = (uint8_t)(rd16(w + 2) & 0x3Fu);
        }
        o += 4 + 4 * words;
    }
    return 1;
}

static int cloth_quads(const uint8_t* ovl, uint32_t size, uint32_t addr, uint32_t count, uint32_t code, uint8_t target,
                       const uint8_t bone[], double pts[][3], uint32_t npts, ClothQuad* q) {
    const uint8_t* t = ovl_ptr(ovl, size, addr, 4 + 8 * count);
    if (!t || rd16(t) != count || rd16(t + 2) != code) return 0;
    for (uint32_t i = 0; i < count; ++i)
        for (int k = 0; k < 4; ++k) {
            const uint32_t p = rd16(t + 4 + 8 * i + 2 * k) / 8u;
            if (p >= npts) return 0;
            q[i].target = target;
            q[i].bone[k] = bone[p];
            memcpy(q[i].v[k], pts[p], sizeof(q[i].v[k]));
        }
    return 1;
}

/* Hayate: skirt (8 quads: upper edge on the pelvis, hem on the thigh of its side) and ponytail (12). 0 on failure. */
static uint32_t hayate_cloth(const uint8_t* pac, uint32_t pac_size, const uint8_t* ovl, uint32_t size,
                             const uint8_t* offs, ClothQuad* q) {
    static const uint32_t flap[4][2] = {{0x8002D894u, 4}, {0x8002D8B4u, 8}, {0x8002D8F4u, 4}, {0x8002D914u, 8}};
    static const uint32_t ring[3] = {0x8002D65Cu, 0x8002D954u, 0x8002D984u};
    double pts[CLOTH_MAX_POINTS][3];
    uint8_t bone[CLOTH_MAX_POINTS];
    uint32_t n = 0;
    for (uint32_t f = 0; f < 4; ++f) {
        const uint8_t* h = ovl_ptr(ovl, size, 0x8002D874u + 8 * f, 6);
        const uint8_t* p = ovl_ptr(ovl, size, flap[f][0], 8 * flap[f][1]);
        if (!h || !p) return 0;
        for (uint32_t i = 0; i < flap[f][1]; ++i, ++n) {
            for (int c = 0; c < 3; ++c) pts[n][c] = rds16(h + 2 * c) + rds16(p + 8 * i + 2 * c);
            bone[n] = 12;
            if (pts[n][0] > 60.0) {
                bone[n] = pts[n][2] > 0.0 ? 13 : 16;
                for (int c = 0; c < 3; ++c) pts[n][c] -= (double)((rds16(offs + 6 * bone[n] + 2 * c) * 15) >> 7);
            }
        }
    }
    if (!cloth_quads(ovl, size, 0x8002D618u, 8, 0x2C, 12, bone, pts, n, q)) return 0;
    n = 0;
    for (uint32_t r = 0; r < 3; ++r) {
        const uint8_t* p = ovl_ptr(ovl, size, ring[r], 48);
        if (!p) return 0;
        for (uint32_t i = 0; i < 6; ++i, ++n) {
            for (int c = 0; c < 3; ++c) pts[n][c] = rds16(p + 8 * i + 2 * c);
            bone[n] = r ? (uint8_t)(EX2_LINK_FIRST + r - 1) : 3;
        }
    }
    if (!cloth_quads(ovl, size, 0x8002D810u, 12, 0x2C, 3, bone, pts, n, q + 8)) return 0;
    return cloth_mold(pac, pac_size, 24, 0x2C, 0, q, 20) ? 20 : 0;
}

/* Kairi: the long hair, five rings of three points, the first on the head and each of the others at the end of a link. The EX2
 * draws only the two outer faces, from both sides; the alpha hides the faces that look away, so the side of the back is closed
 * with a third one, in the darkest column of the picture. Then the two loose ends of the sash, three pieces each, still on the
 * pelvis (numbers of 0x800347B4; BELT in ex2_extra_cloth.py), once for each side. 0 on failure. */
static uint32_t kairi_cloth(const uint8_t* pac, uint32_t pac_size, const uint8_t* ovl, uint32_t size, ClothQuad* q) {
    static const int8_t belt[2][8][3] = {
        {{10, 32, 13}, {10, 32, 3}, {39, 48, 16}, {40, 48, 6}, {72, 58, 20}, {73, 58, 10}, {107, 64, 23}, {108, 65, 13}},
        {{10, 32, -3}, {10, 32, -13}, {40, 48, -6}, {39, 48, -16}, {73, 58, -10}, {72, 58, -20}, {108, 65, -13}, {107, 64, -23}}};
    double pts[15][3];
    uint8_t bone[15];
    for (uint32_t i = 0; i < 15; ++i) {
        const uint8_t* p = ovl_ptr(ovl, size, i < 3 ? 0x8002DB9Cu + 8 * i : 0x8002DD94u + 8 * (i - 3), 6);
        if (!p) return 0;
        for (int c = 0; c < 3; ++c) pts[i][c] = rds16(p + 2 * c);
        bone[i] = i < 3 ? 3 : (uint8_t)(EX2_LINK_FIRST + i / 3 - 1);
    }
    if (!cloth_quads(ovl, size, 0x8002DC98u, 8, 0x3C, 3, bone, pts, 15, q) || !cloth_mold(pac, pac_size, 22, 0x3C, 0, q, 8)) return 0;
    for (uint32_t l = 0; l < 4; ++l) {
        ClothQuad* back = &q[8 + l];
        *back = q[0];
        for (uint32_t k = 0; k < 4; ++k) {
            const uint32_t p = 3 * l + 3 * (k / 2) + (k & 1 ? 1 : 2);
            back->bone[k] = bone[p];
            memcpy(back->v[k], pts[p], sizeof(back->v[k]));
            if (k & 1) back->uv[k][0] = (uint8_t)(back->uv[0][0] + 7);
        }
    }
    for (uint32_t i = 0; i < 12; ++i)           /* the picture goes to an empty corner of the page (MOVED in ex2_extra_cloth.py) */
        for (uint32_t k = 0; k < 4; ++k) {
            q[i].uv[k][0] = (uint8_t)(q[i].uv[k][0] - 240 + 212);
            q[i].uv[k][1] = (uint8_t)(q[i].uv[k][1] - 112 + 132);
        }
    ClothQuad mold[6];
    if (!cloth_mold(pac, pac_size, 22, 0x2C, 8u * 52u, mold, 6)) return 0;
    for (uint32_t i = 0; i < 12; ++i) {
        ClothQuad* piece = &q[12 + i];
        *piece = mold[i / 2];
        piece->target = 12;
        for (uint32_t k = 0; k < 4; ++k) {
            piece->bone[k] = 12;
            for (int c = 0; c < 3; ++c) piece->v[k][c] = belt[i / 6][2 * (i / 2 % 3) + (k ^ (i & 1u))][c];
        }
    }
    return 24;
}

/* ------------------------------------------------------------------ animation (stance pose) */

static int stance_pose(const uint8_t* pac, uint32_t size, uint32_t id, int rot[][3]) {
    uint32_t s0, s1;
    if (!ex2_section(pac, size, 3, &s0, &s1)) return 0;
    const uint32_t bank = s0, off = rd32(pac + bank + 4 * (id - 0x300u));
    if (off & 0x08000000u || bank + off + 16 > size) return 0;
    const uint8_t* rec = pac + bank + off;
    const int move = (int)(rd32(rec + 4) & 1u);
    const uint32_t ptr = rd32(rec + 8 + 4);
    if (ptr & 0x08000000u) return 0;
    uint32_t q = bank + (ptr & 0x0FFFFFFFu) + (move ? 6 : 0) + 6;
    if (q + 4 * A_ANIM_BONES > size) return 0;
    for (uint32_t i = 0; i < A_ANIM_BONES; ++i, q += 4) {
        const uint8_t h = pac[q], a = pac[q + 1], b = pac[q + 2], c = pac[q + 3];
        rot[i][0] = (((h >> 5) << 8) | a) << 1;
        rot[i][1] = ((((h >> 2) & 7) << 8) | b) << 1;
        rot[i][2] = (((h & 3) << 8) | c) << 2;
    }
    return 1;
}

/* ------------------------------------------------------------------ animation bank (ex2_anims.py) */

#define A_TERM_STOP 0x08000000u
#define A_INDEX_END 0x08000000u
#define A_MAX_ANIMS 0x100u
#define A_MAX_FRAMES 1024u

/* Slot id asked by the slot's code -> EX2 animation doing the same action.
 * Same order as MAPPINGS in ex2_anims.py (the order decides the bytes). */
static const uint16_t k_map_sagat_ryu[][2] = {
    {0x32D, 0x301}, {0x32C, 0x300},
    {0x104, 0x302}, {0x105, 0x303}, {0x106, 0x304}, {0x107, 0x305},
    {0x200, 0x30B}, {0x319, 0x30C}, {0x31A, 0x30D},
    {0x201, 0x30E}, {0x31B, 0x30F}, {0x31C, 0x310},
    {0x207, 0x206}, {0x31E, 0x311},
    {0x20B, 0x312}, {0x315, 0x313}, {0x316, 0x314}, {0x20E, 0x315}, {0x317, 0x316},
    {0x31F, 0x323}, {0x320, 0x324},
    {0x322, 0x325}, {0x323, 0x328},
    {0x324, 0x306},                 /* victory */
    {0x327, 0x307}, {0x328, 0x307}, /* victory: the Sagat one is a loop; 0x328 is an alias of 0x327 */
};

/* EX2 animations the game restarts in the middle (SPLITS in ex2_anims.py): {canonical EX2 animation, restart
 * frame}, ascending. The record served keeps the frames before it and jumps to a new extra id (after every other
 * extra) that holds the rest with the original terminator. */
static const uint16_t k_split_sagat_ryu[][2] = {
    {0x307, 0x73},
};

/* EX2 animations (0x326, 0x327, 0x329, 0x32A) and hit records (0, 1, 2, 0x11) the Sagat throws cite by number
 * (sagat_throw_recipe.py): the pair's throw data in Ex2Pac. */
static const uint16_t k_throw_anims_sagat[4] = {0x326, 0x327, 0x329, 0x32A};
static const uint8_t k_throw_recs_sagat[4] = {0, 1, 2, 0x11};

/* EXTRA_ALIASES in ex2_anims.py: EX2 ids that get a new extra id (after the splits) repeating the animation record of
 * their owner; the hit entry is the EX2's own for that id and what only those entries need goes after everything else.
 * The last four (EXTRA_ALIASES_LAST: 0x32E, 0x330, 0x331 and 0x33A, rule 10 of ex2_hits.py) go after the Tiger Cannon
 * record too. */
static const uint16_t k_extra_sagat_ryu[] = {0x31E, 0x31F, 0x339, 0x32E, 0x330, 0x331, 0x33A};

/* What the Sagat special moves cite by number (sagat_special_recipe.py): the ids served for the EX2 animations 0x317
 * (Tiger Shot), 0x31A (Ground), 0x31D (Blow), 0x320 (Crush) and 0x338 (Fake), then the three extra ids; and the slots
 * the EX2 hit records of the Blow variants were copied to. */
static const uint16_t k_special_anims_sagat[5] = {0x317, 0x31A, 0x31D, 0x320, 0x338};
static const uint8_t k_special_recs_sagat[EX2_SPECIAL_RECS] = {0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x52, 0x53, 0x54};

/* What the Sagat Guard Break, Tiger Cannon, Tiger Raid and Tiger Cyclone cite by number (sagat_super_recipe.py): the
 * EX2 animations 0x30A (Guard Break), 0x32D, 0x32E, 0x32F, 0x330, 0x331 and 0x33A (the ones in EXTRA_ALIASES get their
 * extra id), 0x332 and 0x336 (the Tiger Storm: the three kicks and the final pose) and the hit record 9 (the Cannon ball,
 * ex2_hits.CANNON_RECORDS). */
static const uint16_t k_super_anims_sagat[EX2_SUPER_ANIMS] = {0x30A, 0x32D, 0x32E, 0x32F, 0x330, 0x331, 0x33A, 0x332, 0x336};
static const uint8_t k_super_recs_sagat[EX2_SUPER_RECS] = {9};

/* The EX2 hit record the Sagat Tiger Storm keeps the ball in his hand with (ex2_hits.HOLD_RECORDS, rule 13): the final ball of
 * the EX2 uses it while it holds the opponent. Two consecutive free slots after everything else, the same record in both. */
static const uint8_t k_hold_recs_sagat[EX2_HOLD_RECS] = {0x0B};

/* Hayate on Hokuto's cell: she asks for ids of her own where he uses common animations (a copy each, see `common`). */
static const uint16_t k_map_hayate_hokuto[][2] = {
    {0x335, 0x30A}, {0x334, 0x309},
    {0x332, 0x104}, {0x333, 0x105},
    {0x31B, 0x200}, {0x31C, 0x300}, {0x31D, 0x301},
    {0x31F, 0x201}, {0x320, 0x202}, {0x321, 0x203},
    {0x323, 0x207}, {0x324, 0x209}, {0x325, 0x20A},
    {0x326, 0x303}, {0x20E, 0x304}, {0x327, 0x305},
    {0x32E, 0x322}, {0x32F, 0x323},
    {0x336, 0x32A}, {0x337, 0x32B}, {0x338, 0x328},
    /* common normals: his routine asks for the common ids, which get his hit entries */
    {0x200, 0x200}, {0x201, 0x201}, {0x202, 0x202}, {0x203, 0x203}, {0x204, 0x204}, {0x205, 0x205}, {0x207, 0x207},
    {0x208, 0x208}, {0x209, 0x209}, {0x20A, 0x20A}, {0x20B, 0x20B}, {0x20C, 0x20C}, {0x20D, 0x20D},
};
static const uint16_t k_extra_hayate_hokuto[] = {
    0x305, 0x30C, 0x30D, 0x30F, 0x310, 0x313, 0x314, 0x31A, 0x31B, 0x31D, 0x31E, 0x331, 0x332, 0x334,
    0x338, 0x339, 0x33A, 0x33B, 0x33C, 0x33D, 0x33E, 0x33F, 0x340,
};

/* Blanka on C. Jack's cell (MAPPINGS and EXTRA_ALIASES in ex2_anims.py). */
static const uint16_t k_map_blanka_cjack[][2] = {
    {0x100, 0x301},                                             /* stance */
    {0x104, 0x302}, {0x105, 0x303}, {0x106, 0x304}, {0x107, 0x305},
    {0x200, 0x309}, {0x300, 0x30A}, {0x301, 0x30B},
    {0x201, 0x30C}, {0x302, 0x30D}, {0x303, 0x30E},
    {0x204, 0x30F}, {0x205, 0x310}, {0x207, 0x311},
    {0x208, 0x312}, {0x209, 0x313}, {0x305, 0x314},
    {0x20B, 0x315}, {0x306, 0x316}, {0x20D, 0x317}, {0x307, 0x318}, {0x20E, 0x319}, {0x308, 0x31A},
    {0x33F, 0x35D}, {0x340, 0x35E}, {0x342, 0x360}, {0x343, 0x361},   /* throw */
    {0x34E, 0x367}, {0x34F, 0x367}, {0x350, 0x368},             /* victory */
    {0x351, 0x367}, {0x352, 0x367},
    {0x346, 0x364},                                             /* end of the other throw */
    {0x11F, 0x306}, {0x120, 0x307}, {0x121, 0x308},             /* pulled along when they are too far apart: on all fours */
};
static const uint16_t k_extra_blanka_cjack[] = {
    0x31F, 0x320, 0x322, 0x323, 0x333, 0x334, 0x335, 0x336, 0x337, 0x338, 0x33C, 0x33D, 0x33E, 0x33F,
    0x340, 0x341, 0x342, 0x343, 0x344, 0x349, 0x34B, 0x34C, 0x34F, 0x354, 0x358, 0x35B, 0x36B, 0x36C,
};

/* Kairi on his own cell: the same fighter in both games, so each id shows the EX2 animation of the same number. */
#define K2(i) {(i), (i)}, {(i) + 1, (i) + 1}, {(i) + 2, (i) + 2}, {(i) + 3, (i) + 3}
static const uint16_t k_map_kairi_kairi[][2] = {
    K2(0x300), K2(0x304), K2(0x308), K2(0x30C), K2(0x310), K2(0x314), K2(0x318), K2(0x31C), K2(0x320), K2(0x324), K2(0x328),
    K2(0x32C), {0x330, 0x330}, {0x331, 0x331}, {0x332, 0x332},
};
#undef K2
static const uint16_t k_extra_kairi_kairi[] = {0x334, 0x338, 0x33C, 0x33D};
/* Kairi: the aura of the level 3 (records 6 and 7, 32 hits) takes 114 of 200 instead of 171: no level 3 goes over 65%. */
static const uint8_t k_levels_kairi[][2] = {{6, 1}, {7, 0}};

static const struct {
    uint32_t ex2, slot;
    const uint16_t (*pairs)[2];
    uint32_t n;
    const uint16_t (*splits)[2];
    uint32_t nsplits;
    const uint16_t* throw_anims;
    const uint8_t* throw_recs;
    const uint16_t* extras;
    uint32_t nextras;
    uint32_t nextras_last;              /* how many of the last extras are EXTRA_ALIASES_LAST (rule 10) */
    const uint16_t* special_anims;      /* 5 EX2 ids; the extras follow in Ex2Pac.special_anim */
    const uint8_t* special_recs;        /* EX2_SPECIAL_RECS EX2 record indices */
    const uint16_t* super_anims;        /* EX2_SUPER_ANIMS EX2 ids (Guard Break, Raid, Cyclone) */
    const uint8_t* super_recs;          /* EX2_SUPER_RECS EX2 record indices (Cannon balls), allocated last */
    const uint8_t* hold_recs;           /* EX2_HOLD_RECS EX2 record indices (Tiger Storm hold), a free pair each, after everything */
    /* The pointers above are NULL for a pair whose moves cite nothing that way. Per pair (ex2_to_alpha.py): */
    uint32_t stance;                    /* EX2 id of the fighter's stance (STANCES) */
    int ball;                           /* the EX2 ball replaces the slot's fireball frames (BALL_PAIRS) */
    int common;                         /* slot ids >= 0x300 mapped to common animations get a copy (COMMON_PAIRS) */
    uint32_t packet_extra;              /* PACKET_EXTRA */
    int own_hits;                       /* no move of the slot is used: build_own_hits */
    const uint8_t (*levels)[2];         /* {record, damage level} other than the EX2's (OWN_LEVELS), with own_hits */
    uint32_t nlevels;
} k_mappings[] = {
    {0x16, 0x0C, k_map_sagat_ryu, sizeof(k_map_sagat_ryu) / sizeof(k_map_sagat_ryu[0]), k_split_sagat_ryu,
     sizeof(k_split_sagat_ryu) / sizeof(k_split_sagat_ryu[0]), k_throw_anims_sagat, k_throw_recs_sagat,
     k_extra_sagat_ryu, sizeof(k_extra_sagat_ryu) / sizeof(k_extra_sagat_ryu[0]), 4, k_special_anims_sagat,
     k_special_recs_sagat, k_super_anims_sagat, k_super_recs_sagat, k_hold_recs_sagat, 0x300, 1, 0, 0, 0, NULL, 0},
    {0x1E, 0x01, k_map_hayate_hokuto, sizeof(k_map_hayate_hokuto) / sizeof(k_map_hayate_hokuto[0]), NULL, 0, NULL, NULL,
     k_extra_hayate_hokuto, sizeof(k_extra_hayate_hokuto) / sizeof(k_extra_hayate_hokuto[0]), 0, NULL, NULL, NULL, NULL,
     NULL, 0x30A, 0, 1, 0x2000, 1, NULL, 0},
    {0x10, 0x08, k_map_blanka_cjack, sizeof(k_map_blanka_cjack) / sizeof(k_map_blanka_cjack[0]), NULL, 0, NULL, NULL,
     k_extra_blanka_cjack, sizeof(k_extra_blanka_cjack) / sizeof(k_extra_blanka_cjack[0]), 0, NULL, NULL, NULL, NULL,
     NULL, 0x301, 0, 0, 0x400, 1, NULL, 0},
    {0x00, 0x00, k_map_kairi_kairi, sizeof(k_map_kairi_kairi) / sizeof(k_map_kairi_kairi[0]), NULL, 0, NULL, NULL,
     k_extra_kairi_kairi, sizeof(k_extra_kairi_kairi) / sizeof(k_extra_kairi_kairi[0]), 0, NULL, NULL, NULL, NULL,
     NULL, 0x300, 0, 0, 0, 1, k_levels_kairi, sizeof(k_levels_kairi) / sizeof(k_levels_kairi[0])},
};

typedef struct PoseSet {
    Buf bytes;
    uint32_t* off;          /* n + 1 */
    uint32_t n, cap;
    uint32_t* hash;         /* open addressing: index + 1, 0 = empty */
    uint32_t hcap;
} PoseSet;

static uint32_t pose_hash(const uint8_t* p, uint32_t n) {
    uint32_t h = 2166136261u;
    for (uint32_t i = 0; i < n; ++i) h = (h ^ p[i]) * 16777619u;
    return h;
}

/* Token of the pose (added when new); 0 on failure. */
static uint32_t pose_token(PoseSet* s, const uint8_t* p, uint32_t n) {
    if (!s->hcap) {
        s->hcap = 1u << 14;
        s->hash = (uint32_t*)calloc(s->hcap, sizeof(uint32_t));
        s->off = (uint32_t*)malloc(sizeof(uint32_t) * 1024);
        s->cap = 1023;
        if (!s->hash || !s->off) return 0;
        s->off[0] = 0;
    }
    uint32_t h = pose_hash(p, n) & (s->hcap - 1);
    while (s->hash[h]) {
        const uint32_t i = s->hash[h] - 1, len = s->off[i + 1] - s->off[i];
        if (len == n && memcmp(s->bytes.p + s->off[i], p, n) == 0) return EX2_POSE_TOKEN | i;
        h = (h + 1) & (s->hcap - 1);
    }
    if (s->n >= 0x10000u || s->n + 1 >= s->hcap / 2) return 0;
    if (s->n + 1 > s->cap) {
        uint32_t* o = (uint32_t*)realloc(s->off, sizeof(uint32_t) * (2 * s->cap + 2));
        if (!o) return 0;
        s->off = o;
        s->cap = 2 * s->cap + 1;
    }
    buf_put(&s->bytes, p, n);
    if (s->bytes.fail) return 0;
    s->hash[h] = s->n + 1;
    s->off[s->n + 1] = s->bytes.n;
    return EX2_POSE_TOKEN | s->n++;
}

typedef struct AnimFrame {
    uint16_t dur;
    uint8_t hands;
    uint8_t pose[88];
    uint8_t len;
} AnimFrame;

/* One record: header, frames with pose tokens, terminator (and jump id). */
static int put_record(Buf* b, PoseSet* s, const uint8_t hdr[8], const AnimFrame* f, uint32_t n,
                      uint32_t end, uint32_t target) {
    buf_put(b, hdr, 8);
    for (uint32_t k = 0; k < n; ++k) {
        const uint32_t t = pose_token(s, f[k].pose, f[k].len);
        if (!t) return 0;
        buf_u16(b, f[k].dur);
        uint8_t x[2] = {f[k].hands, 0};
        buf_put(b, x, 2);
        buf_u32(b, t);
    }
    buf_u32(b, 0);
    buf_u32(b, A_TERM_STOP | end);
    if (end == 2) { buf_u32(b, 0); buf_u32(b, target); }
    return !b->fail;
}

static int put_s(uint8_t* o, int first, int v) {
    if (first) {
        if (v < -32768 || v > 32767) return 0;
        o[0] = (uint8_t)((uint32_t)v >> 8); o[1] = (uint8_t)v;
    } else {
        if (v < -128 || v > 127) return 0;
        o[0] = (uint8_t)v;
    }
    return 1;
}

/* EX2 animation -> alpha frames (absolute bones, same precision).
 * Returns the frame count, 0 on a malformed record. */
static uint32_t ex2_anim_frames(const uint8_t* d, uint32_t size, uint32_t bank, int64_t off, AnimFrame* out,
                                uint32_t* end, uint32_t* target) {
    const int64_t rec = (int64_t)bank + off;
    if (rec < 0 || rec + 8 > size) return 0;
    const uint32_t flags = rd32(d + rec + 4);
    const int move = (int)(flags & 1u);
    int state[A_ANIM_BONES * 3];
    memset(state, 0, sizeof(state));
    uint32_t n = 0, p = (uint32_t)rec + 8;
    for (;;) {
        if (p + 8 > size) return 0;
        const uint8_t dur = d[p], hands = d[p + 1], m2 = d[p + 2], m3 = d[p + 3];
        const uint32_t ptr = rd32(d + p + 4);
        if (ptr & 0x08000000u) {
            *end = ptr & 3u;
            if (*end == 3) return 0;
            *target = *end == 2 && p + 16 <= size ? rd32(d + p + 12) : 0;
            return n;
        }
        if (n >= A_MAX_FRAMES) return 0;
        const uint32_t mask = (uint32_t)m3 << 24 | (uint32_t)m2 << 16 | ptr >> 16;
        const int first = n == 0;
        uint32_t q = bank + (ptr & 0x0FFFFFFFu);
        if (q < bank || q + 12 > size) return 0;
        int tri[2][3] = {{0, 0, 0}, {0, 0, 0}};
        for (int t = move ? 0 : 1; t < 2; ++t)
            for (int c = 0; c < 3; ++c) {
                if (first) { tri[t][c] = (int16_t)(d[q] << 8 | d[q + 1]); q += 2; }
                else { tri[t][c] = (int8_t)d[q]; q += 1; }
            }
        for (uint32_t i = 0; i < A_ANIM_BONES; ++i) {
            if (q + 4 > size) return 0;
            if (((mask >> (31 - i)) & 1u) && !first) {
                if (d[q] & 0x80) {
                    const uint32_t v = (uint32_t)d[q] << 8 | d[q + 1];
                    q += 2;
                    state[3 * i] = (state[3 * i] + (int)((v >> 10) & 31) * 2 - 32) & 0xFFF;
                    state[3 * i + 1] = (state[3 * i + 1] + (int)((v >> 5) & 31) * 2 - 32) & 0xFFF;
                    state[3 * i + 2] = (state[3 * i + 2] + (int)(v & 31) * 4 - 64) & 0xFFF;
                } else {
                    q += 1;
                }
            } else {
                const uint8_t h = d[q], a = d[q + 1], b = d[q + 2], c = d[q + 3];
                state[3 * i] = (((h >> 5) << 8) | a) << 1;
                state[3 * i + 1] = ((((h >> 2) & 7) << 8) | b) << 1;
                state[3 * i + 2] = (((h & 3) << 8) | c) << 2;
                q += 4;
            }
        }
        AnimFrame* f = &out[n];
        f->dur = dur;
        f->hands = hands;
        uint8_t* o = f->pose;
        const int w = first ? 2 : 1;
        for (int t = move ? 0 : 1; t < 2; ++t)
            for (int c = 0; c < 3; ++c, o += w)
                if (!put_s(o, first, tri[t][c])) return 0;
        for (uint32_t i = 0; i < A_ANIM_BONES; ++i, o += 4) {
            const int x = state[3 * i] >> 1, y = state[3 * i + 1] >> 1, z = state[3 * i + 2] >> 2;
            o[0] = (uint8_t)((x >> 8) << 5 | (y >> 8) << 2 | z >> 8);
            o[1] = (uint8_t)x; o[2] = (uint8_t)y; o[3] = (uint8_t)z;
        }
        f->len = (uint8_t)(o - f->pose);
        ++n;
        p += 8;
    }
}

/* Slot animation (alpha) at `off`: frames copied as they are. */
static uint32_t slot_anim_frames(const uint8_t* d, uint32_t size, uint32_t bank, uint32_t off, AnimFrame* out,
                                 uint32_t* end, uint32_t* target) {
    const uint32_t rec = bank + off;
    if (rec + 8 > size) return 0;
    const int move = (int)(rd32(d + rec + 4) & 1u);
    uint32_t n = 0, p = rec + 8;
    for (;;) {
        if (p + 8 > size) return 0;
        const uint32_t ptr = rd32(d + p + 4);
        if (ptr >= A_TERM_STOP && ptr <= A_TERM_STOP + 2) {
            *end = ptr - A_TERM_STOP;
            *target = *end == 2 && p + 16 <= size ? rd32(d + p + 12) : 0;
            return n;
        }
        if (n >= A_MAX_FRAMES) return 0;
        const uint32_t len = (n == 0 ? (move ? 12u : 6u) : (move ? 6u : 3u)) + 76u;
        if (bank + ptr + len > size) return 0;
        out[n].dur = rd16(d + p);
        out[n].hands = d[p + 2];
        memcpy(out[n].pose, d + bank + ptr, len);
        out[n].len = (uint8_t)len;
        ++n;
        p += 8;
    }
}

/* First id of the common banks (0x000..0x2FF, EX2 PL2/BAS.PAC) with the same record as `id`; 0 when out of range (the
 * mapped ids are never 0). */
static uint32_t common_canon(const uint8_t* d, uint32_t size, uint32_t id) {
    if (id >= 0x300 || size < 12) return 0;
    const uint32_t bank = rd32(d + 4 * (id >> 8)), n = id & 0xFFu;
    if (bank + 4 * n + 4 > size) return 0;
    const uint32_t off = rd32(d + bank + 4 * n);
    for (uint32_t i = 0; i <= n; ++i) {
        const uint32_t o = rd32(d + bank + 4 * i);
        if ((o & 0x08000000u) && o < 0x10000000u) return 0;       /* past the end of the index */
        if (o == off) return (id & 0x300u) | i;
    }
    return 0;
}

/* A jump to a common animation: the slot id that holds its copy, or the same id (both games share the common banks). */
static uint32_t copied_id(const uint8_t* d, uint32_t size, uint32_t id, const uint16_t* src, const uint16_t* to, uint32_t n) {
    const uint32_t c = common_canon(d, size, id);
    for (uint32_t k = 0; k < n; ++k)
        if (src[k] == c) return to[k];
    return id;
}

/* Section 0 of the new PAC (index, records, frames, pose stage) plus the
 * pose set and the redirects. See ex2_anims.build_bank. */
static int build_bank(const uint8_t* slot_pac, uint32_t slot_size, uint32_t slot_bank,
                      const uint8_t* ex2, uint32_t ex2_size, uint32_t ex2_bank,
                      const uint16_t (*map)[2], uint32_t nmap, const uint16_t (*splits)[2], uint32_t nsplits,
                      const uint16_t* throw_anims, const uint16_t* extras, uint32_t nextras,
                      const uint16_t* special_anims, const uint16_t* super_anims,
                      const uint8_t* common, uint32_t common_size, Buf* sec0,
                      PoseSet* poses, Ex2Pac* out, uint16_t src_of[0x400], uint16_t late_id[EX2_EXTRA_IDS],
                      uint32_t* nlate) {
    uint32_t slot_off[A_MAX_ANIMS], ex2_off[A_MAX_ANIMS], nslot = 0, nex2 = 0;
    int16_t slot_same[A_MAX_ANIMS], ex2_canon[A_MAX_ANIMS];
    for (;; ++nslot) {
        if (nslot >= A_MAX_ANIMS || slot_bank + 4 * nslot + 4 > slot_size) return 0;
        const uint32_t o = rd32(slot_pac + slot_bank + 4 * nslot);
        if (o == A_INDEX_END) break;
        slot_off[nslot] = o;
        slot_same[nslot] = -1;
        for (uint32_t j = 0; j < nslot; ++j)
            if (slot_off[j] == o && slot_same[j] < 0) { slot_same[nslot] = (int16_t)j; break; }
    }
    for (;; ++nex2) {
        if (nex2 >= A_MAX_ANIMS || ex2_bank + 4 * nex2 + 4 > ex2_size) return 0;
        const uint32_t o = rd32(ex2 + ex2_bank + 4 * nex2);
        if ((o & 0x08000000u) && o < 0x10000000u) break;
        ex2_off[nex2] = o;
        ex2_canon[nex2] = (int16_t)nex2;
        for (uint32_t j = 0; j < nex2; ++j)
            if (ex2_off[j] == o) { ex2_canon[nex2] = ex2_canon[j]; break; }
    }
    if (!nslot || !nex2) return 0;
    for (uint32_t k = 0; k < nmap; ++k)
        if (map[k][1] >= 0x300 && map[k][1] - 0x300u >= nex2) return 0;

    /* bank 3 id served for each canonical EX2 animation */
    uint16_t served[A_MAX_ANIMS], asked[A_MAX_ANIMS];
    /* forward[id - 0x300]: slot ids with no record of their own that repeat another id's record: aliases (a second
     * slot id mapped to an EX2 animation already served) and the extra id kept for an animation with aliases */
    uint16_t forward[A_MAX_ANIMS];
    uint8_t aliased[A_MAX_ANIMS], reserved[A_MAX_ANIMS];
    memset(served, 0, sizeof(served));
    memset(asked, 0, sizeof(asked));
    memset(forward, 0, sizeof(forward));
    memset(aliased, 0, sizeof(aliased));
    memset(reserved, 0, sizeof(reserved));
    uint16_t copy_src[32], copy_id[32];          /* common animations with a record of their own: canonical id, slot id */
    uint32_t ncopy = 0;
    for (uint32_t k = 0; k < nmap; ++k) {
        if (map[k][1] < 0x300) {
            if (!common || map[k][0] < 0x300) continue;
            const uint32_t c = common_canon(common, common_size, map[k][1]);
            uint32_t j = 0;
            while (j < ncopy && copy_src[j] != c) ++j;
            if (!c || map[k][0] - 0x300u >= nslot || ncopy >= 32) return 0;
            if (j < ncopy) { forward[map[k][0] - 0x300u] = copy_id[j]; continue; }
            copy_src[ncopy] = (uint16_t)c;
            copy_id[ncopy++] = map[k][0];
            continue;
        }
        const uint32_t c = (uint32_t)ex2_canon[map[k][1] - 0x300];
        if (map[k][0] >= 0x300) {
            if (!served[c]) served[c] = map[k][0];
            else if (map[k][0] - 0x300u < A_MAX_ANIMS) { forward[map[k][0] - 0x300u] = served[c]; aliased[c] = 1; }
        }
        if (!asked[c]) asked[c] = map[k][0];
    }
    const uint32_t first_extra = 0x300 + nslot;
    uint32_t extra = first_extra;
    for (uint32_t i = 0; i < nex2; ++i) {
        const uint32_t c = (uint32_t)ex2_canon[i];
        if (!served[c]) served[c] = (uint16_t)extra++;
        else if (aliased[c] && !reserved[c]) {   /* keeps the extra ids the other animations already had */
            reserved[c] = 1;
            if (extra - 0x300u < A_MAX_ANIMS) forward[extra - 0x300u] = served[c];
            ++extra;
        }
    }
    uint16_t split_id[A_MAX_ANIMS], split_at[A_MAX_ANIMS];   /* by canonical EX2 animation; 0 = not split */
    memset(split_id, 0, sizeof(split_id));
    memset(split_at, 0, sizeof(split_at));
    for (uint32_t k = 0; k < nsplits; ++k) {     /* new ids after ALL the extras: nothing already served moves */
        const uint32_t c = splits[k][0] - 0x300u;
        if (splits[k][0] < 0x300 || c >= nex2 || ex2_canon[c] != (int16_t)c || !served[c] || !splits[k][1] ||
            split_id[c] || (k && splits[k][0] <= splits[k - 1][0]))
            return 0;
        split_id[c] = (uint16_t)extra++;
        split_at[c] = splits[k][1];
    }
    uint16_t extra_src[EX2_EXTRA_IDS];            /* new ids after the splits that repeat their owner's record */
    *nlate = 0;
    if (nextras > EX2_EXTRA_IDS) return 0;
    for (uint32_t k = 0; k < nextras; ++k) {
        const uint32_t e = extras[k];
        if (e < 0x300 || e - 0x300u >= nex2 || !served[ex2_canon[e - 0x300u]]) return 0;
        extra_src[k] = (uint16_t)e;
        late_id[k] = (uint16_t)extra++;
        ++*nlate;
    }
    if (extra > 0x3FF || extra - 0x300 > A_MAX_ANIMS) return 0;
    for (uint32_t k = 0; k < *nlate; ++k) forward[late_id[k] - 0x300u] = served[ex2_canon[extra_src[k] - 0x300u]];
    for (uint32_t k = 0; throw_anims && k < 4; ++k) {   /* animations the throw code cites (ex2_anims.served) */
        if (throw_anims[k] - 0x300u >= nex2) return 0;
        out->throw_anim[k] = served[ex2_canon[throw_anims[k] - 0x300u]];
    }
    out->nredir = 0;
    for (uint32_t k = 0; k < nmap; ++k) {
        uint32_t to;
        if (map[k][0] < 0x300) to = map[k][1] >= 0x300 ? served[ex2_canon[map[k][1] - 0x300]] : map[k][1];
        else if (map[k][1] < 0x300 && !common) to = map[k][1];
        else continue;
        if (out->nredir >= 32) return 0;
        out->redir_from[out->nredir] = map[k][0];
        out->redir_to[out->nredir++] = (uint16_t)to;
    }

    /* hit data (ex2_hits.py, sagat_sources): slot ids that show an EX2 animation take that animation's entry
     * (full EX2 id); the extra ids take the entry of their canonical animation */
    memset(src_of, 0, 0x400 * sizeof(uint16_t));
    for (uint32_t k = 0; k < nmap; ++k) {
        if (map[k][1] < 0x300) {             /* slot id showing a common animation: the EX2 entry of that animation,
                                              * when it has one (build_hits falls back to the slot's otherwise) */
            if (map[k][0] < 0x300 || common) src_of[map[k][0]] = map[k][1];
            continue;
        }
        src_of[map[k][0]] = map[k][1];       /* owner or alias: the entry of the EX2 animation */
    }
    for (uint32_t i = 0; i < nex2; ++i)
        if (ex2_canon[i] == (int16_t)i && served[i] >= first_extra) src_of[served[i]] = (uint16_t)(0x300 + i);
    for (uint32_t k = 0; k < *nlate; ++k) src_of[late_id[k]] = extra_src[k];       /* their own EX2 entries */
    for (uint32_t i = 0; i < 0x100; ++i) out->ex2_of[i] = src_of[0x300 + i];
    for (uint32_t k = 0; special_anims && k < 5; ++k) {   /* animations the special moves cite (ex2_anims.served) */
        if (special_anims[k] - 0x300u >= nex2) return 0;
        out->special_anim[k] = served[ex2_canon[special_anims[k] - 0x300u]];
    }
    for (uint32_t k = 0; special_anims && k < *nlate && k < 3; ++k) out->special_anim[5 + k] = late_id[k];
    for (uint32_t k = 0; super_anims && k < EX2_SUPER_ANIMS; ++k) {   /* animations the supers cite (ex2_anims.served or the extra id) */
        const uint32_t e = super_anims[k];
        if (e - 0x300u >= nex2) return 0;
        uint16_t id = served[ex2_canon[e - 0x300u]];
        for (uint32_t j = 0; j < *nlate; ++j)
            if (extra_src[j] == e) id = late_id[j];
        out->super_anim[k] = id;
    }

    /* records: EX2 ones by canonical id, then the slot's own that stay */
    const uint32_t nids = extra - 0x300;
    Buf rec[A_MAX_ANIMS];
    uint8_t have[A_MAX_ANIMS];
    memset(rec, 0, sizeof(rec));
    memset(have, 0, sizeof(have));
    AnimFrame* fr = (AnimFrame*)malloc(sizeof(AnimFrame) * A_MAX_FRAMES);
    int ok = fr != NULL;
    for (uint32_t c = 0; ok && c < nex2; ++c) {
        if (ex2_canon[c] != (int16_t)c) continue;
        uint32_t end = 0, target = 0;
        const uint32_t n = ex2_anim_frames(ex2, ex2_size, ex2_bank, (int64_t)(int32_t)ex2_off[c], fr, &end, &target);
        const int64_t r = (int64_t)ex2_bank + (int32_t)ex2_off[c];
        if (!n) { ok = 0; break; }
        if (end == 2) {
            if (target >= 0x300 && target - 0x300 >= nex2) { ok = 0; break; }
            if (target < 0x300) {         /* without the common bank, the same id (both games share the common banks) */
                if (common) target = copied_id(common, common_size, target, copy_src, copy_id, ncopy);
            } else {
                const uint32_t t = (uint32_t)ex2_canon[target - 0x300];
                target = asked[t] ? asked[t] : served[t];
            }
        }
        const uint32_t s = served[c] - 0x300;
        if (s >= nids) { ok = 0; break; }
        if (split_id[c]) {
            const uint32_t k = split_at[c], tail = split_id[c] - 0x300u;
            if (rd16(ex2 + r) != n - 1 || k >= n || tail >= nids) { ok = 0; break; }
            /* frame k becomes the first of the new record: its position (root and position, when the animation
             * moves) is the sum of frames 0..k, in s16, and the bones are already absolute */
            const int move = (int)(rd32(ex2 + r + 4) & 1u);
            const uint32_t nv = move ? 6u : 3u;
            int sum[6] = {0, 0, 0, 0, 0, 0};
            for (uint32_t j = 0; j <= k; ++j)
                for (uint32_t v = 0; v < nv; ++v)
                    sum[v] += j ? (int)(int8_t)fr[j].pose[v] : (int)(int16_t)(fr[j].pose[2 * v] << 8 | fr[j].pose[2 * v + 1]);
            uint8_t first_pose[88];
            for (uint32_t v = 0; v < nv; ++v) {
                if (sum[v] < -32768 || sum[v] > 32767) { ok = 0; break; }
                first_pose[2 * v] = (uint8_t)((uint32_t)sum[v] >> 8);
                first_pose[2 * v + 1] = (uint8_t)sum[v];
            }
            if (!ok) break;
            memcpy(first_pose + 2 * nv, fr[k].pose + nv, 76);
            fr[k].len = (uint8_t)(2 * nv + 76);
            memcpy(fr[k].pose, first_pose, fr[k].len);
            uint8_t head[8], rest[8];
            memcpy(head, ex2 + r, 8);
            memcpy(rest, ex2 + r, 8);
            head[0] = (uint8_t)(k - 1); head[1] = (uint8_t)((k - 1) >> 8);
            rest[0] = (uint8_t)(n - k - 1); rest[1] = (uint8_t)((n - k - 1) >> 8);
            ok = put_record(&rec[s], poses, head, fr, k, 2, split_id[c]) &&
                 put_record(&rec[tail], poses, rest, fr + k, n - k, end, target);
            have[s] = 1;
            have[tail] = 1;
        } else {
            ok = put_record(&rec[s], poses, ex2 + r, fr, n, end, target);
            have[s] = 1;
        }
    }
    for (uint32_t k = 0; ok && k < ncopy; ++k) {      /* common animations, copied to the slot id that asks for them */
        const uint32_t cb = rd32(common + 4 * (copy_src[k] >> 8));
        const int32_t off = (int32_t)rd32(common + cb + 4 * (copy_src[k] & 0xFFu));
        uint32_t end = 0, target = 0;
        const uint32_t n = ex2_anim_frames(common, common_size, cb, off, fr, &end, &target);
        if (!n) { ok = 0; break; }
        if (end == 2) {
            if (target >= 0x300) { ok = 0; break; }
            target = copied_id(common, common_size, target, copy_src, copy_id, ncopy);
        }
        ok = put_record(&rec[copy_id[k] - 0x300u], poses, common + (int64_t)cb + off, fr, n, end, target);
        have[copy_id[k] - 0x300u] = 1;
    }
    for (uint32_t i = 0; ok && i < nslot; ++i) {
        if (have[i] || forward[i] || slot_same[i] >= 0) continue;
        uint32_t end = 0, target = 0;
        const uint32_t n = slot_anim_frames(slot_pac, slot_size, slot_bank, slot_off[i], fr, &end, &target);
        if (!n) { ok = 0; break; }
        ok = put_record(&rec[i], poses, slot_pac + slot_bank + slot_off[i], fr, n, end, target);
        have[i] = 1;
    }
    free(fr);
    uint32_t where[A_MAX_ANIMS];
    Buf body = {0};
    const uint32_t index_bytes = 4 * (nids + 1);
    for (uint32_t i = 0; ok && i < nids; ++i)
        if (have[i]) { where[i] = index_bytes + body.n; buf_put(&body, rec[i].p, rec[i].n); }
    for (uint32_t i = 0; ok && i < nids; ++i) {
        uint32_t j = i, w = 0, hops = 0;         /* follows the FINAL entry of the id it repeats */
        for (;; ++hops) {
            if (hops > nids) { ok = 0; break; }
            if (have[j]) { w = where[j]; break; }
            if (forward[j]) j = (uint32_t)forward[j] - 0x300u;
            else if (j < nslot && slot_same[j] >= 0) j = (uint32_t)slot_same[j];
            else { ok = 0; break; }
            if (j >= nids) { ok = 0; break; }
        }
        if (!ok) break;
        buf_u32(sec0, w);
    }
    if (ok) {
        static const uint8_t zero[EX2_STAGE_BYTES];
        buf_u32(sec0, A_INDEX_END);
        buf_put(sec0, body.p, body.n);
        out->stage = sec0->n;               /* from the section start; the caller adds its offset */
        buf_put(sec0, zero, EX2_STAGE_BYTES);
        ok = !sec0->fail && !body.fail;
    }
    for (uint32_t i = 0; i < A_MAX_ANIMS; ++i) free(rec[i].p);
    free(body.p);
    return ok;
}

/* Fireball sprite: the slot's section 4 holds the Hadou-Ken frames in its first
 * 32 rows (8 frames of 32x32, palette 0). Sagat's ball is the EX2 cell at
 * (0,128) of the KAO page with the palette at KAO+0xA600; it replaces the 8 frames
 * and the first palette. Returns the new section bytes (caller frees) or NULL. */
#define EX2_KAO_BALL_V    128u
#define EX2_KAO_BALL_PAL  0xA600u
static uint8_t* ball_sprite_section(const uint8_t* sec, uint32_t n, const uint8_t* kao) {
    if (n < 20 + 512 + 12 || rd32(sec + 8) != 12 + 512) return NULL;
    const uint32_t img = 8 + 12 + 512;
    const uint32_t stride = (uint32_t)rd16(sec + img + 8) * 2;   /* bytes per row, 4 bpp */
    if (stride != 128 || rd16(sec + img + 10) < 32 || n < img + 12 + 32 * stride) return NULL;
    uint8_t* out = (uint8_t*)malloc(n);
    if (!out) return NULL;
    memcpy(out, sec, n);
    memcpy(out + 20, kao + EX2_KAO_BALL_PAL, 32);
    for (uint32_t row = 0; row < 32; ++row)
        for (uint32_t frame = 0; frame < 8; ++frame)
            memcpy(out + img + 12 + row * stride + 16 * frame,
                   kao + (EX2_KAO_BALL_V + row) * 128, 16);
    return out;
}

/* ------------------------------------------------------------------ hit data (sections 6 and 7) */

/* Same rules as tools/model_view2/ex2_hits.py, which documents them. */
#define H_SEC6_SIZE   0x30A0u
#define H_REC_OFF     0xA0u
#define H_ATK_OFF     0x20A0u
#define H_XBODY_OFF   0x28A0u
#define H_SLOTS       256u
#define H_REC_SIZE    32u
#define H_SPHERE_SIZE 8u
#define H_TABLE_BYTES 0x1000u
#define H_IDS         0x400u
#define H_NONE        0xFFu
/* the throw records' reaction 0x56 (EX2 only) becomes the alpha's 0x45 (ex2_hits.THROW_REACTIONS) */
#define H_THROW_REACTION_FROM 0x56u
#define H_THROW_REACTION_TO   0x45u
/* the Tiger Storm's second kick (records 0x4C and, in the 0x333 variant, 0x4F; ex2_hits rule 12): the EX2's reaction 0x58 does not exist
 * in the alpha, so reaction 0x0E, b5 = 8 (straight up), b3 high nibble 4 with the 0x800 flag on (no defender-class subtraction):
 * air-table index 4 = 0x1F0000 = 31 px/frame, the vy of the EX2's reaction 0x58. The kicks 1 and 3 get only the general rules. */
#define H_STORM_K2_A          0x4Cu
#define H_STORM_K2_B          0x4Fu
#define H_STORM_K2_REACTION   0x0Eu
#define H_STORM_K2_HI         0x4u
#define H_STORM_K2_B5         0x08u
/* the Tiger Storm's first kick (records 0x4B and, in the 0x333 variant, 0x4E; ex2_hits rule 14): only the ground push is shortened,
 * the low nibble of b3 (index into the ground table 0x801B5258: 16 px/frame, ~65 units instead of ~200). */
#define H_STORM_K1_A          0x4Bu
#define H_STORM_K1_B          0x4Eu
#define H_STORM_K1_LO         0x0u
/* the Tiger Storm's flying ball (ex2_hits rule 15): the type 6 projectile takes six consecutive records, one per hit (Ryu's Shinku-Hadou-Ken
 * ones; only his animations 0x307 and 0x313, unused by Sagat, also cite them). They get the EX2's: 0x0C five times (carries the opponent along and hits him at any height)
 * and 0x0D last (throws him far). The damage level stays the slot's. */
#define H_FLIGHT_SLOT         29u
#define H_FLIGHT_HITS         6u
#define H_FLIGHT_REC          0x0Cu
#define H_FLIGHT_LAST         0x0Du

/* EX2 damage level 0x20..0x3F -> alpha damage row (see B1_MAP in ex2_hits.py) */
static const uint8_t k_b1_map[32] = {
    0x00, 0x01, 0x01, 0x01, 0x02, 0x02, 0x03, 0x03, 0x03, 0x03, 0x04, 0x04, 0x04, 0x04, 0x05, 0x05,
    0x06, 0x06, 0x00, 0x09, 0x0A, 0x0C, 0x0D, 0x0E, 0x11, 0x12, 0x14, 0x15, 0x16, 0x17, 0x17, 0x17,
};


/* One EX2 hit record -> alpha (ex2_hits.translate_record: rules 11, 4, 12 and 14). 0 when the damage level is out of range. */
static int hit_translate(uint8_t* d, int is_throw, int storm_k2, int storm_k1) {
    int ok = 1;
    if ((d[3] >> 4) == 1u && !(d[0xD] & 0x08u)) { d[3] = (uint8_t)(0xA0u | (d[3] & 0x0Fu)); d[0xD] |= 0x08u; }  /* rule 11 */
    if (is_throw && d[0] == H_THROW_REACTION_FROM) d[0] = H_THROW_REACTION_TO;
    if (d[0] == 0x1Cu || d[0] == 0x1Du || d[0] > 0x52u) d[0] = 0x08u;
    if (d[1] >= 0x40u) ok = 0;
    else if (d[1] >= 0x20u) d[1] = k_b1_map[d[1] - 0x20u];
    if (storm_k2) {                                                    /* rule 12 */
        d[0] = H_STORM_K2_REACTION;
        d[3] = (uint8_t)((H_STORM_K2_HI << 4) | (d[3] & 0x0Fu));
        d[5] = H_STORM_K2_B5;
        d[0xD] |= 0x08u;
    }
    if (storm_k1) d[3] = (uint8_t)((d[3] & 0xF0u) | H_STORM_K1_LO);   /* rule 14 */
    return ok;
}

typedef struct EntryTable {
    uint32_t off[H_IDS], len[H_IDS];    /* len 0 = no entry */
} EntryTable;

/* Entry = 13 header bytes and three 0xFF-terminated lists of 3-byte triples. */
static int entry_table(const uint8_t* s, uint32_t size, EntryTable* t) {
    memset(t, 0, sizeof(*t));
    if (size < H_TABLE_BYTES) return 0;
    for (uint32_t i = 0; i < H_IDS; ++i) {
        const uint32_t o = rd32(s + 4 * i);
        if (!o) continue;
        if (o < H_TABLE_BYTES || o + 13 > size) return 0;
        uint32_t p = o + 13;
        for (int l = 0; l < 3; ++l) {
            while (p < size && s[p] != H_NONE) p += 3;
            if (p >= size) return 0;
            ++p;
        }
        t->off[i] = o;
        t->len[i] = p - o;
    }
    return 1;
}

static void mark_used(const uint8_t* e, uint8_t r[H_SLOTS], uint8_t a[H_SLOTS], uint8_t b[H_SLOTS]) {
    for (int k = 0; k < 13; ++k)
        if (e[k] != H_NONE) (k < 3 ? r : k < 9 ? a : b)[e[k]] = 1;
}

/* map[ex2 index] = slot index, free slots in ascending order; 0 when it does not fit */
static int hit_allocate(const uint8_t need[H_SLOTS], const uint8_t* table, uint32_t size, const uint8_t used[H_SLOTS],
                        const uint8_t* free_bytes, uint16_t map[H_SLOTS], uint32_t* count) {
    uint32_t next = 0;
    *count = 0;
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        if (!need[i]) continue;
        while (next < H_SLOTS && (used[next] || memcmp(table + next * size, free_bytes, size) != 0)) ++next;
        if (next >= H_SLOTS) return 0;
        map[i] = (uint16_t)next++;
        ++*count;
    }
    return 1;
}

/* Slots that nothing else asked for, after the ones already given: `more` minus `have` take the next free slots,
 * ascending, skipping `taken` (which grows). The entries of common animations use it, so that nothing allocated for
 * the others moves (ex2_hits.build_hits). */
static int hit_allocate_more(const uint8_t more[H_SLOTS], const uint8_t have[H_SLOTS], const uint8_t* table,
                             uint32_t size, const uint8_t used[H_SLOTS], const uint8_t* free_bytes,
                             uint8_t taken[H_SLOTS], uint16_t map[H_SLOTS]) {
    uint32_t next = 0;
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        if (!more[i] || have[i]) continue;
        while (next < H_SLOTS && (used[next] || taken[next] || memcmp(table + next * size, free_bytes, size) != 0))
            ++next;
        if (next >= H_SLOTS) return 0;
        map[i] = (uint16_t)next;
        taken[next++] = 1;
    }
    return 1;
}

static int build_hits(const uint8_t* slot_pac, const uint32_t so[], const uint8_t* ex2, uint32_t ex2_size,
                      const uint16_t src_of[H_IDS], const uint8_t* throw_recs, const uint16_t* late_id, uint32_t nlate,
                      uint32_t nlast, const uint8_t* special_recs, const uint8_t* super_recs, const uint8_t* hold_recs,
                      Ex2Pac* out, Buf* sec6, Buf* sec7) {
    uint32_t a0, a1, b0, b1;
    if (!ex2_section(ex2, ex2_size, 0, &a0, &a1) || !ex2_section(ex2, ex2_size, 1, &b0, &b1)) return 0;
    const uint8_t* s6 = slot_pac + so[6];
    const uint8_t* s7 = slot_pac + so[7];
    const uint8_t* e6 = ex2 + a0;
    const uint8_t* e7 = ex2 + b0;
    if (so[7] - so[6] != H_SEC6_SIZE || a1 - a0 != H_SEC6_SIZE) return 0;
    EntryTable* te = (EntryTable*)malloc(2 * sizeof(EntryTable));
    Buf body = {0}, tmp = {0};
    int ok = te != NULL;
    uint16_t rec_map[H_SLOTS], atk_map[H_SLOTS], body_map[H_SLOTS];
    uint8_t used[3][H_SLOTS], need[3][H_SLOTS], more[3][H_SLOTS], late[3][H_SLOTS], fin[3][H_SLOTS], chosen[H_IDS],
        is_late[H_IDS], is_last[H_IDS];
    if (nlast > nlate) return 0;
    if (ok) ok = entry_table(s7, so[8] - so[7], &te[0]) && entry_table(e7, b1 - b0, &te[1]);
    if (!ok) { free(te); return 0; }
    memset(used, 0, sizeof(used));
    memset(need, 0, sizeof(need));
    memset(more, 0, sizeof(more));
    memset(late, 0, sizeof(late));
    memset(fin, 0, sizeof(fin));
    memset(chosen, 0, sizeof(chosen));
    memset(is_late, 0, sizeof(is_late));
    memset(is_last, 0, sizeof(is_last));
    for (uint32_t k = 0; k < nlate; ++k) {
        if (k + nlast >= nlate) is_last[late_id[k]] = 1;       /* EXTRA_ALIASES_LAST: after the Cannon record (rule 10) */
        else is_late[late_id[k]] = 1;
    }
    for (uint32_t i = 0; i < H_IDS; ++i)
        if (te[0].len[i]) mark_used(s7 + te[0].off[i], used[0], used[1], used[2]);
    for (uint32_t i = 0; i < H_IDS; ++i) {
        if (!src_of[i] || src_of[i] >= H_IDS || !te[1].len[src_of[i]]) continue;
        chosen[i] = 1;
        if (is_last[i]) mark_used(e7 + te[1].off[src_of[i]], fin[0], fin[1], fin[2]);   /* rule 10: after everything */
        else if (is_late[i]) mark_used(e7 + te[1].off[src_of[i]], late[0], late[1], late[2]);   /* extra ids (rule 8) */
        else if (src_of[i] < 0x300) mark_used(e7 + te[1].off[src_of[i]], more[0], more[1], more[2]);   /* common animation */
        else mark_used(e7 + te[1].off[src_of[i]], need[0], need[1], need[2]);
    }
    /* filler record: the most repeated one (first index wins a tie) */
    const uint8_t* fill = s6 + H_REC_OFF;
    uint32_t best = 0;
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        uint32_t n = 0;
        for (uint32_t j = 0; j < H_SLOTS; ++j)
            if (!memcmp(s6 + H_REC_OFF + i * H_REC_SIZE, s6 + H_REC_OFF + j * H_REC_SIZE, H_REC_SIZE)) ++n;
        if (n > best) { best = n; fill = s6 + H_REC_OFF + i * H_REC_SIZE; }
    }
    static const uint8_t zero[H_SPHERE_SIZE];
    uint32_t nrec, natk, nbody;
    if (!hit_allocate(need[0], s6 + H_REC_OFF, H_REC_SIZE, used[0], fill, rec_map, &nrec) ||
        !hit_allocate(need[1], s6 + H_ATK_OFF, H_SPHERE_SIZE, used[1], zero, atk_map, &natk) ||
        !hit_allocate(need[2], s6 + H_XBODY_OFF, H_SPHERE_SIZE, used[2], zero, body_map, &nbody)) {
        free(te);
        return 0;
    }
    /* records the throw code cites by index (ex2_hits.THROW_RECORDS): when no entry needs them, the next free
     * slots, ascending, after the ones already given */
    uint8_t is_throw[H_SLOTS], extra[H_SLOTS], taken[H_SLOTS];
    memset(is_throw, 0, sizeof(is_throw));
    memset(extra, 0, sizeof(extra));
    memset(taken, 0, sizeof(taken));
    for (uint32_t k = 0; throw_recs && k < 4; ++k) is_throw[throw_recs[k]] = 1;
    for (uint32_t i = 0; i < H_SLOTS; ++i)
        if (need[0][i]) taken[rec_map[i]] = 1;
    uint32_t nextf = 0;
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        if (!is_throw[i] || need[0][i]) continue;
        while (nextf < H_SLOTS && (used[0][nextf] || taken[nextf] ||
                                   memcmp(s6 + H_REC_OFF + nextf * H_REC_SIZE, fill, H_REC_SIZE) != 0))
            ++nextf;
        if (nextf >= H_SLOTS) { free(te); return 0; }
        rec_map[i] = (uint16_t)nextf;
        extra[i] = 1;
        taken[nextf++] = 1;
    }
    for (uint32_t k = 0; throw_recs && k < 4; ++k) out->throw_rec[k] = (uint8_t)rec_map[throw_recs[k]];
    /* entries of common animations (0x207 -> 0x206): what only they need goes after everything else */
    uint8_t have_r[H_SLOTS], taken_a[H_SLOTS], taken_b[H_SLOTS];
    memset(taken_a, 0, sizeof(taken_a));
    memset(taken_b, 0, sizeof(taken_b));
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        have_r[i] = (uint8_t)(need[0][i] || extra[i]);
        if (need[1][i]) taken_a[atk_map[i]] = 1;
        if (need[2][i]) taken_b[body_map[i]] = 1;
    }
    if (!hit_allocate_more(more[0], have_r, s6 + H_REC_OFF, H_REC_SIZE, used[0], fill, taken, rec_map) ||
        !hit_allocate_more(more[1], need[1], s6 + H_ATK_OFF, H_SPHERE_SIZE, used[1], zero, taken_a, atk_map) ||
        !hit_allocate_more(more[2], need[2], s6 + H_XBODY_OFF, H_SPHERE_SIZE, used[2], zero, taken_b, body_map)) {
        free(te);
        return 0;
    }
    /* the entries of the extra ids (ex2_hits rule 8): what only they need goes after everything above; what was
     * already given (needed by another entry, or a throw record) keeps its slot */
    uint8_t have_late[3][H_SLOTS];
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        have_late[0][i] = (uint8_t)(need[0][i] || extra[i] || more[0][i]);
        have_late[1][i] = (uint8_t)(need[1][i] || more[1][i]);
        have_late[2][i] = (uint8_t)(need[2][i] || more[2][i]);
    }
    if (!hit_allocate_more(late[0], have_late[0], s6 + H_REC_OFF, H_REC_SIZE, used[0], fill, taken, rec_map) ||
        !hit_allocate_more(late[1], have_late[1], s6 + H_ATK_OFF, H_SPHERE_SIZE, used[1], zero, taken_a, atk_map) ||
        !hit_allocate_more(late[2], have_late[2], s6 + H_XBODY_OFF, H_SPHERE_SIZE, used[2], zero, taken_b, body_map)) {
        free(te);
        return 0;
    }
    /* the Cannon ball records (ex2_hits rule 9): when no entry or throw record has them, the next free slots, ascending,
     * after everything above */
    uint8_t cannon[H_SLOTS], have_cannon[H_SLOTS];
    memset(cannon, 0, sizeof(cannon));
    for (uint32_t k = 0; super_recs && k < EX2_SUPER_RECS; ++k) cannon[super_recs[k]] = 1;
    for (uint32_t i = 0; i < H_SLOTS; ++i) have_cannon[i] = (uint8_t)(need[0][i] || extra[i] || more[0][i] || late[0][i]);
    if (!hit_allocate_more(cannon, have_cannon, s6 + H_REC_OFF, H_REC_SIZE, used[0], fill, taken, rec_map)) {
        free(te);
        return 0;
    }
    for (uint32_t i = 0; i < H_SLOTS; ++i)
        if (cannon[i] && !have_cannon[i]) extra[i] = 1;      /* copied like the throw records */
    /* the entries of the rule 10 extra ids: what only they need goes after the Cannon record too; what already has a
     * slot (from another entry) keeps it; a throw or Cannon record cited only here would have no map entry (error) */
    uint8_t have_fin[3][H_SLOTS];
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        have_fin[0][i] = (uint8_t)(need[0][i] || extra[i] || more[0][i] || late[0][i]);
        have_fin[1][i] = (uint8_t)(need[1][i] || more[1][i] || late[1][i]);
        have_fin[2][i] = (uint8_t)(need[2][i] || more[2][i] || late[2][i]);
        if (fin[0][i] && extra[i] && !(need[0][i] || more[0][i] || late[0][i])) { free(te); return 0; }
    }
    if (!hit_allocate_more(fin[0], have_fin[0], s6 + H_REC_OFF, H_REC_SIZE, used[0], fill, taken, rec_map) ||
        !hit_allocate_more(fin[1], have_fin[1], s6 + H_ATK_OFF, H_SPHERE_SIZE, used[1], zero, taken_a, atk_map) ||
        !hit_allocate_more(fin[2], have_fin[2], s6 + H_XBODY_OFF, H_SPHERE_SIZE, used[2], zero, taken_b, body_map)) {
        free(te);
        return 0;
    }
    /* rule 13: the Tiger Storm hold records, each in the first pair of consecutive free slots after everything above */
    uint8_t hold_slot[EX2_HOLD_RECS] = {0};
    for (uint32_t k = 0; hold_recs && k < EX2_HOLD_RECS; ++k) {
        uint32_t a = 0;
        for (; a + 1 < H_SLOTS; ++a) {
            if (used[0][a] || taken[a] || memcmp(s6 + H_REC_OFF + a * H_REC_SIZE, fill, H_REC_SIZE) != 0) continue;
            if (used[0][a + 1] || taken[a + 1] || memcmp(s6 + H_REC_OFF + (a + 1) * H_REC_SIZE, fill, H_REC_SIZE) != 0) continue;
            break;
        }
        if (a + 1 >= H_SLOTS) { free(te); return 0; }
        taken[a] = taken[a + 1] = 1;
        hold_slot[k] = (uint8_t)a;
        out->hold_rec[k] = (uint8_t)a;
    }
    for (uint32_t i = 0; i < H_SLOTS; ++i)
        for (int k = 0; k < 3; ++k)
            if (more[k][i] || late[k][i] || fin[k][i]) need[k][i] = 1;
    for (uint32_t k = 0; special_recs && k < EX2_SPECIAL_RECS; ++k)      /* slots of the EX2 records the special moves cite */
        out->special_rec[k] = need[0][special_recs[k]] ? (uint8_t)rec_map[special_recs[k]] : 0;
    for (uint32_t k = 0; super_recs && k < EX2_SUPER_RECS; ++k)        /* slots of the Cannon ball records */
        out->super_rec[k] = (need[0][super_recs[k]] || extra[super_recs[k]]) ? (uint8_t)rec_map[super_recs[k]] : 0;

    /* section 6: the slot's, with the EX2 body spheres and the copied records and spheres */
    buf_put(sec6, s6, H_SEC6_SIZE);
    if (sec6->fail) { free(te); return 0; }
    memcpy(sec6->p, e6, H_REC_OFF);
    int bad = 0;
    for (uint32_t i = 0; i < H_SLOTS; ++i) out->hit_level[i] = s6[H_REC_OFF + i * H_REC_SIZE + 1u];
    for (uint32_t i = 0; i < H_SLOTS; ++i) {
        if (need[0][i] || extra[i]) {
            uint8_t* d = sec6->p + H_REC_OFF + rec_map[i] * H_REC_SIZE;
            memcpy(d, e6 + H_REC_OFF + i * H_REC_SIZE, H_REC_SIZE);
            out->hit_level[rec_map[i]] = d[1];
            const int storm = hold_recs != NULL;                      /* rules 12 and 14: only the pair with the Storm */
            if (!hit_translate(d, is_throw[i], storm && (i == H_STORM_K2_A || i == H_STORM_K2_B),
                               storm && (i == H_STORM_K1_A || i == H_STORM_K1_B))) bad = 1;
        }
        if (need[1][i]) memcpy(sec6->p + H_ATK_OFF + atk_map[i] * H_SPHERE_SIZE, e6 + H_ATK_OFF + i * H_SPHERE_SIZE, H_SPHERE_SIZE);
        if (need[2][i]) memcpy(sec6->p + H_XBODY_OFF + body_map[i] * H_SPHERE_SIZE, e6 + H_XBODY_OFF + i * H_SPHERE_SIZE, H_SPHERE_SIZE);
    }

    for (uint32_t k = 0; hold_recs && k < EX2_HOLD_RECS; ++k) {                      /* rule 13: the same record in both slots of the pair */
        for (uint32_t t = 0; t < 2; ++t) {
            uint8_t* d = sec6->p + H_REC_OFF + (hold_slot[k] + t) * H_REC_SIZE;
            memcpy(d, e6 + H_REC_OFF + hold_recs[k] * H_REC_SIZE, H_REC_SIZE);
            out->hit_level[hold_slot[k] + t] = d[1];
            if (!hit_translate(d, 0, 0, 0)) bad = 1;
        }
    }
    for (uint32_t k = 0; hold_recs && k < H_FLIGHT_HITS; ++k) {                      /* rule 15 */
        const uint32_t slot = H_FLIGHT_SLOT + k, src = k + 1u < H_FLIGHT_HITS ? H_FLIGHT_REC : H_FLIGHT_LAST;
        uint8_t* d = sec6->p + H_REC_OFF + slot * H_REC_SIZE;
        if (taken[slot]) bad = 1;
        memcpy(d, e6 + H_REC_OFF + src * H_REC_SIZE, H_REC_SIZE);
        out->hit_level[slot] = d[1];
        if (!hit_translate(d, 0, 0, 0)) bad = 1;
        d[1] = s6[H_REC_OFF + slot * H_REC_SIZE + 1u];
    }

    if (bad) { free(te); return 0; }

    /* section 7: table, then the entries in id order; equal bytes share an offset */
    uint32_t table[H_IDS], first[H_IDS], nfirst = 0;
    for (uint32_t i = 0; ok && i < H_IDS; ++i) {
        table[i] = 0;
        const uint8_t* e = NULL;
        uint32_t len = 0;
        tmp.n = 0;
        if (src_of[i] && (chosen[i] || src_of[i] >= 0x300)) {      /* a common animation without an EX2 entry: the slot's */
            if (!chosen[i]) continue;
            const uint32_t s = src_of[i];
            e = e7 + te[1].off[s];
            len = te[1].len[s];
            uint8_t h[13];
            memcpy(h, e, 13);
            for (int k = 0; k < 13; ++k)
                if (h[k] != H_NONE) h[k] = (uint8_t)(k < 3 ? rec_map[h[k]] : k < 9 ? atk_map[h[k]] : body_map[h[k]]);
            buf_put(&tmp, h, 13);
            buf_put(&tmp, e + 13, len - 13);
            e = tmp.p;
        } else if (te[0].len[i]) {
            e = s7 + te[0].off[i];
            len = te[0].len[i];
            for (int k = 0; i >= 0x200u && i < 0x300u && te[1].len[i] && k < 3; ++k) {      /* same move, the slot's record: his damage */
                const uint8_t own = e7[te[1].off[i] + k];
                if (e[k] != H_NONE && own != H_NONE) out->hit_level[e[k]] = e6[H_REC_OFF + own * H_REC_SIZE + 1u];
            }
        } else {
            continue;
        }
        if (tmp.fail) { ok = 0; break; }
        uint32_t at = 0, found = 0;
        for (uint32_t k = 0; k < nfirst; ++k) {
            const uint32_t o = first[k] & 0xFFFFFu, l = first[k] >> 20;
            if (l == len && !memcmp(body.p + o, e, len)) { at = o; found = 1; break; }
        }
        if (!found) {
            if (body.n >= 0xFFFFFu || len >= 0x1000u || nfirst >= H_IDS) { ok = 0; break; }
            at = body.n;
            first[nfirst++] = at | len << 20;
            buf_put(&body, e, len);
        }
        table[i] = H_TABLE_BYTES + at;
    }
    ok = ok && !body.fail && !tmp.fail;
    for (uint32_t i = 0; ok && i < H_IDS; ++i) buf_u32(sec7, table[i]);
    if (ok) buf_put(sec7, body.p, body.n);
    ok = ok && !sec7->fail;
    free(body.p);
    free(tmp.p);
    free(te);
    return ok;
}

/* Hit data of a fighter who uses none of the slot's moves (ex2_hits.build_own_hits): the EX2 records (translated) and
 * spheres at their own indices, and the EX2 entry of what each id shows. */
static int build_own_hits(const uint8_t* ex2, uint32_t ex2_size, const uint16_t src_of[H_IDS], const uint8_t (*levels)[2],
                          uint32_t nlevels, Buf* sec6, Buf* sec7) {
    uint32_t a0, a1, b0, b1;
    if (!ex2_section(ex2, ex2_size, 0, &a0, &a1) || !ex2_section(ex2, ex2_size, 1, &b0, &b1)) return 0;
    if (a1 - a0 != H_SEC6_SIZE) return 0;
    const uint8_t* e7 = ex2 + b0;
    EntryTable* te = (EntryTable*)malloc(sizeof(EntryTable));
    if (!te) return 0;
    if (!entry_table(e7, b1 - b0, te)) { free(te); return 0; }
    buf_put(sec6, ex2 + a0, H_SEC6_SIZE);
    int ok = !sec6->fail;
    for (uint32_t i = 0; ok && i < H_SLOTS; ++i) {
        uint8_t* rec = sec6->p + H_REC_OFF + i * H_REC_SIZE;
        for (uint32_t k = 0; k < nlevels; ++k)
            if (levels[k][0] == i) rec[1] = levels[k][1];
        if (rec[1] >= 0x40u && rec[1] <= 0x44u) rec[1] = 0x3Fu;         /* Kairi's level 3: the alpha's strongest row */
        ok = hit_translate(rec, 0, 0, 0);
    }
    Buf body = {0};
    uint32_t table[H_IDS], first[H_IDS], nfirst = 0;
    for (uint32_t i = 0; ok && i < H_IDS; ++i) {
        const uint32_t s = src_of[i] ? src_of[i] : i < 0x300 ? i : 0;
        table[i] = 0;
        if ((!src_of[i] && i >= 0x300) || !te->len[s]) continue;
        const uint8_t* e = e7 + te->off[s];
        uint32_t at = body.n, found = 0;
        for (uint32_t k = 0; k < nfirst && !found; ++k) {
            const uint32_t o = first[k] & 0xFFFFFu, l = first[k] >> 20;
            if (l == te->len[s] && !memcmp(body.p + o, e, l)) { at = o; found = 1; }
        }
        if (!found) {
            if (body.n >= 0xFFFFFu || te->len[s] >= 0x1000u) { ok = 0; break; }
            first[nfirst++] = at | te->len[s] << 20;
            buf_put(&body, e, te->len[s]);
        }
        table[i] = H_TABLE_BYTES + at;
    }
    for (uint32_t i = 0; ok && i < H_IDS; ++i) buf_u32(sec7, table[i]);
    if (ok) buf_put(sec7, body.p, body.n);
    ok = ok && !body.fail && !sec7->fail;
    free(body.p);
    free(te);
    return ok;
}

/* ------------------------------------------------------------------ conversion */

static void face_normal(const Poly* p, double o[3]) {
    double n[3], c2[3];
    cross3(p->v[0], p->v[1], p->v[2], n);
    for (int i = 0; i < 3; ++i) n[i] = -n[i];
    if (p->n == 4) {
        cross3(p->v[1], p->v[3], p->v[2], c2);
        for (int i = 0; i < 3; ++i) n[i] -= c2[i];
    }
    double size = sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
    if (size == 0.0) size = 1.0;
    for (int i = 0; i < 3; ++i) o[i] = n[i] / size;
}

typedef struct Acc {
    int key[3];
    double n[3];
} Acc;

/* Per-vertex normals: mean of the face normals sharing a position in the part;
 * a sharp corner keeps the face normal. Then everything is rounded. */
static int finish_part(Part* part, int* ok) {
    Acc* acc = (Acc*)calloc(part->n * 4 + 1, sizeof(Acc));
    uint32_t nacc = 0;
    if (!acc) return 0;
    for (uint32_t i = 0; i < part->n; ++i) {
        Poly* p = &part->p[i];
        double fn[3];
        face_normal(p, fn);
        for (int k = 0; k < p->n; ++k) {
            int key[3];
            for (int c = 0; c < 3; ++c) key[c] = (int)nearbyint(p->v[k][c]);
            uint32_t j = 0;
            while (j < nacc && memcmp(acc[j].key, key, sizeof(key)) != 0) ++j;
            if (j == nacc) { memcpy(acc[nacc].key, key, sizeof(key)); nacc++; }
            for (int c = 0; c < 3; ++c) acc[j].n[c] += fn[c];
        }
    }
    for (uint32_t i = 0; i < part->n; ++i) {
        Poly* p = &part->p[i];
        double fn[3];
        face_normal(p, fn);
        for (int k = 0; k < p->n; ++k) {
            int key[3];
            for (int c = 0; c < 3; ++c) key[c] = (int)nearbyint(p->v[k][c]);
            uint32_t j = 0;
            while (j < nacc && memcmp(acc[j].key, key, sizeof(key)) != 0) ++j;
            const double* a = acc[j].n;
            const double size = sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
            double n[3];
            for (int c = 0; c < 3; ++c) n[c] = size > 1e-6 ? a[c] / size : fn[c];
            if (n[0] * fn[0] + n[1] * fn[1] + n[2] * fn[2] < 0.3)
                for (int c = 0; c < 3; ++c) n[c] = fn[c];
            for (int c = 0; c < 3; ++c) {
                p->iv[k][c] = clamp16(p->v[k][c], ok);
                p->in[k][c] = clamp16(n[c] * 4096.0, ok);
            }
        }
    }
    free(acc);
    return 1;
}

static void face_normal_i(const int (*v)[3], int n, double o[3]) {
    double d[4][3];
    for (int k = 0; k < n; ++k)
        for (int c = 0; c < 3; ++c) d[k][c] = v[k][c];
    Poly tmp;
    memset(&tmp, 0, sizeof(tmp));
    tmp.n = (uint8_t)n;
    memcpy(tmp.v, d, sizeof(d));
    face_normal(&tmp, o);
}

/* Two triangles sharing an edge (opposite directions), with the same code and
 * palette and equal UV and normal on the shared vertices, become one quad: the
 * GPU draws quad (p, q, r, s) as (p, q, r) and (q, s, r), the same two
 * triangles. Only between faces within ~37 degrees (culling uses the quad). */
static void merge_pairs(Part* part) {
    uint8_t* used = (uint8_t*)calloc(part->n + 1, 1);
    uint32_t w = 0;
    if (!used) return;
    for (uint32_t i = 0; i < part->n; ++i) {
        if (used[i]) continue;
        used[i] = 1;
        Poly a = part->p[i];
        int done = 0;
        /* not with moving skin vertices: the two halves bend apart with the joint, and
         * the draw culls the quad by its first triangle alone (a hole, or the back side) */
        if (a.n == 3 && !(a.dyn[0] | a.dyn[1] | a.dyn[2])) {
            double fi[3];
            face_normal_i((const int (*)[3])a.iv, 3, fi);
            for (int rot = 0; rot < 3 && !done; ++rot) {
                const int p_ = rot, q_ = (rot + 1) % 3, r_ = (rot + 2) % 3;
                for (uint32_t j = i + 1; j < part->n && !done; ++j) {
                    const Poly* b = &part->p[j];
                    if (used[j] || b->n != 3 || b->code != a.code || b->pal != a.pal ||
                        (b->dyn[0] | b->dyn[1] | b->dyn[2]))
                        continue;
                    for (int k = 0; k < 3; ++k) {
                        const int rk = k, qk = (k + 1) % 3, sk = (k + 2) % 3;
                        if (memcmp(b->iv[rk], a.iv[r_], sizeof(a.iv[0])) || memcmp(b->iv[qk], a.iv[q_], sizeof(a.iv[0])))
                            continue;
                        if (memcmp(b->uv[rk], a.uv[r_], 2) || memcmp(b->uv[qk], a.uv[q_], 2) ||
                            memcmp(b->in[rk], a.in[r_], sizeof(a.in[0])) || memcmp(b->in[qk], a.in[q_], sizeof(a.in[0])))
                            continue;
                        double fj[3];
                        face_normal_i((const int (*)[3])b->iv, 3, fj);
                        if (fi[0] * fj[0] + fi[1] * fj[1] + fi[2] * fj[2] < 0.8) continue;
                        Poly q = a;
                        const int src[4] = {p_, q_, r_, -1};
                        for (int m = 0; m < 3; ++m) {
                            memcpy(q.iv[m], a.iv[src[m]], sizeof(q.iv[0]));
                            memcpy(q.in[m], a.in[src[m]], sizeof(q.in[0]));
                            memcpy(q.uv[m], a.uv[src[m]], 2);
                            q.dyn[m] = a.dyn[src[m]];
                            q.src[m] = a.src[src[m]];
                            memcpy(q.sp[m], a.sp[src[m]], sizeof(q.sp[0]));
                            memcpy(q.sn[m], a.sn[src[m]], sizeof(q.sn[0]));
                        }
                        memcpy(q.iv[3], b->iv[sk], sizeof(q.iv[0]));
                        memcpy(q.in[3], b->in[sk], sizeof(q.in[0]));
                        memcpy(q.uv[3], b->uv[sk], 2);
                        q.dyn[3] = b->dyn[sk];
                        q.src[3] = b->src[sk];
                        memcpy(q.sp[3], b->sp[sk], sizeof(q.sp[0]));
                        memcpy(q.sn[3], b->sn[sk], sizeof(q.sn[0]));
                        q.n = 4;
                        q.code = a.code == 0x34 ? 0x3C : a.code == 0x24 ? 0x2C : a.code;
                        used[j] = 1;
                        done = 1;
                        a = q;
                        break;
                    }
                }
            }
        }
        part->p[w++] = a;
    }
    part->n = w;
    free(used);
}

static void encode_poly(Buf* b, const Poly* p, uint32_t* code_out, int* ok) {
    const int quad = p->n == 4, smooth = p->code == 0x34 || p->code == 0x3C;
    *code_out = smooth ? (quad ? 0x3Cu : 0x34u) : (quad ? 0x2Cu : 0x24u);
    buf_u16(b, A_TPAGE);
    buf_u16(b, A_CLUT_BASE | p->pal);
    for (int k = 0; k < 4; ++k) {
        const int s = k < p->n ? k : p->n - 1;
        buf_put(b, p->uv[s], 2);
    }
    for (int k = 0; k < p->n; ++k) {
        buf_u16(b, (uint16_t)p->iv[k][0]); buf_u16(b, (uint16_t)p->iv[k][1]);
        buf_u16(b, (uint16_t)p->iv[k][2]); buf_u16(b, 0);
    }
    if (smooth) {
        for (int k = 0; k < p->n; ++k) {
            buf_u16(b, (uint16_t)p->in[k][0]); buf_u16(b, (uint16_t)p->in[k][1]);
            buf_u16(b, (uint16_t)p->in[k][2]); buf_u16(b, 0);
        }
    } else {
        double n[3] = {0, 0, 0};
        for (int k = 0; k < p->n; ++k)
            for (int c = 0; c < 3; ++c) n[c] += p->in[k][c];
        double size = sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
        if (size == 0.0) size = 1.0;
        for (int c = 0; c < 3; ++c) buf_u16(b, (uint16_t)clamp16(n[c] * 4096.0 / size, ok));
        buf_u16(b, 0);
    }
}

/* One group per code, in the order the game's packet builder (0x801643EC)
 * reads them (it stops at the first code out of order); a 0xFFFFFFFF end per
 * part, and the word-offset table in front (its first entry is the count).
 * *packets: bytes of GPU packets the builder makes (two per polygon). */
static const uint32_t k_group_order[8] = {0x20, 0x28, 0x30, 0x38, 0x24, 0x2C, 0x34, 0x3C};
static const uint32_t k_packet_bytes[8] = {40, 48, 56, 72, 64, 80, 80, 104};

/* Joint-skin vertices found while encoding; `pos`/`norm` are first relative
 * to the part's blob, then to section 1, then to the PAC. */
typedef struct SkinList {
    Ex2SkinVertex* v;
    uint32_t n, cap;
    uint8_t* part;
} SkinList;

static int skin_add(SkinList* l, uint32_t part, uint32_t pos, uint32_t norm, const Poly* p, int k) {
    if (l->n == l->cap) {
        const uint32_t cap = l->cap ? l->cap * 2 : 256;
        Ex2SkinVertex* v = (Ex2SkinVertex*)realloc(l->v, cap * sizeof(*v));
        uint8_t* pa = (uint8_t*)realloc(l->part, cap);
        if (v) l->v = v;
        if (pa) l->part = pa;
        if (!v || !pa) return 0;
        l->cap = cap;
    }
    Ex2SkinVertex* e = &l->v[l->n];
    e->pos = pos;
    e->norm = norm;
    e->target = p->target;
    e->src = p->src[k];
    for (int c = 0; c < 3; ++c) { e->p[c] = (float)p->sp[k][c]; e->n[c] = (float)p->sn[k][c]; }
    l->part[l->n++] = (uint8_t)part;
    return 1;
}

static int encode_parts(Part* parts, uint32_t nparts, Buf* out, uint32_t* packets, SkinList* skin, int* ok) {
    Buf blobs[A_PARTS_MAX];
    memset(blobs, 0, sizeof(blobs));
    *packets = 4 * nparts;
    for (uint32_t pi = 0; pi < nparts; ++pi) {
        Buf* b = &blobs[pi];
        for (uint32_t g = 0; g < 8; ++g) {
            uint32_t n = 0, at = b->n;
            for (uint32_t i = 0; i < parts[pi].n; ++i) {
                Buf poly = {0};
                uint32_t code;
                encode_poly(&poly, &parts[pi].p[i], &code, ok);
                if (poly.fail) { free(poly.p); return 0; }
                if (code == k_group_order[g]) {
                    if (!n) { buf_u16(b, 0); buf_u16(b, code); }
                    const Poly* pp = &parts[pi].p[i];
                    const int smooth = code == 0x34 || code == 0x3C;
                    for (int k = 0; k < pp->n; ++k)
                        if (pp->dyn[k] && (!smooth || !skin_add(skin, pi, b->n + 12 + 8 * k,
                                                                 b->n + 12 + 8 * pp->n + 8 * k, pp, k))) {
                            free(poly.p);
                            return 0;                       /* moving vertices only in smooth polygons */
                        }
                    buf_put(b, poly.p, poly.n);
                    n++;
                }
                free(poly.p);
            }
            if (n && !b->fail) { b->p[at] = (uint8_t)n; b->p[at + 1] = (uint8_t)(n >> 8); }
            *packets += n * k_packet_bytes[g];
        }
        buf_u32(b, 0xFFFFFFFFu);
    }
    uint32_t pos = 4 * nparts, start[A_PARTS_MAX];
    for (uint32_t pi = 0; pi < nparts; ++pi) {
        buf_u32(out, pos / 4);
        start[pi] = pos;
        pos += blobs[pi].n;
    }
    for (uint32_t i = 0; i < skin->n; ++i) {
        skin->v[i].pos += start[skin->part[i]];
        skin->v[i].norm += start[skin->part[i]];
    }
    int good = !out->fail;
    for (uint32_t pi = 0; pi < nparts; ++pi) {
        good = good && !blobs[pi].fail;
        buf_put(out, blobs[pi].p, blobs[pi].n);
        free(blobs[pi].p);
    }
    return good && !out->fail;
}

static int depth_of(const uint8_t* parent, uint32_t b) {
    int d = 0;
    while (parent[b] != 0xFF && d < 32) { b = parent[b]; ++d; }
    return d;
}

static const uint8_t* exe_ptr(const uint8_t* exe, uint32_t size, uint32_t addr, uint32_t bytes) {
    if (addr < EX2_EXE_LOAD) return NULL;
    const uint32_t o = addr - EX2_EXE_LOAD + EX2_EXE_HEADER;
    return o + bytes <= size ? exe + o : NULL;
}

void ex2_pac_free(Ex2Pac* pac) {
    free(pac->data);
    free(pac->skin);
    free(pac->poses);
    free(pac->pose_off);
    memset(pac, 0, sizeof(*pac));
}

#define EX2_VOICE_TABLE  0x801D7CF8u   /* id * 4 -> pointer to the voice lines */
#define EX2_PAIN_TABLE   0x801D7E24u   /* id * 16 -> four pain lines */

static int voice_line_ok(const uint8_t* line, uint32_t programs) {
    return line[0] < programs && line[1] < 16u;      /* program of the bank, tone 0..15 */
}

int ex2_voice(const Ex2Disc* disc, uint32_t ex2_id, Ex2Voice* out, const char** reason) {
    static const char hex[] = "0123456789ABCDEF";
    const uint8_t* exe;
    const uint8_t* bank;
    uint32_t exe_size, bank_size;
    char path[40];
    memset(out, 0, sizeof(*out));
    *reason = "";
    if (!disc || ex2_id > 0x1Fu) { *reason = "id"; return 0; }
    if (!ex2_find_file(disc, EX2_EXE, &exe, &exe_size)) { *reason = "exe"; return 0; }
    memcpy(path, "PLSND/P00S.PAC", 15);
    path[7] = hex[(ex2_id >> 4) & 15];
    path[8] = hex[ex2_id & 15];
    if (!ex2_find_file(disc, path, &bank, &bank_size)) { *reason = "bank"; return 0; }
    /* [u32 8][u32 offset of the body][VAB header "pBAV" ...][body]: what the alpha's loader (0x80168348) expects */
    if (bank_size < 0x1000u || bank_size > EX2_BANK_MAX || rd32(bank) != 8u || memcmp(bank + 8, "pBAV", 4) != 0) {
        *reason = "bank format";
        return 0;
    }
    const uint32_t body = rd32(bank + 4);
    const uint32_t programs = rd16(bank + 8 + 18);
    if (body <= 8u + 0x20u + 0x800u || body > bank_size || body - 8u > EX2_VH_MAX || programs == 0 || programs > 16u) {
        *reason = "bank header";
        return 0;
    }
    out->bank = bank;
    out->bank_size = bank_size;
    out->vh_size = body - 8u;
    const uint8_t* cell = exe_ptr(exe, exe_size, EX2_VOICE_TABLE + 4u * ex2_id, 4);
    if (!cell) { *reason = "voice table"; return 0; }
    const uint32_t first = rd32(cell);
    for (uint32_t i = 0; i < EX2_VOICE_LINES_MAX; ++i) {
        const uint8_t* line = exe_ptr(exe, exe_size, first + 4u * i, 4);
        if (!line) { *reason = "voice lines"; return 0; }
        if (line[0] == 0xFFu) break;                               /* the list ends with program 0xFF */
        if (!voice_line_ok(line, programs)) { *reason = "voice line"; return 0; }
        memcpy(out->line[i], line, 4);
        out->nlines = i + 1u;
    }
    if (out->nlines == 0 || out->nlines >= EX2_VOICE_LINES_MAX) { *reason = "voice line count"; return 0; }
    const uint8_t* pain = exe_ptr(exe, exe_size, EX2_PAIN_TABLE + 16u * ex2_id, 16);
    if (!pain) { *reason = "pain table"; return 0; }
    for (uint32_t i = 0; i < 4; ++i) {
        if (!voice_line_ok(pain + 4u * i, programs)) { *reason = "pain line"; return 0; }
        memcpy(out->pain[i], pain + 4u * i, 4);
    }
    return 1;
}

#define EX2_EFFECT_TABLE 0x801D7054u   /* index * 4 -> {program, tone, note, volume} in SND3/PLAY.PAC */
#define EX2_EFFECTS      0x33u

/* The tone a line {program, tone, note, volume} plays, from a `[u32 8][u32 body][VAB header][VAB body]` file. */
static int vab_sample(const uint8_t* file, uint32_t size, const uint8_t* line, Ex2Sample* out) {
    static const uint16_t semitone[12] = {4096, 4340, 4598, 4871, 5161, 5468, 5793, 6137, 6502, 6889, 7298, 7732};
    if (size < 8u + 0x820u || rd32(file) != 8u || memcmp(file + 8, "pBAV", 4) != 0) return 0;
    const uint32_t body = rd32(file + 4);
    const uint8_t* vh = file + 8;
    const uint32_t programs = rd16(vh + 18), samples = rd16(vh + 22);
    const uint32_t offsets = 0x820u + 512u * programs;                 /* sizes of the samples / 8, entry 0 unused */
    if (body > size || programs == 0 || programs > 128u || samples > 254u || 8u + offsets + 512u > body) return 0;
    const uint8_t* program = vh + 0x20 + 16u * line[0];
    if (line[0] >= 128u || line[1] >= program[0] || line[1] >= 16u) return 0;
    uint32_t packed = 0;                                                /* the tones of the empty programs are not stored */
    for (uint32_t p = 0; p < line[0]; ++p) packed += vh[0x20 + 16u * p] != 0;
    if (packed >= programs) return 0;
    const uint8_t* tone = vh + 0x820 + 512u * packed + 32u * line[1];
    const uint32_t vag = rd16(tone + 22);
    if (vag == 0 || vag > samples) return 0;
    uint32_t start = 0;
    for (uint32_t i = 1; i < vag; ++i) start += 8u * rd16(vh + offsets + 2u * i);
    out->offset = start;
    out->size = 8u * rd16(vh + offsets + 2u * vag);
    if (out->size == 0 || ((out->offset | out->size) & 15u) || out->offset + out->size > size - body) return 0;
    const int note = (int)line[2] - (int)tone[4];                       /* semitones from the recorded pitch */
    if (note < -48 || note > 23) return 0;
    const uint32_t up = (uint32_t)(note + 48);
    out->pitch = (uint16_t)(((uint32_t)semitone[up % 12u] << (up / 12u)) >> 4);
    out->adsr_lo = rd16(tone + 16);
    out->adsr_hi = rd16(tone + 18);
    out->volume = line[3];
    out->tone_volume = (uint8_t)((uint32_t)program[1] * tone[2] / 127u);
    return 1;
}

int ex2_victory(const Ex2Disc* disc, uint32_t ex2_id, Ex2Victory* out, const char** reason) {
    static const char hex[] = "0123456789ABCDEF";
    const uint8_t *exe, *file;
    uint32_t exe_size, size;
    char path[] = "PLWSND/P00W.PAC";
    memset(out, 0, sizeof(*out));
    *reason = "";
    if (!disc || ex2_id > 0x1Eu) { *reason = "id"; return 0; }
    path[8] = hex[(ex2_id >> 4) & 15];
    path[9] = hex[ex2_id & 15];
    if (!ex2_find_file(disc, EX2_EXE, &exe, &exe_size)) { *reason = "exe"; return 0; }
    if (!ex2_find_file(disc, path, &file, &size) || size < 0x1000u) { *reason = "victory bank"; return 0; }
    const uint8_t* cell = exe_ptr(exe, exe_size, EX2_VOICE_TABLE + 4u * (ex2_id + 0x1Fu), 4);
    if (!cell) { *reason = "victory table"; return 0; }
    const uint32_t first = rd32(cell);
    for (uint32_t i = 0;; ++i) {
        const uint8_t* line = exe_ptr(exe, exe_size, first + 4u * i, 4);
        if (!line) { *reason = "victory lines"; return 0; }
        if (line[0] == 0xFFu) break;
        if (i == EX2_VICTORY_LINES_MAX || !vab_sample(file, size, line, &out->line[i])) {
            out->nlines = 0;
            *reason = "victory line";
            return 0;
        }
        out->nlines = i + 1u;
    }
    if (out->nlines == 0) { *reason = "victory line count"; return 0; }
    out->body = file + rd32(file + 4);
    out->body_size = (size - rd32(file + 4)) & ~15u;
    return 1;
}

int ex2_effect(const Ex2Disc* disc, uint32_t index, const uint8_t** body, Ex2Sample* out, const char** reason) {
    const uint8_t *exe, *file;
    uint32_t exe_size, size;
    memset(out, 0, sizeof(*out));
    *reason = "";
    if (!disc || index >= EX2_EFFECTS) { *reason = "index"; return 0; }
    if (!ex2_find_file(disc, EX2_EXE, &exe, &exe_size)) { *reason = "exe"; return 0; }
    if (!ex2_find_file(disc, "SND3/PLAY.PAC", &file, &size)) { *reason = "effect bank"; return 0; }
    const uint8_t* line = exe_ptr(exe, exe_size, EX2_EFFECT_TABLE + 4u * index, 4);
    if (!line || line[3] == 0 || !vab_sample(file, size, line, out)) { *reason = "effect line"; return 0; }
    *body = file + rd32(file + 4);
    return 1;
}

/* Points of each damage level by rank: 34-byte rows, the first two bytes are the dizzy points. */
#define EX2_DAMAGE_TABLE 0x801D83E8u
#define EX2_DAMAGE_ROW   34u

#define FAIL(why) do { *reason = (why); goto done; } while (0)

int ex2_build_pac(const Ex2Disc* disc, uint32_t ex2_id, uint32_t costume, const Ex2Slot* slot,
                  Ex2Pac* out, const char** reason) {
    const uint8_t *exe, *pac, *kao;
    uint32_t exe_size, pac_size, kao_size;
    Mesh mesh;
    Part parts[A_PARTS_MAX];
    Buf body = {0}, mesh_bytes = {0}, final = {0}, bank0 = {0}, hit6 = {0}, hit7 = {0};
    SkinList skin = {0};
    PoseSet poses;
    int with_bank = 0;
    memset(&poses, 0, sizeof(poses));
    int ok = 1, result = 0;
    memset(&mesh, 0, sizeof(mesh));
    memset(parts, 0, sizeof(parts));
    memset(out, 0, sizeof(*out));
    *reason = "";
    if (costume > 2 || slot->bones < A_ANIM_BONES || slot->bones > 23) FAIL("slot");
    if (!ex2_find_file(disc, EX2_EXE, &exe, &exe_size)) FAIL("exe");

    uint32_t pair = 0;                           /* index into k_mappings + 1, 0 = pair without moves */
    for (uint32_t m = 0; m < sizeof(k_mappings) / sizeof(k_mappings[0]); ++m)
        if (k_mappings[m].ex2 == ex2_id && k_mappings[m].slot == slot->id) pair = m + 1;

    const uint8_t* levels = exe_ptr(exe, exe_size, EX2_DAMAGE_TABLE, EX2_DAMAGE_LEVELS * EX2_DAMAGE_ROW);
    if (!levels) FAIL("damage table");
    for (uint32_t l = 0; l < EX2_DAMAGE_LEVELS; ++l)
        memcpy(out->level_points[l], levels + l * EX2_DAMAGE_ROW + 2u, EX2_DAMAGE_RANKS);

    /* skeleton: the 19 animated bones are the same in every fighter; the extra ones (weapons, hair) may differ, and
     * then the PAC carries the fighter's own children table (own_tree) */
    const uint8_t* sk = exe_ptr(exe, exe_size, EX2_SKELETONS + 12 * ex2_id, 12);
    if (!sk) FAIL("skeleton");
    const uint32_t bones = rd32(sk + 8) & 0xFFu;
    if (bones < A_ANIM_BONES || bones > slot->bones) FAIL("skeleton");
    const uint8_t* offs = exe_ptr(exe, exe_size, rd32(sk), 6 * bones);
    const uint8_t* kids = exe_ptr(exe, exe_size, rd32(sk + 4), 8 * bones);
    if (!offs || !kids) FAIL("skeleton");
    uint8_t parent[32];
    memset(parent, 0xFF, sizeof(parent));
    for (uint32_t b = 0; b < bones; ++b)
        for (uint32_t k = 0; k < kids[8 * b] && k < 7; ++k)
            if (kids[8 * b + 1 + k] < bones) parent[kids[8 * b + 1 + k]] = (uint8_t)b;
    const int own_tree = bones != slot->bones || memcmp(parent, slot->parent, bones) != 0;
    if (memcmp(parent, slot->parent, A_ANIM_BONES) != 0) FAIL("hierarchy");
    for (uint32_t b = 1; b < bones; ++b)
        if (parent[b] == 0xFF || parent[b] >= b) FAIL("hierarchy");
    const uint32_t nparts = own_tree && slot->parts > A_PARTS ? slot->parts : A_PARTS;
    if (nparts > A_PARTS_MAX) FAIL("part count");

    /* files */
    char path[40];
    const uint8_t* kao_ptr = exe_ptr(exe, exe_size, EX2_KAO_TABLE + 4 * ex2_id, 4);
    const uint8_t* kao_name = kao_ptr ? exe_ptr(exe, exe_size, rd32(kao_ptr), 24) : NULL;
    if (!kao_name || !memchr(kao_name, 0, 24)) FAIL("kao name");
    static const char hex[] = "0123456789ABCDEF";
    memcpy(path, "PL/P00X.PAC", 12);
    path[4] = hex[(ex2_id >> 4) & 15];
    path[5] = hex[ex2_id & 15];
    if (!ex2_find_file(disc, path, &pac, &pac_size)) FAIL("pac");
    if (!ex2_find_file(disc, (const char*)kao_name, &kao, &kao_size) || kao_size != EX2_KAO_SIZE) FAIL("kao");

    /* pose of the joint skin: the fighter's own stance */
    int rot[32][3];
    Mat mats[32];
    memset(rot, 0, sizeof(rot));                 /* the extra bones have no angles in the poses */
    if (!stance_pose(pac, pac_size, pair ? k_mappings[pair - 1].stance : 0x300, rot)) FAIL("stance");
    for (uint32_t b = 0; b < bones; ++b) {
        double t[3] = {0, 0, 0};
        if (b) for (int c = 0; c < 3; ++c) t[c] = (double)((rds16(offs + 6 * b + 2 * c) * 15) >> 7);
        Mat m;
        bone_matrix(rot[b][0], rot[b][1], rot[b][2], t, m);
        if (b) mat_mul(mats[parent[b]], m, mats[b]);
        else memcpy(mats[0], m, sizeof(Mat));
    }

    /* mesh: parts 1..19 from the EX2 parts 3..21, then the joint skin */
    if (!decode_mesh(pac, pac_size, &mesh) || mesh.nparts < A_PARTS + EX2_PART_SHIFT) FAIL("mesh");
    if (slot->bone_part[1] != 0) FAIL("part table");
    for (uint32_t k = 1; k < nparts && k + EX2_PART_SHIFT < mesh.nparts; ++k) {
        Part* src = &mesh.parts[k + EX2_PART_SHIFT];
        for (uint32_t i = 0; i < src->n; ++i) {
            Poly* p = part_add(&parts[k]);
            if (!p) FAIL("memory");
            *p = src->p[i];
        }
    }
    for (uint32_t i = 0; i < mesh.nskin; ++i) {
        const SkinPoly* s = &mesh.skin[i];
        uint32_t target = 0xFF;
        int best_none = 2, best_depth = 99;
        for (int k = 0; k < 3; ++k) {            /* parent first; a bone without part yields */
            const uint32_t b = s->bone[k];
            if (b >= bones) FAIL("skin bone");
            const int none = slot->bone_part[b] == 0xFF, d = depth_of(parent, b);
            if (none < best_none || (none == best_none && (d < best_depth || (d == best_depth && b < target)))) {
                target = b; best_none = none; best_depth = d;
            }
        }
        if (slot->bone_part[target] == 0xFF || slot->bone_part[target] >= A_PARTS) FAIL("skin target");
        Mat to_t;
        mat_inverse(mats[target], to_t);
        Poly* p = part_add(&parts[slot->bone_part[target]]);
        if (!p) FAIL("memory");
        p->code = 0x34;
        p->n = 3;
        p->pal = s->pal;
        p->target = (uint8_t)target;
        for (int k = 0; k < 3; ++k) {
            Mat m;
            mat_mul(to_t, mats[s->bone[k]], m);
            mat_apply(m, s->v[k], p->v[k]);
            p->dyn[k] = s->bone[k] != target;
            p->src[k] = s->bone[k];
            memcpy(p->sp[k], s->v[k], sizeof(p->sp[k]));
            p->uv[k][0] = s->uv[k][0];
            p->uv[k][1] = s->uv[k][1];
        }
    }
    if (ex2_id == 0x1E || ex2_id == 0x00) {      /* pieces the EX2 overlay builds, as skin (ex2_extra_cloth.py) */
        const int hayate = ex2_id == 0x1E;
        const Ex2Link* links = hayate ? ex2_links_hayate : ex2_links_kairi;
        ClothQuad quads[CLOTH_MAX_QUADS];
        const uint8_t* ovl;
        uint32_t ovl_size;
        memset(quads, 0, sizeof(quads));
        if (!ex2_find_file(disc, hayate ? "OVL/PL1E_1.OVL" : "OVL/PL00_1.OVL", &ovl, &ovl_size)) FAIL("overlay");
        const uint32_t nq = hayate ? hayate_cloth(pac, pac_size, ovl, ovl_size, offs, quads)
                                   : kairi_cloth(pac, pac_size, ovl, ovl_size, quads);
        if (!nq) FAIL("cloth");
        for (uint32_t l = 0; l < (hayate ? EX2_LINKS_HAYATE : EX2_LINKS_KAIRI); ++l) {
            const int16_t* r = links[l].rest;
            const double t[3] = {r[3], r[4], r[5]};
            Mat m;
            bone_matrix(r[0], r[1], r[2], t, m);
            mat_mul(mats[links[l].head], m, mats[EX2_LINK_FIRST + l]);
        }
        for (uint32_t i = 0; i < nq; ++i) {
            const ClothQuad* c = &quads[i];
            Poly* p = part_add(&parts[slot->bone_part[c->target]]);
            if (!p) FAIL("memory");
            Mat to_t;
            mat_inverse(mats[c->target], to_t);
            p->code = 0x3C;
            p->n = 4;
            p->pal = c->pal;
            p->target = c->target;
            memcpy(p->uv, c->uv, sizeof(p->uv));
            for (int k = 0; k < 4; ++k) {
                Mat m;
                mat_mul(to_t, mats[c->bone[k]], m);
                mat_apply(m, c->v[k], p->v[k]);
                p->dyn[k] = c->bone[k] != c->target;
                p->src[k] = c->bone[k];
                memcpy(p->sp[k], c->v[k], sizeof(p->sp[k]));
            }
        }
    }
    for (uint32_t k = 0; k < nparts; ++k) {
        if (!finish_part(&parts[k], &ok)) FAIL("memory");
        for (uint32_t i = 0; i < parts[k].n; ++i) {        /* bind normal of moving vertices, in their bone */
            Poly* p = &parts[k].p[i];
            for (int v = 0; v < p->n; ++v) {
                if (!p->dyn[v]) continue;
                Mat inv, m;
                mat_inverse(mats[p->src[v]], inv);
                mat_mul(inv, mats[p->target], m);
                for (int c = 0; c < 3; ++c)
                    p->sn[v][c] = m[c][0] * p->in[v][0] + m[c][1] * p->in[v][1] + m[c][2] * p->in[v][2];
            }
        }
        merge_pairs(&parts[k]);
        out->polygons += parts[k].n;
    }
    if (!ok) FAIL("coordinate range");
    uint32_t packets = 0;
    if (!encode_parts(parts, nparts, &mesh_bytes, &packets, &skin, &ok) || !ok) FAIL("encode");
    out->packet_extra = pair ? k_mappings[pair - 1].packet_extra : 0;
    if (packets > A_PACKET_ROOM + out->packet_extra) FAIL("packet room");

    /* slot PAC sections */
    if (slot->pac_size < 4 * A_SECTIONS || rd32(slot->pac) != 4 * A_SECTIONS) FAIL("slot pac");
    uint32_t so[A_SECTIONS + 1];
    for (uint32_t i = 0; i < A_SECTIONS; ++i) so[i] = rd32(slot->pac + 4 * i);
    so[A_SECTIONS] = slot->pac_size;
    for (uint32_t i = 0; i < A_SECTIONS; ++i)
        if (so[i] >= so[i + 1]) FAIL("slot pac");

    /* animation bank: only for a known (EX2 fighter, slot) pair */
    if (pair) {
        const uint32_t m = pair - 1;
        const uint8_t* common = NULL;
        uint32_t common_size = 0;
        if (k_mappings[m].common && !ex2_find_file(disc, EX2_COMMON_BANK, &common, &common_size)) FAIL("common bank");
        uint32_t b0, b1;
        if (!ex2_section(pac, pac_size, 3, &b0, &b1)) FAIL("anim bank");
        uint16_t src_of[0x400];
        uint16_t late_id[EX2_EXTRA_IDS];
        uint32_t nlate = 0;
        if (!build_bank(slot->pac, slot->pac_size, so[0], pac, pac_size, b0, k_mappings[m].pairs,
                        k_mappings[m].n, k_mappings[m].splits, k_mappings[m].nsplits, k_mappings[m].throw_anims,
                        k_mappings[m].extras, k_mappings[m].nextras, k_mappings[m].special_anims,
                        k_mappings[m].super_anims, common, common_size, &bank0, &poses,
                        out, src_of, late_id, &nlate))
            FAIL("anim bank");
        if (k_mappings[m].own_hits) {
            if (!build_own_hits(pac, pac_size, src_of, k_mappings[m].levels, k_mappings[m].nlevels, &hit6, &hit7)) FAIL("hit data");
        } else if (!build_hits(slot->pac, so, pac, pac_size, src_of, k_mappings[m].throw_recs, late_id, nlate,
                        k_mappings[m].nextras_last, k_mappings[m].special_recs, k_mappings[m].super_recs, k_mappings[m].hold_recs, out, &hit6, &hit7))
            FAIL("hit data");
        with_bank = 1;
    }

    /* costume TIM: slot header, KAO page and the costume's 16 palettes */
    const uint8_t* tpl = slot->pac + so[3];
    const uint32_t clut_len = rd32(tpl + 8), img = 8 + clut_len;
    if (clut_len != 12 + 512 || so[4] - so[3] < img + 12 + 0x8000 ||
        (uint32_t)rd16(tpl + img + 8) * 2 * rd16(tpl + img + 10) != 0x8000)
        FAIL("slot tim");
    uint8_t* tim = (uint8_t*)malloc(img + 12 + 0x8000);
    if (!tim) FAIL("memory");
    memcpy(tim, tpl, img + 12);
    memcpy(tim + 20, kao + EX2_KAO_SET0 + 0x200 * costume, 512);
    memcpy(tim + img + 12, kao, 0x8000);

    /* layout: resident sections, skeleton, then what goes to VRAM */
    uint32_t table[A_SECTIONS];
    const uint32_t head = 4 * A_SECTIONS;
    for (uint32_t i = 0; i < sizeof(k_resident); ++i) {
        const uint32_t s = k_resident[i];
        table[s] = head + body.n;
        if (s == 1) buf_put(&body, mesh_bytes.p, mesh_bytes.n);
        else if (s == 0 && with_bank) buf_put(&body, bank0.p, bank0.n);
        else if (s == 6 && with_bank) buf_put(&body, hit6.p, hit6.n);
        else if (s == 7 && with_bank) buf_put(&body, hit7.p, hit7.n);
        else buf_put(&body, slot->pac + so[s], so[s + 1] - so[s]);
        buf_pad4(&body);
    }
    out->skeleton = head + body.n;
    buf_put(&body, offs, 6 * bones);
    if (own_tree) {                              /* the slot's spare bones: no length, no parent (never reached) */
        static const uint8_t none[8];
        for (uint32_t b = bones; b < slot->bones; ++b) buf_put(&body, none, 6);
        buf_pad4(&body);
        out->tree = head + body.n;
        for (uint32_t b = 0; b < slot->bones; ++b) {
            const uint8_t* row = b < bones ? kids + 8 * b : none;
            if (row[0] > 7) FAIL("children");
            for (uint32_t k = 0; k < row[0]; ++k)
                if (row[1 + k] >= bones) FAIL("children");
            buf_put(&body, row, 1u + row[0]);
            buf_put(&body, none, 7u - row[0]);
        }
    }
    buf_pad4(&body);
    out->resident = head + body.n;
    for (uint32_t i = 0; i < sizeof(k_transient); ++i) {
        const uint32_t s = k_transient[i];
        if (s == 9 || s == 10) { table[s] = table[3]; continue; }
        table[s] = head + body.n;
        if (s == 3) buf_put(&body, tim, img + 12 + 0x8000);
        else if (s == 4 && pair && k_mappings[pair - 1].ball) {
            uint8_t* ball = ball_sprite_section(slot->pac + so[4], so[5] - so[4], kao);
            if (!ball) { free(tim); FAIL("ball sprite"); }
            buf_put(&body, ball, so[5] - so[4]);
            free(ball);
        }
        else buf_put(&body, slot->pac + so[s], so[s + 1] - so[s]);
        buf_pad4(&body);
    }
    free(tim);
    for (uint32_t i = 0; i < A_SECTIONS; ++i) buf_u32(&final, table[i]);
    buf_put(&final, body.p, body.n);
    if (body.fail || final.fail) FAIL("memory");
    if (final.n > A_PAC_MAX) FAIL("pac size");
    if (out->resident > A_RESIDENT_MAX) FAIL("resident size");
    /* fighter setup (0x80163CB0) draws in section 3 once it is in VRAM: as
     * much room as the slot leaves between its sections 3 and 6 */
    if (table[3] + (so[6] - so[3]) + out->packet_extra > A_RESIDENT_MAX) FAIL("work area");
    for (uint32_t i = 0; i < skin.n; ++i) {
        skin.v[i].pos += table[1];
        skin.v[i].norm += table[1];
    }
    if (with_bank) {
        out->stage += table[0];
        out->poses = poses.bytes.p;
        out->pose_off = poses.off;
        out->npose = poses.n;
        poses.bytes.p = NULL;
        poses.off = NULL;
    }
    out->data = final.p;
    out->size = final.n;
    out->skin = skin.v;
    out->nskin = skin.n;
    skin.v = NULL;
    final.p = NULL;
    result = 1;
done:
    for (uint32_t k = 0; k < A_PARTS_MAX; ++k) free(parts[k].p);
    mesh_free(&mesh);
    free(body.p);
    free(mesh_bytes.p);
    free(final.p);
    free(skin.v);
    free(skin.part);
    free(bank0.p);
    free(hit6.p);
    free(hit7.p);
    free(poses.bytes.p);
    free(poses.off);
    free(poses.hash);
    if (!result) { uint32_t keep = out->polygons; memset(out, 0, sizeof(*out)); out->polygons = keep; }
    return result;
}

/* ------------------------------------------------------------------ one move for a stock fighter */

static uint32_t turn_cost(const int a[3], const int b[3]) {
    uint32_t sum = 0;
    for (int k = 0; k < 3; k += 2) sum += (uint32_t)abs((int)((uint32_t)(b[k] - a[k] + 0x800) & 0xFFFu) - 0x800);
    return sum;
}

static void bone_turn(const uint8_t* o, int r[3]) {
    r[0] = ((o[0] >> 5) << 8 | o[1]) << 1;
    r[1] = ((o[0] >> 2 & 7) << 8 | o[2]) << 1;
    r[2] = ((o[0] & 3) << 8 | o[3]) << 2;
}

/* Poses of several frames: between two of them both engines move each angle on its own, but EX2 first takes, bone by bone, the
 * form of the turn that is nearer (0x8013F280; x + 180, 180 - y, z + 180 is the same turn). The alpha does not, and the bone went
 * the long way round: the choice is made here, in the poses. Reference: short_turns in tools/ex2_patch.py. */
static void short_turns(AnimFrame* f, uint32_t n) {
    for (uint32_t k = 1; k < n; ++k)
        for (uint32_t i = 0; i < A_ANIM_BONES; ++i) {
            uint8_t* o = f[k].pose + f[k].len - 4 * (A_ANIM_BONES - i);
            int was[3], turn[3];
            bone_turn(f[k - 1].pose + f[k - 1].len - 4 * (A_ANIM_BONES - i), was);
            bone_turn(o, turn);
            const int other[3] = {(turn[0] + 0x800) & 0xFFF, (0x800 - turn[1]) & 0xFFF, (turn[2] + 0x800) & 0xFFF};
            if (turn_cost(was, other) >= turn_cost(was, turn)) continue;
            const int x = other[0] >> 1, y = other[1] >> 1, z = other[2] >> 2;
            o[0] = (uint8_t)((x >> 8) << 5 | (y >> 8) << 2 | z >> 8);
            o[1] = (uint8_t)x; o[2] = (uint8_t)y; o[3] = (uint8_t)z;
        }
}

static int move_slot(const uint8_t (*map)[2], uint32_t n, uint8_t ex2, uint8_t* slot) {
    for (uint32_t i = 0; i < n; ++i)
        if (map[i][0] == ex2) { *slot = map[i][1]; return 1; }
    return 0;
}

int ex2_move_build(const Ex2Disc* disc, const Ex2MoveSpec* spec, Ex2Move* out) {
    char path[16];
    const uint8_t* pac = NULL;
    uint32_t size = 0, bank = 0, bank_end = 0, s0 = 0, e0 = 0, s1 = 0, e1 = 0;
    Buf b = {0}, held = {0};                                /* held: the poses that go to the rooms */
    AnimFrame* frames = NULL;
    EntryTable* entries = NULL;
    uint32_t first[8], room = 0, room_at = 0;
    int ok = 0;
    memset(out, 0, sizeof(*out));
    snprintf(path, sizeof(path), "PL/P%02XX.PAC", (unsigned)spec->ex2_id);
    if (spec->nanims > 8 || spec->nrooms > EX2_MOVE_ROOMS || !ex2_find_file(disc, path, &pac, &size) || !ex2_section(pac, size, 3, &bank, &bank_end) ||
        !ex2_section(pac, size, 0, &s0, &e0) || !ex2_section(pac, size, 1, &s1, &e1) || e0 - s0 < H_SEC6_SIZE)
        return 0;
    frames = (AnimFrame*)malloc(sizeof(AnimFrame) * A_MAX_FRAMES * (spec->nanims ? spec->nanims : 1));
    entries = (EntryTable*)malloc(sizeof(EntryTable));
    if (!frames || !entries || !entry_table(pac + s1, e1 - s1, entries)) goto done;

    uint32_t count[8];
    for (uint32_t i = 0; i < spec->nanims; ++i) {            /* records, the pose words filled in below */
        const uint32_t slot = bank + 4 * (spec->anims[i] - 0x300u);
        uint32_t end = 0, target = 0;
        AnimFrame* f = frames + A_MAX_FRAMES * i;
        if (slot + 4 > size) goto done;
        const uint32_t off = rd32(pac + slot);
        count[i] = ex2_anim_frames(pac, size, bank, (int32_t)off, f, &end, &target);
        if (!count[i] || end > 1) goto done;
        if (pac[bank + off + 4] & 2) short_turns(f, count[i]);
        first[i] = b.n + 8;
        buf_put(&b, pac + bank + off, 8);
        for (uint32_t k = 0; k < count[i]; ++k) {
            const uint8_t x[2] = {f[k].hands, 0};
            buf_u16(&b, f[k].dur);
            buf_put(&b, x, 2);
            buf_u32(&b, 0);
        }
        buf_u32(&b, 0);
        buf_u32(&b, A_TERM_STOP | end);
    }
    for (uint32_t i = 0; i < spec->nanims; ++i) {
        const AnimFrame* f = frames + A_MAX_FRAMES * i;
        const int keyed = !b.fail && (b.p[first[i] - 4] & 2);
        for (uint32_t k = 0; k < count[i]; ++k) {
            const uint32_t p = first[i] + 8 * k + 4;
            while (room < spec->nrooms && room_at + f[k].len > spec->rooms[room][1]) {
                buf_pad4(&held);
                out->room_bytes[room++] = (room_at + 3u) & ~3u;
                room_at = 0;
            }
            const int apart = room < spec->nrooms;
            uint32_t word = apart ? spec->rooms[room][0] + room_at : spec->at + b.n;
            /* With poses of several frames the engine takes bit 27 for the end (0x80117084), and a place before the bank has it:
             * read the pose through the RAM's mirror. */
            if (keyed && (word & A_TERM_STOP)) word += 0x200000u;
            if (b.fail) goto done;
            for (uint32_t j = 0; j < 4; ++j) b.p[p + j] = (uint8_t)(word >> (8 * j));
            buf_put(apart ? &held : &b, f[k].pose, f[k].len);
            if (apart) room_at += f[k].len;
        }
    }
    if (room < spec->nrooms) out->room_bytes[room] = (room_at + 3u) & ~3u;
    buf_pad4(&held);
    for (uint32_t i = 0; i < spec->nanims + spec->naliases; ++i) {
        const uint32_t id = i < spec->nanims ? spec->anims[i] : spec->aliases[i - spec->nanims], length = entries->len[id];
        uint8_t head[13];
        if (!length) continue;
        memcpy(head, pac + s1 + entries->off[id], 13);
        for (uint32_t k = 0; k < 13; ++k) {
            if (head[k] == H_NONE) continue;
            if (!(k < 3 ? move_slot(spec->records, spec->nrecords, head[k], &head[k])
                : k < 9 ? move_slot(spec->spheres, spec->nspheres, head[k], &head[k])
                        : move_slot(spec->bodies, spec->nbodies, head[k], &head[k]))) goto done;
        }
        buf_put(&b, head, 13);
        buf_put(&b, pac + s1 + entries->off[id] + 13, length - 13);
    }
    buf_pad4(&b);
    const uint32_t data = b.n;
    for (uint32_t i = 0; i < spec->nrecords; ++i) {
        uint8_t rec[H_REC_SIZE];
        memcpy(rec, pac + s0 + H_REC_OFF + H_REC_SIZE * spec->records[i][0], sizeof(rec));
        if (!hit_translate(rec, 0, 0, 0)) goto done;
        if (spec->levels[i] != EX2_LEVEL_KEEP) rec[1] = spec->levels[i];
        buf_put(&b, rec, sizeof(rec));
    }
    for (uint32_t i = 0; i < spec->nspheres; ++i)
        buf_put(&b, pac + s0 + H_ATK_OFF + H_SPHERE_SIZE * spec->spheres[i][0], H_SPHERE_SIZE);
    for (uint32_t i = 0; i < spec->nbodies; ++i)
        buf_put(&b, pac + s0 + H_XBODY_OFF + H_SPHERE_SIZE * spec->bodies[i][0], H_SPHERE_SIZE);
    const uint32_t hits_end = b.n;
    buf_put(&b, held.p, held.n);
    if (b.fail || held.fail) goto done;
    out->data = b.p;
    out->size = data;
    out->hits = b.p + data;
    out->hits_size = hits_end - data;
    out->rooms = b.p + hits_end;
    b.p = NULL;
    ok = 1;
done:
    free(b.p);
    free(held.p);
    free(frames);
    free(entries);
    return ok;
}

void ex2_move_free(Ex2Move* move) {
    free(move->data);
    memset(move, 0, sizeof(*move));
}
