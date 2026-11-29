/* Player-one command slots, attack masks and meter costs from the SLUS-00548 fighter overlays. */
#ifndef SFEX_ROSTER_MOVES_H
#define SFEX_ROSTER_MOVES_H

struct SfexStickMove {
    unsigned char slot;
    unsigned short buttons;
    unsigned char meter;
};

static const struct SfexStickMove sfex_stick_ground[26][8] = {
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {6, 0x100, 50}, {7, 0x080, 50}, {6, 0x080, 50}, {3, 0x400, 0}, {1, 0x100, 0}}, /* Kairi */
    {{0, 0x800, 0}, {1, 0x080, 0}, {2, 0x100, 0}, {8, 0x100, 50}, {7, 0x100, 0}, {5, 0x200, 50}, {3, 0x200, 0}, {0, 0x080, 0}}, /* Hokuto */
    {{5, 0x100, 0}, {5, 0x080, 0}, {2, 0x200, 0}, {7, 0x100, 50}, {6, 0x100, 50}, {1, 0x200, 50}, {3, 0x200, 0}, {4, 0x100, 0}}, /* Darun */
    {{1, 0x800, 0}, {0, 0x080, 0}, {5, 0x200, 0}, {6, 0x100, 50}, {5, 0x040, 0}, {7, 0x200, 50}, {1, 0x080, 0}, {0, 0x100, 0}}, /* Doctrine Dark */
    {{2, 0x200, 0}, {0, 0x040, 0}, {3, 0x200, 0}, {6, 0x200, 50}, {3, 0x040, 0}, {7, 0x200, 50}, {2, 0x400, 0}, {0, 0x200, 0}}, /* Pullum */
    {{3, 0x200, 0}, {1, 0x080, 0}, {0, 0x200, 0}, {6, 0x100, 50}, {2, 0x200, 0}, {5, 0x200, 50}, {0, 0x040, 0}, {2, 0x040, 0}}, /* Blair */
    {{10, 0x100, 0}, {1, 0x080, 0}, {8, 0x100, 0}, {5, 0x100, 50}, {6, 0x080, 50}, {7, 0x200, 50}, {9, 0x200, 0}, {11, 0x200, 0}}, /* Skullomania */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x100, 0}, {5, 0x100, 50}, {6, 0x200, 0}, {4, 0x200, 50}, {3, 0x080, 0}, {0, 0x080, 0}}, /* Allen */
    {{0, 0x100, 0}, {1, 0x040, 0}, {5, 0x100, 0}, {7, 0x100, 50}, {8, 0x100, 50}, {6, 0x200, 50}, {9, 0x200, 0}, {0, 0x080, 0}}, /* Cracker Jack */
    {{0, 0x800, 0}, {1, 0x040, 0}, {0, 0x080, 0}, {3, 0x100, 50}, {3, 0x800, 50}, {5, 0x200, 50}, {1, 0x400, 0}, {1, 0x200, 0}}, /* Guile */
    {{1, 0x100, 0}, {3, 0x040, 0}, {0, 0x200, 0}, {5, 0x100, 50}, {9, 0x100, 0}, {2, 0x200, 50}, {7, 0x100, 0}, {0, 0x040, 0}}, /* M. Bison */
    {{2, 0x100, 0}, {0, 0x080, 0}, {1, 0x100, 0}, {8, 0x100, 50}, {6, 0x200, 0}, {5, 0x100, 50}, {3, 0x200, 0}, {2, 0x080, 0}}, /* Garuda */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {5, 0x100, 50}, {3, 0x400, 0}, {6, 0x200, 50}, {3, 0x040, 0}, {0, 0x080, 0}}, /* Ryu */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {5, 0x100, 50}, {8, 0x100, 0}, {6, 0x200, 50}, {3, 0x040, 0}, {0, 0x080, 0}}, /* Ken */
    {{5, 0x200, 0}, {3, 0x040, 0}, {2, 0x200, 0}, {0, 0x100, 50}, {2, 0x040, 0}, {4, 0x200, 50}, {3, 0x400, 0}, {5, 0x040, 0}}, /* Chun-Li */
    {{0, 0x100, 0}, {0, 0x080, 0}, {2, 0x200, 0}, {5, 0x200, 50}, {3, 0x100, 0}, {4, 0x100, 50}, {6, 0x200, 0}, {2, 0x040, 0}}, /* Zangief */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {9, 0x100, 50}, {7, 0x080, 150}, {10, 0x100, 50}, {8, 0x100, 0}, {5, 0x080, 0}}, /* Akuma */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {9, 0x100, 50}, {7, 0x080, 150}, {10, 0x100, 50}, {8, 0x100, 0}, {5, 0x080, 0}}, /* Akuma (boss) */
    {{0, 0x800, 0}, {1, 0x080, 0}, {3, 0x200, 0}, {5, 0x100, 50}, {10, 0x080, 150}, {6, 0x200, 50}, {9, 0x200, 50}, {73, 0x100, 0}}, /* Evil Ryu */
    {{0, 0x800, 0}, {11, 0x080, 0}, {3, 0x200, 0}, {8, 0x100, 50}, {10, 0x080, 50}, {5, 0x200, 50}, {76, 0x100, 50}, {7, 0x100, 0}}, /* Bloody Hokuto */
    {{1, 0x100, 0}, {3, 0x040, 0}, {0, 0x200, 0}, {5, 0x100, 50}, {9, 0x100, 0}, {2, 0x200, 50}, {7, 0x100, 0}, {0, 0x040, 0}}, /* M. Bison (boss) */
    {{2, 0x100, 0}, {0, 0x080, 0}, {1, 0x100, 0}, {8, 0x100, 50}, {6, 0x200, 0}, {5, 0x100, 50}, {3, 0x200, 0}, {2, 0x080, 0}}, /* Garuda (boss) */
    {{7, 0x100, 0}, {5, 0x040, 0}, {6, 0x200, 0}, {3, 0x100, 50}, {1, 0x100, 50}, {2, 0x200, 50}, {8, 0x200, 0}, {4, 0x100, 0}}, /* Cycloid Gamma */
    {{10, 0x200, 0}, {4, 0x080, 0}, {7, 0x200, 0}, {0, 0x100, 50}, {3, 0x200, 50}, {1, 0x200, 50}, {5, 0x100, 0}, {6, 0x200, 0}}, /* Cycloid Beta */
    {{0, 0x800, 0}, {2, 0x040, 0}, {1, 0x100, 0}, {5, 0x100, 50}, {9, 0x200, 0}, {7, 0x200, 50}, {8, 0x100, 0}, {0, 0x080, 0}}, /* Dhalsim */
    {{1, 0x800, 0}, {2, 0x080, 0}, {3, 0x200, 0}, {4, 0x100, 50}, {7, 0x080, 50}, {6, 0x200, 50}, {5, 0x200, 50}, {1, 0x080, 0}}, /* Sakura */
};

