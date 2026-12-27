/* Evil Sakura's growl: what she does while she gathers the Shakunetsu Hadou-Ken, instead of saying "Hadou-Ken" (Akuma growls
 * there too). No sound is stored: it is built from the player's own disc, out of the "kuuuu" of Sakura's "Shinkuu" (sample
 * 11 of SND/P19S.PAC). Two-period grains of that recording are laid out further apart than they were (a lower pitch with
 * the timbre of her voice), then get a tremor, some breath, a low-pass that opens towards the throw and the envelope.
 *
 * The bank keeps an empty slot nobody plays: line 6 of her list = program 0, tone 6, with no sample. The new sample goes
 * after the last one of the bank and that tone points to it, so the game's own voice function plays it as any other line.
 *
 * Independent of the plugin framework (tools/tests/test_evil_sakura_growl.py builds it alone); the numbers are in
 * evil_sakura_growl_recipe.h (tools/evil_sakura_growl.py). */
#ifndef EVIL_SAKURA_GROWL_H
#define EVIL_SAKURA_GROWL_H

#include <math.h>
#include <stdint.h>
#include <string.h>

#include "evil_sakura_growl_recipe.h"

#define EG_PI 3.14159265358979323846
#define EG_BLOCKS ((EG_SAMPLES + 27u) / 28u + 1u)        /* one silent block first, as every sample of the bank */
#define EG_BYTES  (EG_BLOCKS * 16u)

static const int eg_filter[5][2] = {{0, 0}, {60, 0}, {115, -52}, {98, -55}, {122, -60}};

static int eg_clamp16(int v) { return v < -32768 ? -32768 : v > 32767 ? 32767 : v; }

/* SPU ADPCM -> samples; returns how many. */
static uint32_t eg_decode(const uint8_t* in, uint32_t bytes, double* out, uint32_t max) {
    int s1 = 0, s2 = 0;
    uint32_t n = 0;
    for (uint32_t at = 0; at + 16u <= bytes; at += 16u) {
        const int shift = in[at] & 15;
        const int filter = (in[at] >> 4) > 4 ? 4 : in[at] >> 4;
        for (uint32_t i = 0; i < 28u && n < max; ++i) {
            int nibble = (in[at + 2u + i / 2u] >> (4u * (i & 1u))) & 15;
            if (nibble > 7) nibble -= 16;
            const int v = eg_clamp16(((nibble * 4096) >> shift) +
                                     ((s1 * eg_filter[filter][0] + s2 * eg_filter[filter][1] + 32) >> 6));
            s2 = s1;
            s1 = v;
            out[n++] = v / 32768.0;
        }
        if (in[at + 1u] & 1u) break;
    }
    return n;
}

/* Samples -> SPU ADPCM: for each block the filter and the shift with the least error. */
static void eg_encode(const double* in, uint8_t* out) {
    int s1 = 0, s2 = 0;
    memset(out, 0, EG_BYTES);
    for (uint32_t b = 1; b < EG_BLOCKS; ++b) {
        int target[28], best_s1 = 0, best_s2 = 0;
        int64_t best = -1;
        uint8_t* block = out + 16u * b;
        for (uint32_t i = 0; i < 28u; ++i) {
            const uint32_t at = (b - 1u) * 28u + i;
            target[i] = at < EG_SAMPLES ? eg_clamp16((int)floor(in[at] * 32767.0 + 0.5)) : 0;
        }
        for (int f = 0; f < 5; ++f) {
            for (int shift = 0; shift <= 12; ++shift) {
                int p1 = s1, p2 = s2;
                int64_t error = 0;
                uint8_t nibble[28];
                for (uint32_t i = 0; i < 28u; ++i) {
                    const int guess = (p1 * eg_filter[f][0] + p2 * eg_filter[f][1] + 32) >> 6;
                    const int step = 1 << (12 - shift);
                    int q = (int)floor((double)(target[i] - guess) / step + 0.5);
                    q = q < -8 ? -8 : q > 7 ? 7 : q;
                    const int v = eg_clamp16(((q * 4096) >> shift) + guess);
                    error += (int64_t)(v - target[i]) * (v - target[i]);
                    nibble[i] = (uint8_t)(q & 15);
                    p2 = p1;
                    p1 = v;
                }
                if (best >= 0 && error >= best) continue;
                best = error;
                best_s1 = p1;
                best_s2 = p2;
                block[0] = (uint8_t)(shift | (f << 4));
                for (uint32_t i = 0; i < 14u; ++i) block[2u + i] = (uint8_t)(nibble[2u * i] | (nibble[2u * i + 1u] << 4));
            }
        }
        s1 = best_s1;
        s2 = best_s2;
    }
    out[EG_BYTES - 15u] = 1u;                                      /* the end of the sample */
}

static double eg_curve(const double (*points)[2], uint32_t count, double u) {
    if (u <= points[0][0]) return points[0][1];
    for (uint32_t i = 1; i < count; ++i)
        if (u <= points[i][0])
            return points[i - 1][1] + (points[i][1] - points[i - 1][1]) * (u - points[i - 1][0]) / (points[i][0] - points[i - 1][0]);
    return points[count - 1u][1];
}

/* Mean of a[i - before .. i + after] with zeros outside. */
static double eg_mean(const double* sum, uint32_t i, uint32_t before, uint32_t after) {
    const uint32_t lo = i > before ? i - before : 0u;
    const uint32_t hi = i + after + 1u < EG_SAMPLES ? i + after + 1u : EG_SAMPLES;
    return (sum[hi] - sum[lo]) / (before + after + 1u);
}

