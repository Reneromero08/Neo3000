// V10's exact interleaved accumulator, behind the V11 module interface.
#include "../module.h"
#include "../../head.h"

_Static_assert((int)WORK == (int)NEO_RULE_WORDS && sizeof(score_t) * OPTIONS ==
               sizeof(uint32_t) * NEO_SCORES, "row geometry");

static unsigned apply(const neo_call *c) {
    if (c->length != WIDTH) return 0;
    const volatile uint16_t *rows = (const volatile uint16_t *)c->owner;
    score_t *scores = (score_t *)c->output;
    unsigned flip = c->layout ? WIDTH / 2 : 0;
    fold(c->loan, scores, 1);
    scatter(c->loan, c->input, rows, flip, 0, c->write_enabled);
    if (c->write_enabled) c->mark();
    fold(c->loan, scores, 0);
    if (c->write_enabled && !c->omit_inverse) scatter(c->loan, c->input, rows, flip, 1, 1);
    return NEO_SCORES;
}

static const neo_module rows = {NEO_HEAD_SPEC(200, 0), apply};
NEO_REGISTER(rows);
