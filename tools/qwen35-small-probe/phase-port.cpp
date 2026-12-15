// SPDX-License-Identifier: GPL-2.0-or-later
// Run this separate static process under QEMU linux-user. It has no model,
// task text, source links, neural predictions, expected answers, or VM devices.
#include "adaptive.h"
#include "phase_tape_common.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {
using namespace adaptive;

void check(bool ok) {
    if (!ok) throw std::runtime_error("phase port invariant");
}

uint16_t pack(const replies & y) {
    uint16_t word = 0;
    for (int i = 0; i < 5; ++i) word |= uint16_t(y[i]) << (2 * i);
    return word;
}

// Unrank just one coordinate, without retaining the four images.
symbol at(unsigned rank, unsigned index) {
    unsigned mask = 15;
    for (unsigned i = 0; i <= index; ++i) {
        unsigned q = rank % (4 - i);
        rank /= 4 - i;
        unsigned available = mask;
        while (q--) available &= available - 1;
        unsigned v = __builtin_ctz(available);
        if (i == index) return symbol(v);
        mask ^= 1u << v;
    }
    throw std::invalid_argument("invalid permutation coordinate");
}

struct address {
    uint16_t word;
    unsigned rank = 24;
    std::array<edit, 2> tail;
    symbol reply(int i) const { return (word >> (2 * i)) & 3; }

    symbol probe(int i, unsigned trial) const {
        const edit action = i == 0 ? jk : i == 1 ? jl : i == 2 ? jm : tail[i-3];
        return action(at(trial, i == 4 ? 3 : i));
    }

    explicit address(uint16_t code) : word(code), tail(finish(reply(0), reply(1), reply(2))) {
        unsigned seen = 0;
        for (int i = 0; i < 5; ++i) seen |= 1u << reply(i);
        if (code >= 1024 || __builtin_popcount(seen) < 3) throw std::invalid_argument("bad support");
        // Equality survives any permutation of the output alphabet.
        for (unsigned trial = 0; trial < 24; ++trial) {
            bool match = true;
            for (int i = 1; i < 5 && match; ++i) {
                for (int j = 0; j < i; ++j) {
                    if ((reply(i) == reply(j)) != (probe(i, trial) == probe(j, trial))) {
                        match = false;
                        break;
                    }
                }
            }
            if (match) {
                if (rank != 24) throw std::invalid_argument("ambiguous word");
                rank = trial;
            }
        }
        if (rank == 24) throw std::invalid_argument("impossible word");
    }

    symbol f(symbol i) const { return at(rank, i); }
    symbol g(symbol i) const {
        unsigned missing = 15;
        for (int k = 0; k < 5; ++k) {
            if (probe(k, rank) == i) return reply(k);
            missing &= ~(1u << reply(k));
        }
        check(__builtin_popcount(missing) == 1);
        return symbol(__builtin_ctz(missing));
    }

    uint16_t transform(int op) const {
        check(op == 'F' || op == 'G' || op == 'U');
        return pack(inquire([&](symbol i, edit swap) {
            symbol v = swap(f(op == 'F' ? 3-i : i));
            if (op == 'G') v = jk(km(lm(v)));
            if (op == 'U') v = lm(km(jk(v)));
            return g(v);
        }));
    }
};

// Fold the learned mean into the eighth column. The input is an individual
// address, never the composed answer. Return one dense input vector per read.
struct factors {
    double u[1024][8], svh[8][8];
    void project(unsigned col, float * out) const {
        check(col < 8);
        for (int d = 0; d < 1024; ++d) {
            double x = 0;
            for (int k = 0; k < 8; ++k) x += u[d][k] * svh[k][col];
            out[d] = float(x);
            check(std::isfinite(out[d]));
        }
    }
};

void send(const void * p, size_t n) {
    check(fwrite(p, 1, n, stdout) == n && !fflush(stdout));
}

void serve() {
    factors basis{};
    uint16_t word;
    check(fread(&basis, 1, sizeof basis, stdin) == sizeof basis);
    check(fread(&word, 1, sizeof word, stdin) == sizeof word);
    (void) address{word};
    phase_tape_state_t tape{};
    check(phase_tape_init(&tape) == PHASE_TAPE_OK);
    // For this tiny domain the exact 10 bits are an injective digest.
    auto begin = [&] {
        check(!phase_tape_prepare(&tape, word) && !phase_tape_dispatch(&tape));
    };
    auto finish_read = [&] {
        check(!phase_tape_complete_return(&tape, word) && tape.receipt_released);
        check(!phase_tape_ack(&tape) && tape.lifecycle == PHASE_LIFE_SPENT);
    };
    begin();
    int state = 0;
    while (true) {
        int cmd = fgetc(stdin);
        if (cmd >= '0' && cmd <= '7') {
            const address a(word);
            const int slot = cmd - '0';
            float row[1024];
            basis.project(slot < 4 ? a.f(slot) : 4 + a.g(slot - 4), row);
            send(row, sizeof row);
        } else if (cmd == 'F' || cmd == 'G' || cmd == 'U') {
            check((state == 0 && cmd != 'U') || (state == 'F' && cmd == 'F') ||
                  (state == 'G' && cmd == 'U'));
            const auto next = address(word).transform(cmd);
            check(next != word);
            word = next;
            if (state) {
                finish_read();
                begin();
                state = 0;
            } else {
                state = cmd;
            }
        } else {
            check(cmd == 'X' && !state);
            finish_read();
            send(&word, sizeof word);
            send(&tape.generation, sizeof tape.generation);
            return;
        }
    }
}

void test() {
    unsigned accepted = 0;
    for (uint16_t code = 0; code < 1024; ++code) {
        try {
            address a(code);
            ++accepted;
            check(address(a.transform('F')).transform('F') == code);
            check(address(a.transform('G')).transform('U') == code);
        } catch (const std::invalid_argument &) {}
    }
    check(accepted == 576);
    table f = alphabet;
    do {
        table g = alphabet;
        do {
            const address a(pack(inquire([&](symbol i, edit e) { return g[e(f[i])]; })));
            const address b(a.transform('F')), c(a.transform('G'));
            for (auto i : alphabet) {
                check(a.f(i) == f[i] && a.g(i) == g[i]);
                check(b.f(i) == f[3-i] && b.g(i) == g[i]);
                check(c.f(i) == f[i] && c.g(i) == g[jk(km(lm(i)))]);
                check(address(b.transform('F')).g(i) == g[i]);
                check(address(c.transform('U')).f(i) == f[i]);
            }
        } while (std::next_permutation(g.begin(), g.end()));
    } while (std::next_permutation(f.begin(), f.end()));
    phase_tape_state_t tape{};
    check(!phase_tape_init(&tape) && !phase_tape_prepare(&tape, 1) && !phase_tape_dispatch(&tape));
    check(phase_tape_complete_return(&tape, 2) == PHASE_TAPE_ERROR_DIGEST);
    check(!tape.receipt_released && tape.lifecycle == PHASE_LIFE_SHAM);
    puts("576 valid, 448 refused, inverse and mismatched digest checks passed");
}
} // namespace

int main(int argc, char ** argv) try {
    if (argc == 2 && !strcmp(argv[1], "--self-test")) test();
    else if (argc == 1) serve();
    else return 2;
    return 0;
} catch (const std::exception & e) {
    fprintf(stderr, "phase-port: %s\n", e.what());
    return 1;
}
