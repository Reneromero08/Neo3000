// Integer-only BF16 dot. A bin holds at most 1024 * 255^2 signed units.
// The two arbitrary words at each exponent are always added modulo 2^32.
#pragma once
#include <stdint.h>

enum { WIDTH = 1024, BINS = 512, LIMBS = 18 };
typedef struct { int16_t mant; uint16_t slot; } part;
static part factors[65536], input[WIDTH];
static uint32_t base[2][BINS];

static void prepare(void) {
    for (unsigned x = 0; x < 65536; ++x) {
        unsigned e = (x >> 7) & 255;
        int m = (x & 127) + (e ? 128 : 0);
        factors[x] = (part){ (x >> 15) ? -m : m, e ? e-1 : 0 };
    }
}

static int load_hidden(const uint16_t *h) {
    for (unsigned i = 0; i < WIDTH; ++i) {
        if ((h[i] & 0x7f80U) == 0x7f80U) return 0;
        input[i] = factors[h[i]];
        input[i].slot += (i & 1) * BINS;
    }
    return 1;
}

static void baseline(const volatile uint32_t *p, uint32_t *out) {
    for (unsigned j = 0; j < BINS; ++j) out[j] = p[j] + p[j+BINS];
}

static void scatter(volatile uint32_t *p, const volatile uint16_t *row, int inverse) {
    for (unsigned k = 0; k < WIDTH; ++k) {
        unsigned i = inverse ? WIDTH-1-k : k;
        part x = input[i], y = factors[row[i]];
        unsigned j = x.slot + y.slot;
        uint32_t a = (uint32_t)(x.mant * y.mant);
        p[j] += inverse ? 0U-a : a;
    }
}

// Reconstruct the signed integer in units of 2^-266 from folded changes.
// A 32-bin block fits int64, including the signed carry. Shift unsigned.
static void extract(const volatile uint32_t *p, const uint32_t *initial, uint32_t *out) {
    int32_t carry = 0;
    for (unsigned k = 0; k < BINS; k += 32) {
        uint64_t sum = (uint64_t)(int64_t)carry;
        for (unsigned b = 0; b < 32; ++b) {
            unsigned j = k+b;
            int32_t delta = (int32_t)(p[j] + p[j+BINS] - initial[j]);
            sum += (uint64_t)(int64_t)delta << b;
        }
        out[k/32] = (uint32_t)sum;
        carry = (int32_t)(sum >> 32);
    }
    out[16] = (uint32_t)carry;
    out[17] = carry < 0 ? ~0U : 0;
}

// One final round to nearest, ties to even. Return infinity on overflow:
// the caller must reject it before hashing or making any decision.
static uint32_t rounded(uint32_t *a) {
    uint32_t sign = a[LIMBS-1] & 0x80000000U;
    if (sign) {
        unsigned c = 1;
        for (unsigned i = 0; i < LIMBS; ++i) {
            a[i] = ~a[i]+c;
            c = c && !a[i];
        }
    }
    int i = LIMBS-1;
    while (i >= 0 && !a[i]) --i;
    if (i < 0) return 0;
    unsigned top = (unsigned)i*32 + 31 - __builtin_clz(a[i]);
    if (top > 393) return sign | 0x7f800000U;
    // Smallest normal has top bit 140. Subnormal spacing is 2^117 units.
    unsigned shift = top > 140 ? top-23 : 117;
    unsigned j = shift/32, pos = shift%32;
    uint32_t q = a[j] >> pos;
    if (pos) q |= a[j+1] << (32-pos);
    unsigned g = (shift-1)/32, bit = (shift-1)%32;
    uint32_t sticky = a[g] & ((1U << bit)-1);
    for (unsigned k = 0; k < g; ++k) sticky |= a[k];
    if (((a[g] >> bit) & 1U) && (sticky || (q & 1U))) ++q;
    return sign | (q + ((shift-117) << 23));
}

static uint32_t order_key(uint32_t x) {
    if (!(x & 0x7fffffffU)) x = 0;
    return x >> 31 ? ~x : x ^ 0x80000000U;
}