/* The growl, from the ADPCM bytes of Sakura's sample (EG_SRC_BYTES). Returns 0 when the grains do not fit it. */
static int eg_build(const uint8_t* sample, uint8_t* out) {
    static double src[EG_SRC_BYTES / 16u * 28u], y[EG_SAMPLES], sum[EG_SAMPLES + 1u];
    const uint32_t n = eg_decode(sample, EG_SRC_BYTES, src, EG_SRC_BYTES / 16u * 28u);
    double phase = 0, z1 = 0, z2 = 0, peak = 0;
    uint32_t noise = 0x2545F491u;
    memset(y, 0, sizeof(y));
    for (uint32_t g = 0; g < EG_GRAINS; ++g) {
        const uint32_t from = (uint32_t)eg_grains[g][0], len = (uint32_t)eg_grains[g][1];
        if (from + len > n) return 0;
        for (uint32_t i = 0; i < len; ++i) {
            const int at = eg_grains[g][2] + (int)i;
            if (at < 0 || at >= (int)EG_SAMPLES) continue;
            y[at] += src[from + i] * (0.5 - 0.5 * cos(2.0 * EG_PI * i / (len - 1u))) * eg_grains[g][3] / 4096.0;
        }
    }
    for (uint32_t i = 0; i < EG_SAMPLES; ++i) {                    /* tremor of the throat, fading as the mouth opens */
        phase += EG_TREMOR_HZ * (1.0 + 0.25 * sin(2.0 * EG_PI * 3.1 * i / EG_RATE)) / EG_RATE;
        y[i] *= 1.0 - EG_TREMOR_DEPTH * (0.5 + 0.5 * cos(2.0 * EG_PI * phase)) * (1.0 - 0.6 * i / EG_SAMPLES);
    }
    sum[0] = 0;
    for (uint32_t i = 0; i < EG_SAMPLES; ++i) sum[i + 1u] = sum[i] + fabs(y[i]);
    double w[3] = {0, 0, 0};                                       /* breath: noise that follows the voice */
    for (uint32_t i = 0; i <= EG_SAMPLES; ++i) {
        w[0] = w[1];
        w[1] = w[2];
        w[2] = 0;
        for (int k = 0; k < 12 && i < EG_SAMPLES; ++k) {
            noise ^= noise << 13;
            noise ^= noise >> 17;
            noise ^= noise << 5;
            w[2] += (noise >> 8) / 16777216.0 - 0.5;
        }
        if (i) y[i - 1u] += EG_BREATH * (w[2] - w[0]) * eg_mean(sum, i - 1u, 15u, 14u);
    }
    for (uint32_t i = 0; i < EG_SAMPLES; ++i) {                    /* the low-pass that opens towards the throw */
        const double c = 1.0 - exp(-2.0 * EG_PI * eg_curve(eg_open, 3u, (double)i / EG_SAMPLES) / EG_RATE);
        z1 += c * (y[i] - z1);
        z2 += c * (z1 - z2);
        y[i] = z2;
        sum[i + 1u] = sum[i] + z2 * z2;
    }
    for (uint32_t i = 0; i < EG_SAMPLES; ++i) {                    /* even level, a little saturation, the envelope */
        y[i] = tanh(EG_DRIVE * 0.55 * y[i] / (sqrt(eg_mean(sum, i, 250u, 249u)) + 0.02)) *
               eg_curve(eg_envelope, 6u, (double)i / EG_SAMPLES);
        if (fabs(y[i]) > peak) peak = fabs(y[i]);
    }
    if (peak <= 0) return 0;
    for (uint32_t i = 0; i < EG_SAMPLES; ++i) y[i] *= 0.92 / peak;
    eg_encode(y, out);
    return 1;
}

static uint32_t eg_rd32(const uint8_t* p) { return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static void eg_wr16(uint8_t* p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }

/* `bank` holds Sakura's stock bank (EG_BANK_BYTES, checked by the caller) with room for EG_BYTES more. */
static int eg_patch_bank(uint8_t* bank) {
    uint8_t* const vab = bank + 8u;                                /* [u32 8][u32 offset of the body][VAB header][body] */
    uint8_t* const tone = vab + 0x820u + 32u * EG_TONE;            /* program 0 */
    uint8_t* const size = vab + EG_SIZES + 2u * EG_VAG;
    if (eg_rd32(vab + 12u) != EG_BANK_BYTES - 8u || (vab[22] | vab[23] << 8) != EG_VAG - 1u || (tone[22] | tone[23] << 8) != 0 ||
        (size[0] | size[1] << 8) != 0)
        return 0;
    if (!eg_build(bank + EG_SRC_OFFSET, bank + EG_BANK_BYTES)) return 0;
    memcpy(tone, vab + 0x820u + 32u * EG_SRC_TONE, 32u);           /* the pitch, volume and envelope of her other lines */
    eg_wr16(tone + 22u, EG_VAG);
    eg_wr16(size, EG_BYTES / 8u);
    eg_wr16(vab + 22u, EG_VAG);
    const uint32_t total = EG_BANK_BYTES - 8u + EG_BYTES;
    eg_wr16(vab + 12u, total);
    eg_wr16(vab + 14u, total >> 16);
    return 1;
}

#endif
