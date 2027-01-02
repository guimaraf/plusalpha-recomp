/* See ex2_patch.h and docs/PATCHES.md. Everything is written once per load, over the disc's own bytes or over ours, and checked
 * first: with any byte that is neither, nothing is written. No state is kept, so savestates carry the moves in RAM. */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "ex2_patch.h"
#include "../extra_characters/ex2/ex2_disc.h"

#include <stdlib.h>
#include <string.h>

#define EP_LISTS        0x801B7CCCu
#define EP_LIST_ROWS    16u             /* most rows of the game's own list */
#define EP_LIST_FIRST   16u             /* not 8: command_list.c recognizes its own lists by that offset */
#define EP_LIST_ROOM    0x200u
#define EP_NEW_ROWS     8u
#define EP_STACK_SKIP   0x100u
#define EP_STACK_TOP    0x801FE400u
#define EP_STACK_LOW    0x801FDC00u

static uint32_t ep_host_word(const uint8_t* p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint32_t ep_host_crc(uint32_t crc, const uint8_t* p, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) crc = cp_crc_step(crc, p[i]);
    return crc;
}

/* The EX2 tables of the recipe, read into `out`; 0 when the disc does not have the ones it was made from. */
static int ep_fill(const Ex2Patch* p, const Ex2Disc* disc, uint8_t* out) {
    uint32_t n = 0;
    for (uint32_t i = 0; i < p->nfill; ++i) {
        const Ex2PatchFill* f = &p->fill[i];
        const uint8_t* file = NULL;
        uint32_t size = 0;
        if (!ex2_find_file(disc, f->file, &file, &size) || f->src > size || f->bytes > size - f->src || f->bytes % 4u ||
            f->bytes > EX2_PATCH_FILL_MAX - n || f->word + f->bytes / 4u > p->nwords) return 0;
        memcpy(out + n, file + f->src, f->bytes);
        n += f->bytes;
    }
    return !p->nfill || ~ep_host_crc(0xFFFFFFFFu, out, n) == p->fill_crc;
}

/* Word `i` of the new block: from the recipe, or from the table the disc gave. */
static uint32_t ep_word(const Ex2Patch* p, const Ex2PatchState* s, uint32_t side, uint32_t i) {
    const uint8_t* held = s->fill;
    for (uint32_t k = 0; k < p->nfill; held += p->fill[k++].bytes)
        if (i - p->fill[k].word < p->fill[k].bytes / 4u) return ep_host_word(held + 4u * (i - p->fill[k].word));
    return p->side[side].words[i];
}

/* `still`: no step forward or back. The hip's z is two bytes in an animation's first pose and one in the others. */
static void ep_still(Ex2Move* move, uint32_t at, uint32_t nanims, uint32_t still) {
    uint32_t p = 0;
    for (uint32_t i = 0; i < nanims; ++i, p += 8u) {
        p += 8u;
        for (uint32_t k = 0; p + 8u <= move->size && (ep_host_word(move->data + p + 4u) & ~3u) != 0x08000000u; ++k, p += 8u) {
            const uint32_t pose = (ep_host_word(move->data + p + 4u) - at) & 0x1FFFFFu;     /* maybe through the RAM's mirror */
            if (pose > move->size - 6u) return;
            if (!(still >> i & 1u)) continue;
            if (k) move->data[pose + 2u] = 0;
            else move->data[pose + 4u] = move->data[pose + 5u] = 0;
        }
    }
}

