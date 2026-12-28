/* Sagat, part 2: the moves (throws, specials, supers and the ball shock sphere). Part of the Extra
 * Characters plugin; the model is sagat_model.c.
 *
 * Moves stay Ryu's, except the two throws: right after the fighter overlay is read, Sagat's
 * punch and kick throws, translated from the EX2 overlay into the alpha's MIPS
 * (tools/sagat_throw_recipe.py), are written into the free tail of Ryu's
 * overlay window and the two throw entries of the overlay's dispatch table
 * point to them (sagat_throw_recipe.h; counters sagat.throw_patched,
 * sagat.throw_guard, sagat.throw_mismatch). The same step writes his five
 * special moves (tools/sagat_special_recipe.py): Tiger Shot 236+P, Ground
 * Tiger Shot 236+K, Tiger Blow 623+P, Tiger Crush 623+K and Tiger Fake 421+P,
 * translated from the EX2 overlay, behind a wrapper of Ryu's decision routine
 * and five entries of the state dispatch table (sagat_special_recipe.h;
 * counters sagat.specials_patched, sagat.specials_guard,
 * sagat.specials_mismatch). The Tiger Shot ball is born and
 * drawn at Sagat's fist height; two single words of Ryu's fireball routine
 * (the waiting-phase y and the launch-time draw offset) become nops, guarded
 * like every other patch. The same step then writes his Guard Break, Tiger
 * Cannon (236236+P), Tiger Raid (214214+K) and Tiger Cyclone (236236+K)
 * (tools/sagat_super_recipe.py): four state dispatch entries (Ryu's Guard
 * Break, Shinku-Hadou-Ken and the two Shinku-Tatsumaki states 6 and 7), one
 * word that switches off Ryu's air Shinku-Tatsumaki command (so state 6 is only
 * the Raid), and one word of the specials' decision wrapper, which then also
 * tests the 236236+K command. The Raid and the Cyclone and their EX2 data live
 * in a second block inside the dead area of Evil Ryu's code (0x80046C20..
 * 0x8004796F, +0x49A00 on side 2: only Evil's dispatch entries and jump table
 * pointed there), guarded by a hash of the original words (sagat_super_recipe.h;
 * counters sagat.supers_patched, sagat.supers_guard, sagat.supers_mismatch). The Tiger Storm (236236 + three punches,
 * level 3 super: state 8, the "neutralised state 8" dispatch entry) lives in a third block over the first handlers of
 * Ryu's overlay (0x80045480..0x80046C1B: the handlers of states 0..7, every one of which is repointed on Sagat's side),
 * guarded the same way; its decision (`stdecide`) replaces the call the specials' decision made to `sdecide`.
 * Ryu's own Shinku-Hadou-Ken and Guard Break decisions are unchanged.
 * Two more single-word patches in Ryu's overlay let the Tiger Shot leave while
 * a Tiger Cannon is alive (the "one ball at a time" rule only refuses a second
 * Tiger Shot). The ball x ball pass (0x80122404, called at 0x80122900) gets
 * the EX2 "shock sphere" of his balls through two instruction hooks that
 * switch the ball's y and radius for the duration of that call and restore them
 * right after (sagat_ball_shock.h; counter sagat.ball_shock).
 * The damage of all his hits, balls and throws included, follows the EX2 rule
 * (sagat_damage.h; counter sagat.damage). */
#include "mod_plugins.h"
#include "cpu_state.h"
#include "sagat.h"
#include "sagat_special_recipe.h"
#include "sagat_super_recipe.h"
#include "sagat_ball_shock.h"
#include "sagat_damage.h"
#include "sagat_throw_recipe.h"

#include <stdint.h>
#include <string.h>

/* --- Sagat: the two throws, fighter overlay, right after the read ---------- */

/* The block (code and the EX2 speed tables) goes into the part of the overlay
 * window after the sectors the game read, below the side's PAC; then the two
 * entries of the throw dispatch table (stock Ryu's punch and kick) point to the
 * new routines. Nothing is written unless the converted PAC cites the same
 * animation ids and hit records the code was built with and both table words
 * are Ryu's stock ones (or ours, when the side is set up again). */
