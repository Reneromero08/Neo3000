// Exact binary32 x bfloat16 products. No round-to-integer conversion.
// An input is sign * significand * 2^(max(exponent, 1) - 150),
// a weight uses -134. In units of 2^-282 the shift is at most 506.
// 1024 terms of <2^32 * 2^506 fit a signed 576-bit accumulator.
#pragma once
#include <stdint.h>

enum { WIDTH = 1024, OPTIONS = 4, LIMBS = 18, LANES = 16,
       WORK = LANES * LIMBS * OPTIONS };
typedef struct { uint32_t limb[LIMBS]; } score_t;

// All additions are in Z/(2^576). The borrowed words are arbitrary.
static void add_word(volatile uint32_t *p, unsigned i, uint32_t x, int neg) {
    while (x && i < LIMBS) {
        uint32_t old = p[i];
        uint32_t sum = neg ? old - x : old + x;
        p[i++] = sum;
        x = neg ? (sum > old) : (sum < old);
    }
}

static int valid_bits(uint32_t x) { return ((x >> 23) & 255) != 255; }

static void scatter(volatile uint32_t *t, const uint32_t *h, const volatile uint16_t *w,
                    unsigned row_flip, int undo, int enabled) {
    for (unsigned k = 0; k < WIDTH; ++k) {
        unsigned i = undo ? WIDTH - 1 - k : k;
        uint32_t x = h[i], xe = (x >> 23) & 255;
        uint32_t mx = (x & 0x7fffff) | (xe ? 0x800000 : 0);
        for (unsigned j = 0; j < OPTIONS; ++j) {
            uint32_t b = w[j * WIDTH + (i ^ row_flip)], be = (b >> 7) & 255;
            uint32_t product = mx * ((b & 127) | (be ? 128 : 0));
            unsigned shift = (xe ? xe - 1 : 0) + (be ? be - 1 : 0);
            int neg = (x >> 31) ^ (b >> 15) ^ undo;
            volatile uint32_t *lane = t + ((i % LANES) * OPTIONS + j) * LIMBS;
            if (!enabled) continue;
            unsigned s = shift % 32;
            add_word(lane, shift / 32, product << s, neg);
            if (s) add_word(lane, shift / 32 + 1, product >> (32 - s), neg);
        }
    }
}

static void fold(const volatile uint32_t *t, score_t out[OPTIONS], int neg) {
    for (unsigned i = 0; i < WORK; i++)
        add_word(out[(i / LIMBS) % OPTIONS].limb, i % LIMBS, t[i], neg);
}

static int compare_score(const score_t *a, const score_t *b) {
    for (int i = LIMBS - 1; i >= 0; --i) {
        uint32_t flip = i == LIMBS - 1 ? 0x80000000u : 0;
        uint32_t x = a->limb[i] ^ flip, y = b->limb[i] ^ flip;
        if (x != y) return x < y ? -1 : 1;
    }
    return 0;
}

static unsigned winner(const score_t scores[OPTIONS]) {
    unsigned best = 0;
    int tie = 0;
    for (unsigned i = 1; i < OPTIONS; i++) {
        int cmp = compare_score(scores + i, scores + best);
        if (cmp > 0) { best = i; tie = 0; }
        if (!cmp) tie = 1;
    }
    return tie ? OPTIONS : best;
}