/* The second fighter's part goes after the first one's in the data and in each of the hit tables. Takes both moves. */
static int ep_join(const Ex2Patch* p, Ex2Move* one, Ex2Move* two) {
    const uint32_t size = one->size + two->size, hits = one->hits_size + two->hits_size;
    const uint32_t bytes[3] = {32u, 8u, 8u}, all[3] = {p->nrecords, p->nspheres, p->nbodies};
    const uint32_t last[3] = {p->guest_records, p->guest_spheres, p->guest_bodies};
    uint32_t rooms = 0;
    for (uint32_t i = 0; i < EX2_MOVE_ROOMS; ++i) rooms += one->room_bytes[i];
    uint8_t* data = malloc(size + hits + rooms);
    if (!data || one->hits_size + two->hits_size != 32u * all[0] + 8u * (all[1] + all[2]) ||
        two->hits_size != 32u * last[0] + 8u * (last[1] + last[2])) {
        free(data);
        ex2_move_free(two);
        return 0;
    }
    memcpy(data, one->data, one->size);
    memcpy(data + one->size, two->data, two->size);
    uint8_t* out = data + size;
    const uint8_t *a = one->hits, *b = two->hits;
    for (uint32_t i = 0; i < 3; ++i) {
        const uint32_t na = bytes[i] * (all[i] - last[i]), nb = bytes[i] * last[i];
        memcpy(out, a, na);
        memcpy(out + na, b, nb);
        out += na + nb;
        a += na;
        b += nb;
    }
    if (rooms) memcpy(out, one->rooms, rooms);
    ex2_move_free(two);
    free(one->data);
    one->data = data;
    one->size = size;
    one->hits = data + size;
    one->hits_size = hits;
    one->rooms = data + size + hits;
    return 1;
}

void ex2_patch_reset(Ex2PatchState* state) {
    ex2_move_free(&state->move);
    state->failed = 0;
}

/* A move with nothing from EX2: no disc needed. */
static int ep_own(const Ex2Patch* p, Ex2Move* move) {
    const uint32_t hits = 32u * p->nrecords;
    uint8_t* data = calloc(1, p->data_bytes + hits);
    if (!data) return 0;
    for (uint32_t i = 0; i < p->own_bytes; ++i) data[i] = (uint8_t)(p->own[i / 4u] >> (8u * (i % 4u)));
    for (uint32_t i = 0; i < hits; ++i) data[p->data_bytes + i] = (uint8_t)(p->own_hits[i / 4u] >> (8u * (i % 4u)));
    memset(move, 0, sizeof(*move));
    move->data = data;
    move->size = p->data_bytes;
    move->hits = data + p->data_bytes;
    move->hits_size = hits;
    return 1;
}

/* The moves read from the EX2 disc, once per activation; 0 without the disc or when it is not what the recipe was made from. */
static int ep_move(const Ex2Patch* p, Ex2PatchState* s) {
    Ex2Disc disc = {0};
    uint8_t keep[256];
    uint32_t rooms[EX2_MOVE_ROOMS][2], room_bytes = 0;
    if (s->move.data) return 1;
    if (s->failed) return 0;
    if (p->own) return ep_own(p, &s->move);
    if (!ex2_disc_open(&disc)) {
        psx_mod_counter_add(p->count.no_disc, 1);
        return 0;
    }
    memset(keep, EX2_LEVEL_KEEP, sizeof(keep));
    for (uint32_t i = 0; i < p->nrooms && i < EX2_MOVE_ROOMS; ++i) {
        rooms[i][0] = p->rooms[i][0] - (cp_pac_base[0] + p->bank);
        rooms[i][1] = p->rooms[i][1];
    }
    const uint32_t anims = p->nanims - p->guest_anims, records = p->nrecords - p->guest_records;
    const uint32_t spheres = p->nspheres - p->guest_spheres, bodies = p->nbodies - p->guest_bodies;
    const Ex2MoveSpec spec = {p->ex2_id, p->side[0].data - (cp_pac_base[0] + p->bank), p->anims, anims,
                              p->records, records, p->spheres, spheres, keep, p->bodies, bodies,
                              p->aliases, p->naliases, (const uint32_t (*)[2])rooms, p->nrooms};
    int ok = ex2_move_build(&disc, &spec, &s->move);
    if (ok) ep_still(&s->move, spec.at, anims, p->still);
    if (ok && p->guest_anims) {
        Ex2Move guest;
        const Ex2MoveSpec second = {p->guest_id, spec.at + s->move.size, p->anims + anims, p->guest_anims,
                                    p->records + records, p->guest_records, p->spheres + spheres, p->guest_spheres, keep,
                                    p->bodies + bodies, p->guest_bodies, NULL, 0, NULL, 0};
        ok = ex2_move_build(&disc, &second, &guest);
        if (ok) ep_still(&guest, second.at, p->guest_anims, p->still >> anims);
        ok = ok && ep_join(p, &s->move, &guest);
    }
    ok = ok && s->move.size == p->data_bytes && s->move.hits_size == 32u * p->nrecords + 8u * (p->nspheres + p->nbodies);
    for (uint32_t i = 0; ok && i < p->nchanges; ++i) s->move.hits[32u * p->changes[i][0] + p->changes[i][1]] = p->changes[i][2];
    for (uint32_t i = 0; ok && i < p->nrooms; ++i) room_bytes += s->move.room_bytes[i];
    ok = ok && ep_fill(p, &disc, s->fill);
    if (!ok || ~ep_host_crc(ep_host_crc(0xFFFFFFFFu, s->move.data, s->move.size), s->move.rooms, room_bytes) != p->data_crc ||
        ~ep_host_crc(0xFFFFFFFFu, s->move.hits, s->move.hits_size) != p->hits_crc) {
        ex2_move_free(&s->move);
        s->failed = 1;
        psx_mod_counter_add(p->count.build_failed, 1);
        return 0;
    }
    return 1;
}

