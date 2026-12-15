// V10 adapter. Modules borrow a range exclusively and return it before the
// next module runs. Keep clean digests and counters, never an owner snapshot.
#pragma once
#include "v10_core.h"

enum { OP_NEO = 0x4e454f0a, BPE = 1, QWEN = 2, RULES = 384,
       RULE_WORDS = 3 * RULES, MODEL_WORDS = 2048,
       ASCII_BASE = RULE_WORDS + MODEL_WORDS, MAX_TEXT = 256 };
_Static_assert(ASCII_BASE + 128 < BUS_CELL_BASE, "owner overlap");
static volatile uint32_t *const ram = (volatile uint32_t *)TAPE_ADDR;

static void emit(const void *p, unsigned n) {
    const uint8_t *b = p;
    while (n--) serial_putc((char)*b++);
}
static void get(void *p, unsigned n) {
    uint8_t *b = p;
    while (n--) {
        while (!(inb(0x3fd) & 1)) {}
        *b++ = inb(0x3f8);
    }
}
static __attribute__((noreturn)) void stop(unsigned code) {
    while (!(inb(0x3fd) & 0x40)) {}
    outb(0xf4, code);
    for (;;) __asm__ volatile ("hlt");
}
static void check(int ok, unsigned code) {
    if (!ok) { serial_putc('!'); serial_putc((char)code); stop(code); }
}
static void hash_range(unsigned offset, unsigned words, uint8_t out[32]) {
    __asm__ volatile ("" ::: "memory");
    sha256_bytes((const uint8_t *)(TAPE_ADDR + offset * 4), words * 4, out);
}
static unsigned active, layout, fault;
static uint8_t initial[32];
static void verify_idle(void) {
    uint8_t now[32];
    hash_range(0, BUS_CELL_BASE, now);
    check(!active && sha_eq(initial, now), 20);
}

typedef struct {
    uint32_t uses;
    uint8_t changed[32];
} evidence;

static volatile uint32_t *borrow(unsigned borrower) {
    verify_idle();
    check(borrower == BPE || borrower == QWEN, 21);
    active = borrower;
    return ram + (borrower == BPE ? RULE_WORDS : 0);
}
static void witness(unsigned borrower, evidence *e) {
    check(active == borrower, 22);
    if (!e->uses++) {
        hash_range(0, BUS_CELL_BASE, e->changed);
        check(!sha_eq(initial, e->changed), 23);
    }
}
static void release(unsigned borrower) {
    check(active == borrower, 24);
    active = 0;
    verify_idle();
}

// A different payload domain from graph/SAT. Only the 224-byte framing and
// SHA-256 boundary agree. The host independently pins the expected parent.
typedef struct {
    uint8_t magic[8];
    uint32_t generation, layout;
    uint8_t parent[32], tape[32], model[32], panel[32], trace[32];
    uint8_t choices[4], reserved[12], seal[32];
} capsule;
_Static_assert(sizeof(capsule) == sizeof(HoloCapV10), "V10 size");
_Static_assert(__builtin_offsetof(capsule, seal) == HOLO_CAP10_SEAL_OFF, "V10 seal");

static void extend(capsule *c, const void *bytes, unsigned n) {
    uint8_t pair[64];
    memcpy(pair, c->trace, 32);
    sha256_bytes(bytes, n, pair + 32);
    sha256_bytes(pair, sizeof pair, c->trace);
}
static void inherit(const capsule *c) {
    capsule in;
    uint8_t seal[32];
    get(&in, sizeof in);
    sha256_bytes((const uint8_t *)&in, HOLO_CAP10_SEAL_OFF, seal);
    for (unsigned i = 0; i < 8; ++i) check(in.magic[i] == c->magic[i], 7);
    check(in.generation == 1 && in.layout == layout && sha_eq(seal, in.seal)
          && sha_eq(seal, c->parent) && sha_eq(in.model, c->model)
          && sha_eq(in.panel, c->panel), 7);
    for (unsigned i = 0; i < 4; ++i) {
        check(in.choices[i] < 4, 7);
        bus_write(ram, i, 1 + in.choices[i]);
    }
}
