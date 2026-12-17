#include "model.h"
#include <assert.h>
#include <stdint.h>
#include <string.h>

enum {
    FT_GUARD = 8u,
    FT_RESERVED = 32u,
    FT_TAPE_WORDS = FT_GUARD + USED + FT_RESERVED + FT_GUARD
};

/* Small positive normal BF16 values:
 * 2^-8, 1.5*2^-8, 2^-7, 1.5*2^-7. */
static const B ft_bf16[4] = {
    (B)0x3B80u, (B)0x3BC0u, (B)0x3C00u, (B)0x3C40u
};

static B ft_down[WIDTH][FF];
static B ft_left[FF][WIDTH];
static B ft_up[FF][WIDTH];
static F ft_post[WIDTH];

static F ft_x_expected[WIDTH];
static F ft_tape[FT_TAPE_WORDS];
static uint32_t ft_tape_expected[FT_TAPE_WORDS];

static uint32_t ft_mix(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    v ^= v >> 16;
    return v;
}

static void ft_init_weights(void) {
    F one = fixed_to_float32(1ULL << 20, 20u);
    for (unsigned i = 0; i < WIDTH; i++) {
        ft_post[i] = one;
        for (unsigned j = 0; j < FF; j++) {
            ft_down[i][j] = ft_bf16[(i + 5u * j) & 3u];
        }
    }
    for (unsigned j = 0; j < FF; j++) {
        for (unsigned i = 0; i < WIDTH; i++) {
            ft_left[j][i] = ft_bf16[(i + j) & 3u];
            ft_up[j][i] = ft_bf16[(i + 3u * j) & 3u];
        }
    }
}

static void ft_init_tape(void) {
    for (unsigned k = 0; k < FT_TAPE_WORDS; k++) {
        uint32_t v;
        if (k < FT_GUARD) {
            v = 0xC0DE0000u ^ (k * 0x00010001u);
        } else if (k < FT_GUARD + USED) {
            unsigned body = k - FT_GUARD;
            if (body == 0) {
                v = 0xFFFFFFFFu;
            } else if (body == 1) {
                v = 0x80000000u;
            } else if (body == 2) {
                v = 0x7FFFFFFFu;
            } else {
                v = ft_mix(0x9E3779B9u * (body + 1u));
            }
            if (v == 0) v = 0x5A5A5A5Au;
        } else if (k < FT_GUARD + USED + FT_RESERVED) {
            unsigned tail = k - FT_GUARD - USED;
            v = 0x0BADF00Du ^ (tail * 0x01010101u);
        } else {
            unsigned tail = k - FT_GUARD - USED - FT_RESERVED;
            v = 0xA5A50000u ^ (tail * 0x00010001u);
        }
        ft_tape[k] = (F)v;
        ft_tape_expected[k] = v;
    }
    loan = ft_tape + FT_GUARD;
}

static void ft_restore_tape(void) {
    for (unsigned k = 0; k < FT_TAPE_WORDS; k++) {
        ft_tape[k] = (F)ft_tape_expected[k];
    }
    loan = ft_tape + FT_GUARD;
}

static int ft_check_tape(void) {
    for (unsigned k = 0; k < FT_GUARD; k++) {
        if ((uint32_t)ft_tape[k] != ft_tape_expected[k]) return 11;
    }
    for (unsigned k = 0; k < USED; k++) {
        unsigned pos = FT_GUARD + k;
        if ((uint32_t)ft_tape[pos] != ft_tape_expected[pos]) return 12;
    }
    for (unsigned k = 0; k < FT_RESERVED; k++) {
        unsigned pos = FT_GUARD + USED + k;
        if ((uint32_t)ft_tape[pos] != ft_tape_expected[pos]) return 13;
    }
    for (unsigned k = 0; k < FT_GUARD; k++) {
        unsigned pos = FT_GUARD + USED + FT_RESERVED + k;
        if ((uint32_t)ft_tape[pos] != ft_tape_expected[pos]) return 14;
    }
    return 0;
}

static void ft_init_scene(void) {
    for (unsigned i = 0; i < WIDTH; i++) {
        x[i] = fixed_to_float32((uint64_t)(1u + (i & 7u)), 4u);
        u[i] = ft_bf16[(i * 3u) & 3u];
    }
    numeric_error = 0;
}

int main(void) {
    ft_init_weights();
    ft_init_tape();
    ft_init_scene();

    cat_mode = 1;
    numeric_error = 0;
    finish(ft_post, ft_down, ft_left, ft_up);
    assert(!numeric_error);
    if (numeric_error) return 1;

    int rc = ft_check_tape();
    assert(rc == 0);
    if (rc != 0) return rc;

    for (unsigned i = 0; i < WIDTH; i++) {
        ft_x_expected[i] = x[i];
    }

    ft_restore_tape();
    ft_init_scene();
    cat_mode = 0;
    numeric_error = 0;
    finish(ft_post, ft_down, ft_left, ft_up);
    assert(!numeric_error);
    if (numeric_error) return 2;

    rc = ft_check_tape();
    assert(rc == 0);
    if (rc != 0) return rc;

    int same = (memcmp(x, ft_x_expected, sizeof x) == 0);
    assert(same);
    if (!same) return 4;

    return 0;
}