/* Every word of the slots is either still free (`filler`, or zero without one) or already the move's. */
static int ep_slots_ok(uint32_t address, const uint8_t* want, uint32_t slots, uint32_t slot_bytes, const uint32_t* filler) {
    for (uint32_t i = 0; i < slots * slot_bytes; i += 4) {
        const uint32_t now = psx_mod_read_word(address + i);
        if (now != ep_host_word(want + i) && now != (filler ? filler[i % slot_bytes / 4u] : 0u)) return 0;
    }
    return 1;
}

static int ep_same(uint32_t address, const uint8_t* want, uint32_t bytes) {
    for (uint32_t i = 0; i < bytes; i += 4)
        if (psx_mod_read_word(address + i) != ep_host_word(want + i)) return 0;
    return 1;
}

void ex2_patch_sheet(const Ex2Patch* p, uint32_t side) {
    Ex2Disc disc = {0};
    const uint8_t* file[4] = {0};
    uint32_t crc = 0xFFFFFFFFu;
    if (side >= 2 || !p->nsheet || p->nsheet > 4 || psx_mod_read_byte(CP_MODE) != 1u ||
        psx_mod_read_byte(CP_FIGHTER + side * CP_FIGHTER_STEP + 2u) != p->fighter) return;
    if (!ex2_disc_open(&disc)) return;
    for (uint32_t i = 0; i < p->nsheet; ++i) {
        const Ex2PatchCopy* c = &p->sheet[i];
        uint32_t size = 0;
        if (!ex2_find_file(&disc, c->file, &file[i], &size) || size < c->src + c->src_step * (c->rows - 1u) + c->bytes) return;
        for (uint32_t r = 0; r < c->rows; ++r) {
            const uint8_t* from = file[i] + c->src + c->src_step * r;
            crc = ep_host_crc(crc, from, c->bytes);
            for (uint32_t k = 0; k < c->bytes; ++k) {
                const uint8_t now = psx_mod_read_byte(cp_pac_base[side] + c->dst + c->dst_step * r + k);
                if (now && now != from[k]) return;       /* not the fighter's own sheet: somebody else is in the slot */
            }
        }
    }
    if (~crc != p->sheet_crc) return;
    for (uint32_t i = 0; i < p->nsheet; ++i) {
        const Ex2PatchCopy* c = &p->sheet[i];
        for (uint32_t r = 0; r < c->rows; ++r)
            for (uint32_t k = 0; k < c->bytes; ++k)
                psx_mod_write_byte(cp_pac_base[side] + c->dst + c->dst_step * r + k, file[i][c->src + c->src_step * r + k]);
    }
    psx_mod_counter_add(p->count.sheet, 1);
}