void sagat_apply_throws(uint32_t side) {
    if (!sagat_side_live[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &sagat_pacs[live - 1];
    for (uint32_t k = 0; k < 4; ++k) {
        if (pac->throw_anim[k] != sg_expect_anim[k] || pac->throw_rec[k] != sg_expect_rec[k]) {
            psx_mod_counter_add("sagat.throw_mismatch", 1);
            return;
        }
    }
    const uint32_t base = side ? SG_BLOCK_BASE_SIDE2 : SG_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? sg_block_side2 : sg_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sg_block_side2) / sizeof(sg_block_side2[0]))
                                : (uint32_t)(sizeof(sg_block_side1) / sizeof(sg_block_side1[0]));
    const SgPatch* patch = side ? sg_patches_side2 : sg_patches_side1;
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.throw_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < 2; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.throw_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < 2; ++k) es_store(side, patch[k].addr, patch[k].value);   /* last: the table only after the code */
    psx_mod_counter_add("sagat.throw_patched", 1);
}

/* --- Sagat: the five special moves, same step, after the throws ------------- */

/* The block (tables, scratch and the translated routines) goes right after the
 * throw block; then the guarded words of Ryu's overlay are switched: the
 * Tatsumaki command (623+K) and the neutral "state 8" table, the normal-move
 * state 0x12 (Ryu's Sempuu-Kyaku, forward+MK: a copy of the standing MK so the
 * Sagat gets the plain kick), the state dispatch entries 0, 1, 3, 4 and 9, and
 * last the decision entry (a wrapper that calls Ryu's own routine first). Nothing is written unless the converted PAC cites
 * the same animation ids and hit records the code was built with, the area is
 * free of the overlay read and every guarded word is Ryu's stock one (or ours,
 * when the side is set up again). */
_Static_assert(SP_BLOCK_BASE_SIDE1 >= SG_BLOCK_BASE_SIDE1 + sizeof(sg_block_side1) &&
                   SP_BLOCK_BASE_SIDE2 >= SG_BLOCK_BASE_SIDE2 + sizeof(sg_block_side2),
               "the special block overlaps the throw block");

