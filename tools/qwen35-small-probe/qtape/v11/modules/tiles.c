// Independently selectable head. Finish one candidate at a time, placing
// contiguous 64-column tiles in contiguous 576-bit lanes. The reference
// implementation instead stripes columns modulo 16 across the four rows.
#include "../module.h"
#include "../../head.h"

_Static_assert((int)WORK == (int)NEO_RULE_WORDS && WIDTH % LANES == 0, "tile geometry");

static void tile(volatile uint32_t *dst, const uint32_t *h, const volatile uint16_t *w,
                 unsigned flip, int undo) {
    for (unsigned k = 0; k < WIDTH; ++k) {
        unsigned i = undo ? WIDTH - 1 - k : k;
        unsigned x = h[i], y = w[i ^ flip];
        unsigned a = (x >> 23) & 255, b = (y >> 7) & 255;
        // The integer factors already use the minimum exponent in each
        // format. Exponent fields 0 and 1 therefore both shift by zero.
        unsigned bits = (a ? a-1U : 0U) + (b ? b-1U : 0U);
        uint32_t product = ((x & 0x7fffffU) | (a ? 0x800000U : 0)) *
                           ((y & 0x7fU) | (b ? 0x80U : 0));
        unsigned word = bits / 32, shift = bits % 32;
        int neg = (x >> 31) ^ (y >> 15) ^ undo;
        volatile uint32_t *lane = dst + (i / (WIDTH / LANES)) * LIMBS;
        add_word(lane, word, product << shift, neg);
        if (shift) add_word(lane, word+1, product >> (32-shift), neg);
    }
}

static void reduce(const volatile uint32_t *p, uint32_t *score, int neg) {
    for (unsigned j = 0; j < LIMBS; ++j)
        for (unsigned i = 0; i < LANES; ++i) add_word(score, j, p[i*LIMBS+j], neg);
}

static unsigned apply(const neo_call *c) {
    if (c->length != WIDTH) return 0;
    for (unsigned row = 0; row < OPTIONS; ++row) {
        volatile uint32_t *p = c->loan + row * LANES * LIMBS;
        const volatile uint16_t *w = (const volatile uint16_t *)c->owner + row * WIDTH;
        uint32_t *score = c->output + row * LIMBS;
        unsigned flip = c->layout ? WIDTH/2 : 0;
        reduce(p, score, 1);
        if (c->write_enabled) tile(p, c->input, w, flip, 0);
        reduce(p, score, 0);
    }
    if (c->write_enabled) c->mark();
    if (c->write_enabled && !c->omit_inverse) {
        for (unsigned r = OPTIONS; r > 0; --r) {
            unsigned row = r - 1;
            tile(c->loan + row * LANES * LIMBS, c->input,
                 (const volatile uint16_t *)c->owner + row * WIDTH,
                 c->layout ? WIDTH/2 : 0, 1);
        }
    }
    return NEO_SCORES;
}

static const neo_module tiles = {NEO_HEAD_SPEC(201, 0), apply};
NEO_REGISTER(tiles);
