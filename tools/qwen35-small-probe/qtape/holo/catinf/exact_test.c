#include <stdint.h>
#include <string.h>
#include "loop.h"

static void witness(unsigned step) { (void)step; }
static void bank_seal(unsigned index) { (void)index; }

enum { TAPE_GUARD = 32 };

static F tape_mem[TAPE_GUARD + USED + TAPE_GUARD];
static F tape_save[TAPE_GUARD + USED + TAPE_GUARD];
static F backing_save[USED];
static uint32_t rng_state;

static B t_down[WIDTH][FF];
static B t_left[FF][WIDTH];
static B t_up[FF][WIDTH];
static F t_post[WIDTH];
static F t_x0[WIDTH];
static F t_xref[WIDTH];
static B t_hidden_ref[FF];

static B rnd_x[USED];
static B rnd_w[USED];

#define T_CHECK(cond, code) do { if (!(cond)) return (code); } while (0)

static uint32_t t_next(void) {
    rng_state = rng_state * 1664525u + 1013904223u;
    return rng_state;
}

static void t_set_mode(unsigned mode) {
    cat_mode = mode;
    cat_fired = 0;
    cat_error = 0;
    cat_count = 0;
    numeric_error = 0;
}

static void t_fill_owner(unsigned kind, uint32_t seed) {
    unsigned i;
    rng_state = seed;
    for (i = 0; i < TAPE_GUARD; i++)
        tape_mem[i] = (F)(0xa5a50000u ^ (kind << 8) ^ i);
    for (i = 0; i < USED; i++) {
        F v;
        if (kind == 0)
            v = (F)(0xffffffffu - (i & 255u));
        else if (kind == 1)
            v = (F)t_next();
        else
            v = (F)(0x80000000u | (t_next() >> 1));
        tape_mem[TAPE_GUARD + i] = v;
    }
    for (i = TAPE_GUARD + USED; i < TAPE_GUARD + USED + TAPE_GUARD; i++)
        tape_mem[i] = (F)(0x5a5a0000u ^ (kind << 8) ^ (i & 255u));
    for (i = 0; i < USED; i++) {
        if (kind == 0)
            backing[i] = 0u;
        else if (kind == 1)
            backing[i] = (F)t_next();
        else
            backing[i] = (F)(0xffffffffu ^ (F)i);
    }
    loan = (volatile F *)(tape_mem + TAPE_GUARD);
    memcpy(tape_save, tape_mem, sizeof tape_mem);
    memcpy(backing_save, backing, sizeof backing);
}

static void t_restore_tape(void) {
    memcpy(tape_mem, tape_save, sizeof tape_mem);
    memcpy(backing, backing_save, sizeof backing);
    loan = (volatile F *)(tape_mem + TAPE_GUARD);
}

static int t_tape_unchanged(void) {
    if (loan != (volatile F *)(tape_mem + TAPE_GUARD))
        return 0;
    if (memcmp(tape_mem, tape_save, sizeof tape_mem) != 0)
        return 0;
    if (memcmp(backing, backing_save, sizeof backing) != 0)
        return 0;
    return 1;
}

static void t_random_bf16(B *x, B *w, unsigned width, uint32_t seed) {
    unsigned i;
    rng_state = seed;
    for (i = 0; i < width; i++) {
        uint32_t r1 = t_next();
        uint32_t r2 = t_next();
        unsigned e1 = 100u + ((r1 >> 16) % 41u);
        unsigned e2 = 100u + ((r2 >> 16) % 41u);
        x[i] = (B)((r1 & 0x8000u) | (e1 << 7) | (r1 & 0x7fu));
        w[i] = (B)((r2 & 0x8000u) | (e2 << 7) | (r2 & 0x7fu));
    }
}

static void t_init_patterns(void) {
    static const B pat_b[8] = {
    (B)0x3B80u, (B)0x3BC0u, (B)0x3C00u, (B)0x3C40u,
    (B)0x3B80u, (B)0x3BC0u, (B)0x3C00u, (B)0x3C40u
    };
    static const F pat_f[8] = {
        0x3f800000u, 0x3f000000u, 0x3f400000u, 0x3fc00000u,
        0x3e800000u, 0x3fa00000u, 0x3f200000u, 0x3ff00000u
    };
    unsigned i, j;
    for (i = 0; i < WIDTH; i++) {
        t_post[i] = pat_f[i & 7u];
        t_x0[i] = pat_f[(i >> 1) & 7u];
    }
    for (i = 0; i < WIDTH; i++)
        for (j = 0; j < FF; j++)
            t_down[i][j] = pat_b[(i * 3u + j * 5u) & 7u];
    for (i = 0; i < FF; i++) {
        for (j = 0; j < WIDTH; j++) {
            t_left[i][j] = pat_b[(i + j * 2u) & 7u];
            t_up[i][j] = pat_b[(i * 2u + j * 3u + 1u) & 7u];
        }
    }
}

