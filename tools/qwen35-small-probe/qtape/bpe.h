// Bounded ASCII Qwen BPE module. Physical triples are ordered by merge
// priority, subject to a reversible half-table rotation. No answer IDs.
#pragma once
#include "kernel.h"

static const volatile uint32_t *rule(unsigned rank) {
    return ram + 3 * ((rank + layout * (RULES / 2)) % RULES);
}
enum { WORD_LIMIT = 16, STRIDE = MODEL_WORDS / WORD_LIMIT };
static uint32_t sum_lane(const volatile uint32_t *weights, unsigned pos) {
    uint32_t s = 0;
    for (unsigned j = pos; j < MODEL_WORDS; j += WORD_LIMIT) s += weights[j];
    return s;
}

// Match all adjacent pairs against the resident rules. Accumulate 1-based
// rank votes into occupied head words. Read only lane sums, then uncompute
// by replaying matches. Neither the winner nor a rank array is passed in.
static void vote(volatile uint32_t *w, const uint32_t *ids, unsigned n,
                 unsigned salt, int undo) {
    for (unsigned r = 0; r < RULES; ++r) {
        const volatile uint32_t *t = rule(r);
        uint32_t a = t[0], b = t[1];
        for (unsigned j = 0; j + 1 < n; ++j) {
            if (a != ids[j] || b != ids[j+1]) continue;
            unsigned k = j + WORD_LIMIT * ((r + salt) % STRIDE);
            w[k] += undo ? -(r + 1U) : r + 1U;
        }
    }
}

static unsigned piece(const uint8_t *word, unsigned n, uint32_t *ids,
                      volatile uint32_t *w, evidence *log, int enabled) {
    check(n && n <= WORD_LIMIT, 30);
    for (unsigned j = 0; j < n; ++j) ids[j] = ram[ASCII_BASE + word[j]];
    while (n > 1) {
        uint32_t before[WORD_LIMIT];
        unsigned salt = log->uses;
        for (unsigned j = 0; j + 1 < n; ++j) before[j] = sum_lane(w, j);
        if (enabled) vote(w, ids, n, salt, 0);
        unsigned best = RULES + 1, left = 0;
        for (unsigned j = 0; j + 1 < n; ++j) {
            unsigned r = sum_lane(w, j) - before[j];
            check(r <= RULES, 31);
            if (r && r < best) { best = r; left = j; }
        }
        if (best > RULES) break;
        witness(BPE, log);
        if (fault != BPE || log->uses != 1) vote(w, ids, n, salt, 1);
        const volatile uint32_t *t = rule(best - 1);
        check(ids[left] == t[0] && ids[left+1] == t[1], 32);
        ids[left] = t[2];
        for (unsigned j = left + 1; j + 1 < n; ++j) ids[j] = ids[j+1];
        --n;
    }
    return n;
}

static int alpha(uint8_t c) {
    return ('A' <= c && c <= 'Z') || ('a' <= c && c <= 'z');
}
static int punct(uint8_t c) {
    return c == ':' || c == '-' || c == '>' || c == '.';
}
static unsigned tokenize(const uint8_t *s, unsigned length, uint32_t *out,
                         evidence *log, int enabled) {
    volatile uint32_t *w = borrow(BPE);
    unsigned count = 0;
    // Pre-tokenization for the declared grammar only. No Unicode fallback.
    for (unsigned start = 0; start < length;) {
        unsigned end = start + (s[start] == ' ');
        check(end < length, 33);
        if (alpha(s[end])) {
            while (end < length && alpha(s[end])) ++end;
        } else {
            check(punct(s[end]) || s[end] == '\n', 34);
            while (end < length && punct(s[end])) ++end;
            while (end < length && s[end] == '\n') ++end;
        }
        count += piece(s + start, end - start, out + count, w, log, enabled);
        start = end;
    }
    release(BPE);
    return count;
}