int ex2_patch_overlay(const Ex2Patch* p, Ex2PatchState* s, uint32_t side) {
    if (side >= 2 || !ep_move(p, s)) return 0;
    const uint32_t pac = cp_pac_base[side], base = p->side[side].base, copy = p->side[side].copy, data = p->side[side].data;
    const uint32_t (*patches)[3] = p->side[side].patches;
    /* the first animation's record makes room for the longer index: from its place or, in a PAC already patched, our copy */
    const int stock = cp_crc(pac + p->rec0, p->rec0_bytes) == p->rec0_crc;
    int ok = stock || cp_crc(copy, p->rec0_bytes) == p->rec0_crc;
    for (uint32_t i = 0; ok && i < p->npatches; ++i) {
        const uint32_t now = psx_mod_read_word(patches[i][0]);
        ok = now == patches[i][1] || now == patches[i][2];
    }
    ok = ok && ep_slots_ok(pac + p->records_at, s->move.hits, p->nrecords, 32u, p->filler) &&
         ep_slots_ok(pac + p->spheres_at, s->move.hits + 32u * p->nrecords, p->nspheres, 8u, NULL) &&
         ep_slots_ok(pac + p->bodies_at, s->move.hits + 32u * p->nrecords + 8u * p->nspheres, p->nbodies, 8u, NULL);
    const uint32_t shift = cp_pac_base[side] - cp_pac_base[0];
    const uint8_t* held = s->move.rooms;
    for (uint32_t i = 0; ok && i < p->nrooms; held += s->move.room_bytes[i++])
        ok = !p->rooms[i][2] || cp_crc(p->rooms[i][0] + shift, p->rooms[i][1]) == p->rooms[i][2] ||
             ep_same(p->rooms[i][0] + shift, held, s->move.room_bytes[i]);
    if (!ok) {
        psx_mod_counter_add(p->count.guard, 1);
        return 0;
    }
    held = s->move.rooms;
    for (uint32_t i = 0; i < p->nrooms; held += s->move.room_bytes[i++])
        for (uint32_t k = 0; k < s->move.room_bytes[i]; k += 4) psx_mod_write_code_word(p->rooms[i][0] + shift + k, ep_host_word(held + k));
    if (stock)
        for (uint32_t i = 0; i < p->rec0_bytes; i += 4) psx_mod_write_code_word(copy + i, psx_mod_read_word(pac + p->rec0 + i));
    for (uint32_t i = 0; i < p->data_bytes; i += 4) psx_mod_write_code_word(data + i, ep_host_word(s->move.data + i));
    for (uint32_t i = 0; i < p->nwords; ++i) psx_mod_write_code_word(base + 4u * i, ep_word(p, s, side, i));
    for (uint32_t i = 0; i < 32u * p->nrecords; i += 4) psx_mod_write_word(pac + p->records_at + i, ep_host_word(s->move.hits + i));
    for (uint32_t i = 0; i < 8u * p->nspheres; i += 4)
        psx_mod_write_word(pac + p->spheres_at + i, ep_host_word(s->move.hits + 32u * p->nrecords + i));
    for (uint32_t i = 0; i < 8u * p->nbodies; i += 4)
        psx_mod_write_word(pac + p->bodies_at + i, ep_host_word(s->move.hits + 32u * p->nrecords + 8u * p->nspheres + i));
    for (uint32_t i = 0; i < p->npatches; ++i) {
        if (i < p->npatches - p->nentries) psx_mod_write_word(patches[i][0], patches[i][1]);
        else psx_mod_write_code_word(patches[i][0], patches[i][1]);
    }
    psx_mod_counter_add(p->count.applied, 1);
    return 1;
}