static int t_finish_owner_tests(void) {
    unsigned owner;
    t_init_patterns();
    for (owner = 0; owner < 3; owner++) {
        t_fill_owner(owner, 0x12345678u + owner * 0x9e3779b9u);

        t_set_mode(0);
        memcpy(x, t_x0, sizeof x);
        finish(t_post, t_down, t_left, t_up);
        T_CHECK(cat_error == 0, 10 + owner);
        T_CHECK(cat_fired == 0, 20 + owner);
        T_CHECK(numeric_error == 0, 30 + owner);
        T_CHECK(cat_count == (uint64_t)WIDTH * (uint64_t)FF, 40 + owner);
        T_CHECK(t_tape_unchanged(), 50 + owner);
        memcpy(t_xref, x, sizeof x);
        memcpy(t_hidden_ref, hidden, sizeof hidden);

        t_restore_tape();
        t_set_mode(1);
        memcpy(x, t_x0, sizeof x);
        finish(t_post, t_down, t_left, t_up);
        T_CHECK(cat_error == 0, 60 + owner);
        T_CHECK(cat_fired == 0, 70 + owner);
        T_CHECK(numeric_error == 0, 80 + owner);
        T_CHECK(t_tape_unchanged(), 90 + owner);
        T_CHECK(memcmp(x, t_xref, sizeof x) == 0, 100 + owner);
        T_CHECK(memcmp(hidden, t_hidden_ref, sizeof hidden) == 0, 110 + owner);
    }
    return 0;
}

static int t_random_project_tests(void) {
    static const unsigned widths[4] = {1u, 9u, 64u, FF};
    unsigned t;
    for (t = 0; t < 4; t++) {
        unsigned width = widths[t];
        F ref, got;
        t_random_bf16(rnd_x, rnd_w, width, 0x31415926u + t * 0x1020304u);
        t_fill_owner((t + 1u) % 3u, 0x27182818u + t * 0x9e3779b9u);

        t_set_mode(1);
        ref = cat_project(rnd_x, rnd_w, width);
        T_CHECK(numeric_error == 0, 120 + t);
        T_CHECK(cat_error == 0, 130 + t);
        T_CHECK(t_tape_unchanged(), 140 + t);

        t_restore_tape();
        t_set_mode(0);
        got = cat_project(rnd_x, rnd_w, width);
        T_CHECK(numeric_error == 0, 150 + t);
        T_CHECK(cat_error == 0, 160 + t);
        T_CHECK(cat_fired == 0, 170 + t);
        T_CHECK(got == ref, 180 + t);
        T_CHECK(cat_count == (uint64_t)width, 190 + t);
        T_CHECK(t_tape_unchanged(), 200 + t);
    }
    return 0;
}

static int t_mode2_test(void) {
    F valid, refused;
    t_random_bf16(rnd_x, rnd_w, 16u, 0x600dbeefu);
    t_fill_owner(2u, 0x11223344u);

    t_set_mode(1);
    valid = cat_project(rnd_x, rnd_w, 16u);
    T_CHECK(numeric_error == 0, 210);
    T_CHECK(cat_error == 0, 211);
    T_CHECK(t_tape_unchanged(), 212);

    t_restore_tape();
    t_set_mode(2);
    refused = cat_project(rnd_x, rnd_w, 16u);
    T_CHECK(cat_fired == 1, 220);
    T_CHECK(cat_error == 1, 221);
    T_CHECK(numeric_error == 1, 222);
    T_CHECK(refused != valid, 223);
    T_CHECK(t_tape_unchanged(), 224);
    return 0;
}

static int t_mode3_test(void) {
    F valid, flipped;
    unsigned i;
    t_random_bf16(rnd_x, rnd_w, 8u, 0x0badf00du);
    rnd_x[0] = (B)((rnd_x[0] & 0x807fu) | (140u << 7));
    rnd_w[0] = (B)((rnd_w[0] & 0x807fu) | (140u << 7));
    for (i = 1; i < 8u; i++) {
        rnd_x[i] = (B)((rnd_x[i] & 0x807fu) | (100u << 7));
        rnd_w[i] = (B)((rnd_w[i] & 0x807fu) | (100u << 7));
    }
    t_fill_owner(1u, 0x55667788u);

    t_set_mode(1);
    valid = cat_project(rnd_x, rnd_w, 8u);
    T_CHECK(numeric_error == 0, 310);
    T_CHECK(cat_error == 0, 311);
    T_CHECK(t_tape_unchanged(), 312);

    t_restore_tape();
    t_set_mode(3);
    flipped = cat_project(rnd_x, rnd_w, 8u);
    T_CHECK(cat_fired == 1, 320);
    T_CHECK(cat_error == 0, 321);
    T_CHECK(numeric_error == 0, 322);
    T_CHECK(flipped != valid, 323);
    T_CHECK(cat_count == 8u, 324);
    T_CHECK(t_tape_unchanged(), 325);
    return 0;
}

int main(void) {
    int rc;
    rc = t_finish_owner_tests();
    if (rc)
        return rc;
    rc = t_random_project_tests();
    if (rc)
        return rc;
    rc = t_mode2_test();
    if (rc)
        return rc;
    rc = t_mode3_test();
    if (rc)
        return rc;
    return 0;
}