void sagat_apply_specials(uint32_t side) {
    if (!sagat_side_live[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &sagat_pacs[live - 1];
    for (uint32_t k = 0; k < 8; ++k) {
        if (pac->special_anim[k] != sp_expect_anim[k]) {
            psx_mod_counter_add("sagat.specials_mismatch", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < 9; ++k) {
        if (pac->special_rec[k] != sp_expect_rec[k]) {
            psx_mod_counter_add("sagat.specials_mismatch", 1);
            return;
        }
    }
    const uint32_t base = side ? SP_BLOCK_BASE_SIDE2 : SP_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? sp_block_side2 : sp_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(sp_block_side2) / sizeof(sp_block_side2[0]))
                                : (uint32_t)(sizeof(sp_block_side1) / sizeof(sp_block_side1[0]));
    const SpGuard* guard = side ? sp_guards_side2 : sp_guards_side1;
    const uint32_t guards = side ? (uint32_t)(sizeof(sp_guards_side2) / sizeof(sp_guards_side2[0]))
                                 : (uint32_t)(sizeof(sp_guards_side1) / sizeof(sp_guards_side1[0]));
    const SpPatch* patch = side ? sp_patches_side2 : sp_patches_side1;
    const uint32_t patches = side ? (uint32_t)(sizeof(sp_patches_side2) / sizeof(sp_patches_side2[0]))
                                  : (uint32_t)(sizeof(sp_patches_side1) / sizeof(sp_patches_side1[0]));
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.specials_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < guards; ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.specials_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.specials_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < patches; ++k)       /* in table order: the dispatch words, then the decision entry last */
        es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.specials_patched", 1);
}

/* --- Sagat: Guard Break and the Tiger Cannon, same step, after the specials ---------------------------- */

/* The block (the Cannon ball lines, the 236236+K command, scratch and the translated routines) goes right after the
 * specials block; the second block (Tiger Raid, Tiger Cyclone, their EX2 data and scratch) goes into the dead area of
 * Evil Ryu's code; then the four dispatch entries (states 2, Ryu's Guard Break; 5, Ryu's Shinku-Hadou-Ken; 6 and 7,
 * Ryu's Shinku-Tatsumaki), the word that disables Ryu's air Shinku-Tatsumaki command and, last, the one word of the
 * specials' decision wrapper that called Ryu's decision routine, which now calls a wrapper that runs it and then tests
 * 236236+K before the specials' 236+K. Nothing is written unless the converted PAC cites the same animation ids and hit
 * records the code was built with (the Guard Break, Raid and Cyclone animations, the Tiger Shot animations the Cannon
 * reuses and the Cannon ball record), the first area is free of the overlay read, the second one holds exactly the stock
 * words (its tail always; its head the stock words or ours, when the side is set up again, by hash and word compare)
 * and every guarded word is the stock one (or ours). With the specials block missing the decision word is not the
 * expected one, so nothing is written. */
_Static_assert(SU_BLOCK_BASE_SIDE1 >= SP_BLOCK_BASE_SIDE1 + sizeof(sp_block_side1) &&
                   SU_BLOCK_BASE_SIDE2 >= SP_BLOCK_BASE_SIDE2 + sizeof(sp_block_side2),
               "the super block overlaps the special block");

_Static_assert(SU_BLOCK2_BASE_SIDE1 + sizeof(su_block2_side1) <= 0x80047970u &&
                   SU_BLOCK2_BASE_SIDE2 + sizeof(su_block2_side2) <= 0x80047970u + 0x49A00u,
               "the dead-area block runs into the throw routine that follows Evil Ryu's area");

_Static_assert(SU_BLOCK3_BASE_SIDE1 + sizeof(su_block3_side1) <= 0x80046C1Cu &&
                   SU_BLOCK3_BASE_SIDE2 + sizeof(su_block3_side2) <= 0x80046C1Cu + 0x49A00u,
               "the handler-area block runs into the dead area of Evil Ryu");

static uint32_t su_fnv(uint32_t addr, uint32_t words) {
    uint32_t h = 2166136261u;
    for (uint32_t k = 0; k < words; ++k) {
        const uint32_t w = psx_mod_read_word(addr + 4u * k);
        for (uint32_t b = 0; b < 32; b += 8) h = (h ^ ((w >> b) & 0xFFu)) * 16777619u;
    }
    return h;
}

/* The area of a dead block (Evil Ryu's dead area, Ryu's dead handlers) must hold exactly the stock words (its tail always;
 * its head the stock words or our own block, when the side is set up again). Returns 1 when it is safe to write. */
static int su_area_ok(uint32_t side, const SuArea* area, const uint32_t* block) {
    const uint32_t area_words = (area->end - area->base) / 4u;
    if ((area->base & 15u) || area->base < es_ovl_base[side] || area->end > es_ovl_base[side] + SG_OVL_READ ||
        area->nwords == 0 || area->nwords > area_words || su_fnv(area->base + 4u * area->nwords, area_words - area->nwords) != area->old_tail)
        return 0;
    if (su_fnv(area->base, area->nwords) != area->old_head) {
        uint32_t same = 1;
        for (uint32_t k = 0; k < area->nwords && same; ++k)       /* already set up: the head is our own block */
            same = psx_mod_read_word(area->base + 4u * k) == block[k];
        if (!same) return 0;
    }
    return 1;
}

void sagat_apply_supers(uint32_t side) {
    if (!sagat_side_live[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &sagat_pacs[live - 1];
    for (uint32_t k = 0; k < SU_EXPECT_ANIMS; ++k) {
        if (pac->super_anim[k] != su_expect_anim[k]) {
            psx_mod_counter_add("sagat.supers_mismatch", 1);
            return;
        }
    }
    if (pac->special_anim[0] != su_expect_shot_anim[0] || pac->special_anim[1] != su_expect_shot_anim[1]) {
        psx_mod_counter_add("sagat.supers_mismatch", 1);
        return;
    }
    if (pac->super_rec[0] != su_expect_rec[0] || pac->hold_rec[0] != su_expect_rec[1]) {
        psx_mod_counter_add("sagat.supers_mismatch", 1);
        return;
    }
    const uint32_t base = side ? SU_BLOCK_BASE_SIDE2 : SU_BLOCK_BASE_SIDE1;
    const uint32_t* block = side ? su_block_side2 : su_block_side1;
    const uint32_t words = side ? (uint32_t)(sizeof(su_block_side2) / sizeof(su_block_side2[0]))
                                : (uint32_t)(sizeof(su_block_side1) / sizeof(su_block_side1[0]));
    const uint32_t* block2 = side ? su_block2_side2 : su_block2_side1;
    const SuArea* area = side ? &su_area2_side2 : &su_area2_side1;
    const SuGuard* guard = side ? su_guards_side2 : su_guards_side1;
    const uint32_t guards = side ? (uint32_t)(sizeof(su_guards_side2) / sizeof(su_guards_side2[0]))
                                 : (uint32_t)(sizeof(su_guards_side1) / sizeof(su_guards_side1[0]));
    const SuPatch* patch = side ? su_patches_side2 : su_patches_side1;
    const uint32_t patches = side ? (uint32_t)(sizeof(su_patches_side2) / sizeof(su_patches_side2[0]))
                                  : (uint32_t)(sizeof(su_patches_side1) / sizeof(su_patches_side1[0]));
    if (base < es_ovl_base[side] + SG_OVL_READ || base + 4u * words > es_pac_base[side]) {
        psx_mod_counter_add("sagat.supers_guard", 1);
        return;
    }
    /* the dead area of Evil Ryu's code and the dead handlers of Ryu, inside the overlay window that was just read: stock words */
    const uint32_t* block3 = side ? su_block3_side2 : su_block3_side1;
    const SuArea* area3 = side ? &su_area3_side2 : &su_area3_side1;
    if (!su_area_ok(side, area, block2) || !su_area_ok(side, area3, block3)) {
        psx_mod_counter_add("sagat.supers_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < guards; ++k) {
        if (psx_mod_read_word(guard[k].addr) != guard[k].value) {
            psx_mod_counter_add("sagat.supers_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < patches; ++k) {
        const uint32_t now = psx_mod_read_word(patch[k].addr);
        if (now != patch[k].old && now != patch[k].value) {
            psx_mod_counter_add("sagat.supers_guard", 1);
            return;
        }
    }
    for (uint32_t k = 0; k < words; ++k) es_store(side, base + 4u * k, block[k]);
    for (uint32_t k = 0; k < area->nwords; ++k) es_store(side, area->base + 4u * k, block2[k]);
    for (uint32_t k = 0; k < area3->nwords; ++k) es_store(side, area3->base + 4u * k, block3[k]);
    for (uint32_t k = 0; k < patches; ++k)       /* in table order: the dispatch words, then the decision call last */
        es_store(side, patch[k].addr, patch[k].value);
    psx_mod_counter_add("sagat.supers_patched", 1);
}

/* --- Sagat: walk and jump speeds, same step, after the voice ---------------------------------------------- */

/* The movement parameter block of Ryu's overlay (11 s32 words: 0x800445F0 on side 1, 0x8008DFF0 on side 2; read at
 * 0x8015E9D8..0x8015EC20 through fighter+0x1524, entry +0x30) gets the EX2 Sagat's walk and jump values in five of its
 * words (offsets +0x00, +0x04, +0x08, +0x14, +0x20). The other six stay. Nothing is written unless the 11 words are
 * all Ryu's stock ones, or the five are already ours and the other six stock (when the side is set up again). */
#define SG_MOTION_WORDS 11u
#define SG_MOTION_SIDE1 0x800445F0u
#define SG_MOTION_SIDE2 0x8008DFF0u
static const int32_t sg_motion_old[SG_MOTION_WORDS] = {256, -168, 0x280000, -0x20000, 0, 0x270000, -0x20000, 256, 0x290000, -0x20000, -272};
static const int32_t sg_motion_new[SG_MOTION_WORDS] = {192, -152, 0x200000, -0x20000, 0, 0x1F0000, -0x20000, 256, 0x210000, -0x20000, -272};

void sagat_apply_motion(uint32_t side) {
    if (!sagat_side_live[side]) return;
    const uint32_t base = side ? SG_MOTION_SIDE2 : SG_MOTION_SIDE1;
    int stock = 1, ours = 1;
    for (uint32_t k = 0; k < SG_MOTION_WORDS; ++k) {
        const int32_t now = (int32_t)psx_mod_read_word(base + 4u * k);
        if (now != sg_motion_old[k]) stock = 0;
        if (now != sg_motion_new[k]) ours = 0;
    }
    if (!stock && !ours) {
        psx_mod_counter_add("sagat.motion_guard", 1);
        return;
    }
    for (uint32_t k = 0; k < SG_MOTION_WORDS; ++k)
        if (sg_motion_new[k] != sg_motion_old[k]) es_store(side, base + 4u * k, (uint32_t)sg_motion_new[k]);
    psx_mod_counter_add("sagat.motion_patched", 1);
}

/* --- Sagat: ball x ball shock sphere, around the collision pass 0x80122404 ---------------------------- */

static void sagat_shock_enter(struct CPUState* cpu, uint32_t address) {
    (void)cpu;
    (void)address;
    const uint32_t n = sagat_ball_shock_enter(sagat_side_live);
    if (n) psx_mod_counter_add("sagat.ball_shock", n);
}

static void sagat_shock_leave(struct CPUState* cpu, uint32_t address) {
    (void)cpu;
    (void)address;
    (void)sagat_ball_shock_leave();
}

/* --- Sagat: damage by the EX2 rule, at the end of the alpha's own (0x8015C054) -------------------------- */

#define SD_SITE_DAMAGE  0x8015C5ECu /* final value: s1 = damage, s2 = who takes it, s3 = hit record */
#define SD_WORD_DAMAGE  0x964214F2u /* lhu v0,0x14F2(s2) */
#define SD_OPPONENT     0x68u
#define SD_HITTER       0x6Cu       /* the fighter or the ball that hit */
#define SD_FLAGS        0x70u       /* 0x2 played by the machine; of the hitter, 0x10 guarded */
#define SD_RECORD       0x72u       /* of the hitter: hit record */
#define SD_RANK         0x150Fu
#define SD_STANCE       0x1513u     /* 3 = off the ground */
#define SD_LIFE         0x1514u
#define SD_COMBO        0x1520u
#define SD_OVERLAY      0x1524u     /* entry of the fighter's overlay; +0x34 = his defense by rank */
#define SD_GAME_MODE    0x801DC9D0u /* 3, 4 and 9 ignore the DAMAGE option */
#define SD_OPTIONS      0x801E98BCu
#define SD_OPTION_TABLE 0x801B5810u

static void sagat_damage(struct CPUState* cpu, uint32_t address) {
    const uint32_t victim = cpu->gpr[18], record = cpu->gpr[19];
    const uint32_t fighter = psx_mod_read_word(victim + SD_OPPONENT), offset = fighter - ES_PLAYER;
    const uint32_t side = offset / ES_PLAYER_STEP;
    (void)address;
    if (side >= 2 || offset % ES_PLAYER_STEP || !sagat_side_live[side]) return;
    const int live = sagat_pac_live(side);
    if (!live) return;
    const Ex2Pac* pac = &sagat_pacs[live - 1];
    const uint32_t hitter = psx_mod_read_word(victim + SD_HITTER);
    const uint32_t level = pac->hit_level[psx_mod_read_byte(hitter + SD_RECORD)], rank = psx_mod_read_byte(fighter + SD_RANK);
    if (level >= EX2_DAMAGE_LEVELS || rank >= EX2_DAMAGE_RANKS) return;
    const uint32_t mode = psx_mod_read_byte(SD_GAME_MODE);
    const uint32_t option = mode == 3 || mode == 4 || mode == 9 ? 3u : (psx_mod_read_word(SD_OPTIONS) >> 3) & 7u;
    const uint32_t defense = psx_mod_read_word(psx_mod_read_word(victim + SD_OVERLAY) + 0x34u);
    const SagatHit hit = {
        .level = pac->level_points[level][rank],
        .option = psx_mod_read_byte(SD_OPTION_TABLE + option),
        .flags = psx_mod_read_half(record + 0xCu),
        .guarded = (psx_mod_read_half(hitter + SD_FLAGS) & 0x10u) != 0,
        .airborne = psx_mod_read_byte(victim + SD_STANCE) == 3u,
        .cpu = (psx_mod_read_half(fighter + SD_FLAGS) & 0x2u) != 0,
        .combo = psx_mod_read_byte(victim + SD_COMBO),
        .defense = psx_mod_read_byte(defense + psx_mod_read_byte(victim + SD_RANK)),
        .life = psx_mod_read_byte(victim + SD_LIFE),
    };
    cpu->gpr[17] = sagat_ex2_damage(&hit);
    psx_mod_counter_add("sagat.damage", 1);
}

void sagat_moves_register(const char* id) {
    xc_site(id, SBS_SITE_ENTER, SBS_WORD_ENTER, sagat_shock_enter);
    xc_site(id, SBS_SITE_LEAVE, SBS_WORD_LEAVE, sagat_shock_leave);
    xc_site(id, SD_SITE_DAMAGE, SD_WORD_DAMAGE, sagat_damage);
}