struct SfexAirOverride {
    unsigned char actor_id, gesture;
    struct SfexStickMove move;
};

static const struct SfexAirOverride sfex_stick_air[] = {
    {0, 4, {5, 0x100, 50}},
    {0, 6, {8, 0x200, 50}},
    {4, 1, {1, 0x200, 0}},
    {4, 6, {7, 0x200, 50}},
    {11, 6, {11, 0x100, 50}},
    {12, 6, {7, 0x200, 50}},
    {16, 1, {6, 0x800, 0}},
    {16, 4, {11, 0x100, 50}},
    {17, 1, {6, 0x800, 0}},
    {17, 4, {11, 0x100, 50}},
    {18, 6, {7, 0x200, 50}},
    {21, 6, {11, 0x100, 50}},
    {23, 6, {2, 0x200, 50}},
    {24, 6, {6, 0x200, 50}},
};

/* actor points at the start of the player-one actor. The original recognizer and overlay still enforce
   stance, cancelability, attack range, meter and the ordinary action transition. */
static inline int sfex_roster_move(unsigned id, unsigned gesture,
                                  const unsigned char *actor, unsigned *slot,
                                  unsigned *strength, unsigned *cost)
{
    if (id >= 26 || gesture < 1 || gesture > 8 || !actor) return 0;
    struct SfexStickMove move = sfex_stick_ground[id][gesture - 1];
    if (actor[0x1513] == 3) {
        for (unsigned i = 0; i < sizeof(sfex_stick_air)/sizeof(sfex_stick_air[0]); ++i) {
            const struct SfexAirOverride *air = &sfex_stick_air[i];
            if (air->actor_id == id && air->gesture == gesture) {
                move = air->move;
                break;
            }
        }
    }
    /* Ken's native repeat kick is enabled during the spinning kick. */
    if (id == 0x0d && gesture == 3 && actor[0x1512] == 0x13 && actor[0x1517] == 3)
        move.slot = 4;
    *slot = move.slot;
    *strength = move.buttons;
    *cost = move.meter;
    return 1;
}
#endif
