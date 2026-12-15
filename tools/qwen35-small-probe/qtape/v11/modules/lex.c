// Same bounded ASCII grammar as the reference. No kernel includes, access
// to the model or a built-in lookup answer. Ranks are 1-based.
#include "../module.h"

enum { LIMIT = 16, STRIDE = NEO_WEIGHTS / LIMIT };

static const volatile uint32_t *rule(const neo_call *c, unsigned rank) {
    return c->owner + 3 * ((rank + c->layout * (NEO_RULES/2)) % NEO_RULES);
}

static uint32_t lane(const neo_call *c, unsigned j) {
    uint32_t total = 0;
    for (; j < NEO_WEIGHTS; j += LIMIT) total += c->loan[j];
    return total;
}

static void vote(const neo_call *c, const uint32_t *ids, unsigned n, unsigned salt, int undo) {
    for (unsigned r = 0; r < NEO_RULES; ++r) {
        const volatile uint32_t *t = rule(c, r);
        uint32_t a = t[0], b = t[1];
        for (unsigned j = 0; j + 1 < n; ++j) {
            if (a == ids[j] && b == ids[j+1]) {
                unsigned k = j + LIMIT * ((r + salt) % STRIDE);
                c->loan[k] += undo ? -(r+1U) : r+1U;
            }
        }
    }
}

static int alpha(unsigned c) {
    return ('a' <= c && c <= 'z') || ('A' <= c && c <= 'Z');
}
static int punct(unsigned c) {
    return c == ':' || c == '-' || c == '>' || c == '.';
}
static unsigned apply(const neo_call *c) {
    const uint8_t *s = c->input;
    unsigned count = 0, merges = 0;
    if (!c->length || c->length > NEO_INPUT) return 0;
    for (unsigned start = 0; start < c->length;) {
        unsigned end = start + (s[start] == ' ');
        if (end == c->length) return 0;
        if (alpha(s[end])) {
            while (end < c->length && alpha(s[end])) ++end;
        } else {
            if (!punct(s[end]) && s[end] != '\n') return 0;
            while (end < c->length && punct(s[end])) ++end;
            while (end < c->length && s[end] == '\n') ++end;
        }
        unsigned n = end - start;
        if (!n || n > LIMIT) return 0;
        uint32_t *ids = c->output + count;
        for (unsigned j = 0; j < n; ++j) ids[j] = c->ascii[s[start+j]];
        while (n > 1) {
            for (unsigned j = 0; j + 1 < n; ++j) c->scratch[j] = lane(c, j);
            if (c->write_enabled) vote(c, ids, n, merges, 0);
            unsigned best = NEO_RULES+1, left = 0;
            for (unsigned j = 0; j + 1 < n; ++j) {
                unsigned r = lane(c, j) - c->scratch[j];
                if (r > NEO_RULES) return 0;
                if (r && r < best) { best = r; left = j; }
            }
            if (best > NEO_RULES) break;
            c->mark();
            if (!(c->omit_inverse && !merges)) vote(c, ids, n, merges, 1);
            ++merges;
            const volatile uint32_t *t = rule(c, best-1);
            if (t[0] != ids[left] || t[1] != ids[left+1]) return 0;
            ids[left] = t[2];
            for (unsigned j = left+1; j+1 < n; ++j) ids[j] = ids[j+1];
            --n;
        }
        start = end;
        count += n;
    }
    return count;
}

static const neo_module lex = {NEO_LEX_SPEC(100, LIMIT), apply};
NEO_REGISTER(lex);
