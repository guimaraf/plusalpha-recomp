#ifndef SFEX_GESTURE_H
#define SFEX_GESTURE_H

#include <stdint.h>

enum SfexGesture {
    SFEX_GESTURE_NONE = 0,
    SFEX_GESTURE_RIGHT,
    SFEX_GESTURE_UP,
    SFEX_GESTURE_LEFT,
    SFEX_GESTURE_DOWN,
    SFEX_GESTURE_DOWN_LEFT,
    SFEX_GESTURE_DOWN_RIGHT,
    SFEX_GESTURE_UP_LEFT,
    SFEX_GESTURE_UP_RIGHT
};

/* Per-player state. Zero initialization requires neutral before the first move. */
struct SfexStick {
    uint8_t armed;
};

typedef int (*ReadStick)(uint32_t player, uint8_t axes[4]);

/* Invoke on the game thread once per guest input update. A returned gesture is
 * an event for the fighter's native move recognizer. Only arm the stick
 * during a local player's turn in a fight. */
static inline enum SfexGesture read_gesture(struct SfexStick *state,
                                               ReadStick read_stick,
                                               int active) {
    uint8_t axes[4];
    if (!active || !read_stick(0, axes)) {
        state->armed = 0;
        return SFEX_GESTURE_NONE;
    }

    int x = (int)axes[2] - 128;
    int y = (int)axes[3] - 128;
    int ax = x < 0 ? -x : x;
    int ay = y < 0 ? -y : y;
    int radius_squared = x * x + y * y;
    if (radius_squared <= 34 * 34) {
        state->armed = 1;
        return SFEX_GESTURE_NONE;
    }
    if (!state->armed || radius_squared < 88 * 88) {
        return SFEX_GESTURE_NONE;
    }

    enum SfexGesture gesture = SFEX_GESTURE_NONE;
    if (ax * 2 > ay * 3) {
        gesture = x > 0 ? SFEX_GESTURE_RIGHT : SFEX_GESTURE_LEFT;
    } else if (ay * 2 > ax * 3) {
        gesture = y > 0 ? SFEX_GESTURE_DOWN : SFEX_GESTURE_UP;
    } else if (y > 0) {
        gesture = x < 0 ? SFEX_GESTURE_DOWN_LEFT : SFEX_GESTURE_DOWN_RIGHT;
    } else {
        gesture = x < 0 ? SFEX_GESTURE_UP_LEFT : SFEX_GESTURE_UP_RIGHT;
    }
    if (gesture != SFEX_GESTURE_NONE) state->armed = 0;
    return gesture;
}

#endif
