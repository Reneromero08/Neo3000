#pragma once
#include "module.h"

typedef struct {
    uint32_t abi, generation, layout, lex_id, head_id;
    uint8_t domain[32];  // identity of this fixture or application
} neo_plan;

typedef struct { const neo_module *lex, *head; } neo_pair;
enum {
    BAD_PLAN = 50, BAD_REGISTRY, BAD_SPAN, BAD_CONTRACT, UNAVAILABLE, BAD_MODEL,
    BAD_STAGE, BAD_PANEL, BAD_RETURN, REENTRY, BAD_OUTPUT
};

static inline int span_ok(neo_span a, uint32_t limit) {
    return a.count && a.first < limit && a.count <= limit - a.first;
}
static inline int spans_equal(neo_span a, neo_span b) {
    return a.first == b.first && a.count == b.count;
}
static inline unsigned validate_module(const neo_module *m, uint32_t work_words) {
    if (!m || !m->apply || !m->spec.id) return BAD_REGISTRY;
    const neo_spec *s = &m->spec;
    if (!span_ok(s->owner, work_words) || !span_ok(s->loan, work_words) ||
        (s->owner.first < s->loan.first + s->loan.count &&
         s->loan.first < s->owner.first + s->owner.count)) return BAD_SPAN;
    const neo_spec lex = NEO_LEX_SPEC(0, 0), head = NEO_HEAD_SPEC(0, 0);
    const neo_spec *profile = s->role == NEO_LEX ? &lex : &head;
    if (s->abi != NEO_ABI || s->role != profile->role ||
        s->input_kind != profile->input_kind || s->output_kind != profile->output_kind ||
        !spans_equal(s->loan, profile->loan) || !spans_equal(s->owner, profile->owner) ||
        s->scratch_words > NEO_MAX_SCRATCH || s->return_policy != NEO_EXACT_RETURN)
        return BAD_CONTRACT;
    return 0;
}

// Entire registration and both roles are checked without touching the bus,
// tenant bytes, scratch or a module callback. Publish the pair atomically.
static inline unsigned admit(const neo_plan *plan, const neo_module *const *modules,
                             unsigned count, unsigned work_words, neo_pair *out) {
    neo_pair pair = {0};
    *out = pair;
    if (plan->abi != NEO_ABI || plan->layout > 1 ||
        plan->generation < 1 || plan->generation > 2 ||
        plan->lex_id == plan->head_id || work_words < NEO_CHARS + 128) return BAD_PLAN;
    for (unsigned i = 0; i < count; ++i) {
        unsigned err = validate_module(modules[i], work_words);
        if (err) return err;
        uint32_t key = modules[i]->spec.id;
        for (unsigned j = 0; j < i; ++j)
            if (modules[j]->spec.id == key) return BAD_REGISTRY;
        if (key == plan->lex_id) pair.lex = modules[i];
        if (key == plan->head_id) pair.head = modules[i];
    }
    if (!pair.lex || !pair.head) return UNAVAILABLE;
    if (pair.lex->spec.role != NEO_LEX || pair.head->spec.role != NEO_HEAD)
        return BAD_CONTRACT;
    *out = pair;
    return 0;
}
