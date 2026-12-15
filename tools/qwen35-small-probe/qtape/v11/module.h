// Public interface for trusted, separately compiled NEO modules. No V10
// globals, physical addresses, transport, LLVM runtime or host ABI.
#pragma once
#include <stdint.h>

enum {
    NEO_ABI = 11, NEO_OPCODE = 0x4e454f0b,
    NEO_LEX = 1, NEO_HEAD = 2,
    NEO_ASCII = 1, NEO_TOKEN_IDS = 2, NEO_F32 = 3, NEO_I576 = 4,
    NEO_EXACT_RETURN = 1, NEO_MAX_SCRATCH = 64,
    NEO_RULES = 384, NEO_RULE_WORDS = 3 * NEO_RULES, NEO_WEIGHTS = 2048,
    NEO_CHARS = NEO_RULE_WORDS + NEO_WEIGHTS, NEO_INPUT = 256,
    NEO_WIDTH = 1024, NEO_SCORES = 4 * 18
};

typedef struct { uint32_t first, count; } neo_span; // half-open Q32 words
typedef struct {
    uint32_t abi, id, role, input_kind, output_kind;
    neo_span owner, loan;
    uint32_t scratch_words, return_policy;
} neo_spec;

typedef struct {
    const volatile uint32_t *owner;
    volatile uint32_t *loan;
    const volatile uint32_t *ascii;  // read-only, only supplied to NEO_LEX
    uint32_t *scratch;
    const void *input;
    uint32_t *output;
    uint32_t length, layout;
    int write_enabled, omit_inverse;
    void (*mark)(void); // report a nonempty contribution before undo
} neo_call;

// Return the output element count, zero on failure. Never emit a result
// or retain a pointer. The kernel verifies return before publishing.
typedef struct {
    neo_spec spec;
    unsigned (*apply)(const neo_call *);
} neo_module;

// Each object contributes one immutable descriptor to the linked image.
// Register pointers so section alignment cannot put gaps between records.
#define NEO_REGISTER(symbol) \
    static const neo_module *const registered_##symbol \
        __attribute__((used, section("neo_modules"), aligned(sizeof(void *)))) = &(symbol)

#define NEO_LEX_SPEC(key, clean) \
    {NEO_ABI, key, NEO_LEX, NEO_ASCII, NEO_TOKEN_IDS, {0, NEO_RULE_WORDS}, \
     {NEO_RULE_WORDS, NEO_WEIGHTS}, clean, NEO_EXACT_RETURN}
#define NEO_HEAD_SPEC(key, clean) \
    {NEO_ABI, key, NEO_HEAD, NEO_F32, NEO_I576, {NEO_RULE_WORDS, NEO_WEIGHTS}, \
     {0, NEO_RULE_WORDS}, clean, NEO_EXACT_RETURN}
