/* EX2 Plus fighter -> EX Plus Alpha fighter PAC. C port of
 * tools/model_view2/ex2_to_alpha.py; the tool's docstring explains every
 * decision (part mapping, joint skin, recomputed normals, texture, layout).
 * Keep both in step: `python tools/model_view2/ex2_to_alpha.py --out DIR`
 * writes the reference bytes that this file must reproduce. */
#include "ex2_fighter.h"

#include <math.h>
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
#define EX2_STANCE_INDEX 0u        /* id 0x300 */

#define A_SECTIONS       11u
#define A_PARTS          20u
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

/* ------------------------------------------------------------------ animation (stance pose) */

static int stance_pose(const uint8_t* pac, uint32_t size, int rot[A_ANIM_BONES][3]) {
    uint32_t s0, s1;
    if (!ex2_section(pac, size, 3, &s0, &s1)) return 0;
    const uint32_t bank = s0, off = rd32(pac + bank + 4 * EX2_STANCE_INDEX);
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

static int encode_parts(Part* parts, Buf* out, uint32_t* packets, SkinList* skin, int* ok) {
    Buf blobs[A_PARTS];
    memset(blobs, 0, sizeof(blobs));
    *packets = 4 * A_PARTS;
    for (uint32_t pi = 0; pi < A_PARTS; ++pi) {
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
    uint32_t pos = 4 * A_PARTS, start[A_PARTS];
    for (uint32_t pi = 0; pi < A_PARTS; ++pi) {
        buf_u32(out, pos / 4);
        start[pi] = pos;
        pos += blobs[pi].n;
    }
    for (uint32_t i = 0; i < skin->n; ++i) {
        skin->v[i].pos += start[skin->part[i]];
        skin->v[i].norm += start[skin->part[i]];
    }
    int good = !out->fail;
    for (uint32_t pi = 0; pi < A_PARTS; ++pi) {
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
    memset(pac, 0, sizeof(*pac));
}

#define FAIL(why) do { *reason = (why); goto done; } while (0)

int ex2_build_pac(const Ex2Disc* disc, uint32_t ex2_id, uint32_t costume, const Ex2Slot* slot,
                  Ex2Pac* out, const char** reason) {
    const uint8_t *exe, *pac, *kao;
    uint32_t exe_size, pac_size, kao_size;
    Mesh mesh;
    Part parts[A_PARTS];
    Buf body = {0}, mesh_bytes = {0}, final = {0};
    SkinList skin = {0};
    int ok = 1, result = 0;
    memset(&mesh, 0, sizeof(mesh));
    memset(parts, 0, sizeof(parts));
    memset(out, 0, sizeof(*out));
    *reason = "";
    if (costume > 2 || slot->bones != A_ANIM_BONES) FAIL("slot");
    if (!ex2_find_file(disc, EX2_EXE, &exe, &exe_size)) FAIL("exe");

    /* skeleton: same hierarchy as the slot */
    const uint8_t* sk = exe_ptr(exe, exe_size, EX2_SKELETONS + 12 * ex2_id, 12);
    if (!sk || (rd32(sk + 8) & 0xFFu) != slot->bones) FAIL("skeleton");
    const uint8_t* offs = exe_ptr(exe, exe_size, rd32(sk), 6 * slot->bones);
    const uint8_t* kids = exe_ptr(exe, exe_size, rd32(sk + 4), 8 * slot->bones);
    if (!offs || !kids) FAIL("skeleton");
    uint8_t parent[32];
    memset(parent, 0xFF, sizeof(parent));
    for (uint32_t b = 0; b < slot->bones; ++b)
        for (uint32_t k = 0; k < kids[8 * b] && k < 7; ++k)
            if (kids[8 * b + 1 + k] < slot->bones) parent[kids[8 * b + 1 + k]] = (uint8_t)b;
    if (memcmp(parent, slot->parent, slot->bones) != 0) FAIL("hierarchy");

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
    int rot[A_ANIM_BONES][3];
    Mat mats[A_ANIM_BONES];
    if (!stance_pose(pac, pac_size, rot)) FAIL("stance");
    for (uint32_t b = 0; b < slot->bones; ++b) {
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
    for (uint32_t k = 1; k < A_PARTS; ++k) {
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
            if (b >= slot->bones) FAIL("skin bone");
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
    for (uint32_t k = 0; k < A_PARTS; ++k) {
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
    if (!encode_parts(parts, &mesh_bytes, &packets, &skin, &ok) || !ok) FAIL("encode");
    if (packets > A_PACKET_ROOM) FAIL("packet room");

    /* slot PAC sections */
    if (slot->pac_size < 4 * A_SECTIONS || rd32(slot->pac) != 4 * A_SECTIONS) FAIL("slot pac");
    uint32_t so[A_SECTIONS + 1];
    for (uint32_t i = 0; i < A_SECTIONS; ++i) so[i] = rd32(slot->pac + 4 * i);
    so[A_SECTIONS] = slot->pac_size;
    for (uint32_t i = 0; i < A_SECTIONS; ++i)
        if (so[i] >= so[i + 1]) FAIL("slot pac");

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
        else buf_put(&body, slot->pac + so[s], so[s + 1] - so[s]);
        buf_pad4(&body);
    }
    out->skeleton = head + body.n;
    buf_put(&body, offs, 6 * slot->bones);
    buf_pad4(&body);
    out->resident = head + body.n;
    for (uint32_t i = 0; i < sizeof(k_transient); ++i) {
        const uint32_t s = k_transient[i];
        if (s == 9 || s == 10) { table[s] = table[3]; continue; }
        table[s] = head + body.n;
        if (s == 3) buf_put(&body, tim, img + 12 + 0x8000);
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
    if (table[3] + (so[6] - so[3]) > A_RESIDENT_MAX) FAIL("work area");
    for (uint32_t i = 0; i < skin.n; ++i) {
        skin.v[i].pos += table[1];
        skin.v[i].norm += table[1];
    }
    out->data = final.p;
    out->size = final.n;
    out->skin = skin.v;
    out->nskin = skin.n;
    skin.v = NULL;
    final.p = NULL;
    result = 1;
done:
    for (uint32_t k = 0; k < A_PARTS; ++k) free(parts[k].p);
    mesh_free(&mesh);
    free(body.p);
    free(mesh_bytes.p);
    free(final.p);
    free(skin.v);
    free(skin.part);
    if (!result) { uint32_t keep = out->polygons; memset(out, 0, sizeof(*out)); out->polygons = keep; }
    return result;
}