/* --- Command List: the game draws the list from data; a copy with the new lines goes below the stack of the function that
 * draws it (command_list.c explains the place). --- */

static void ep_put_word(uint8_t* p, uint32_t v) {
    for (uint32_t i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8 * i));
}

/* The new row with the name of one the game already has (its command changed), or `nrows`. */
static uint32_t ep_same_name(const Ex2PatchRow* rows, uint32_t nrows, uint32_t name) {
    uint32_t i = 0, k;
    for (; i < nrows; ++i) {
        for (k = 0; rows[i].name[k] && psx_mod_read_byte(name + k) == (uint8_t)rows[i].name[k]; ++k) {}
        if (!rows[i].name[k] && !psx_mod_read_byte(name + k)) break;
    }
    return i;
}

void ex2_patch_list(const Ex2Patch* p, struct CPUState* cpu, const Ex2PatchRow* rows, uint32_t nrows, uint32_t nspecials) {
    const uint32_t offset = cpu->gpr[2], side = offset / CP_FIGHTER_STEP;
    const uint32_t base = (cpu->gpr[29] - EP_STACK_SKIP - EP_LIST_ROOM) & ~15u;
    uint8_t image[EP_LIST_ROOM];
    uint32_t n = 0, at = EP_LIST_FIRST, first_super = 0, where[EP_NEW_ROWS] = {0}, changed = 0;      /* `changed`: rows that stay in place */
    if (offset % CP_FIGHTER_STEP || side >= 2 || nrows > EP_NEW_ROWS || cpu->gpr[3] != 4u * p->fighter || psx_mod_read_byte(CP_MODE) != 1u) return;
    const uint32_t* entry = p->side[side].patches[p->npatches - p->nentries];
    if (psx_mod_read_word(entry[0]) != entry[1]) return;             /* the side does not have the moves */
    if (base < EP_STACK_LOW || cpu->gpr[29] > EP_STACK_TOP) return;
    const uint32_t list = psx_mod_read_word(EP_LISTS + 4u * p->fighter);
    memset(image, 0, sizeof(image));
    ep_put_word(image, base + EP_LIST_FIRST);
    for (; n < EP_LIST_ROWS && psx_mod_read_byte(list + 16u * n) != 0xFFu; ++n, at += 16) {
        if (!first_super && psx_mod_read_byte(list + 16u * n) == 1u) {
            first_super = 1;
            for (uint32_t i = 0; i < nspecials; ++i, at += 16) where[i] = at;
        }
        for (uint32_t i = 0; i < 16; i += 4) ep_put_word(image + at + i, psx_mod_read_word(list + 16u * n + i));
        const uint32_t same = ep_same_name(rows, nrows, psx_mod_read_word(list + 16u * n + 12u));
        if (same < nrows) {
            memcpy(image + at, rows[same].row, sizeof(rows[same].row));
            changed |= 1u << same;
        }
    }
    if (n == EP_LIST_ROWS || !first_super) return;
    for (uint32_t i = nspecials; i < nrows; ++i) {
        if (changed >> i & 1u) continue;
        where[i] = at;
        at += 16;
    }
    for (uint32_t i = 0; i < 16; i += 4) ep_put_word(image + at + i, psx_mod_read_word(list + 16u * n + i));     /* the end row */
    at += 16;
    for (uint32_t i = 0; i < nrows; ++i) {
        const uint32_t length = (uint32_t)strlen(rows[i].name) + 1;
        if (changed >> i & 1u) continue;
        if (at + length > sizeof(image)) return;
        memcpy(image + where[i], rows[i].row, sizeof(rows[i].row));
        ep_put_word(image + where[i] + 12, base + at);
        memcpy(image + at, rows[i].name, length);
        at += length;
    }
    if (!psx_mod_host_write_ram(base, image, at)) return;
    cpu->gpr[3] = base - EP_LISTS;
    psx_mod_counter_add(p->count.list, 1);
}
