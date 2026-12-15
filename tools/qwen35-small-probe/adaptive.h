// Exact four-item experiment. The policy sees only the responses to its probes.
#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <utility>

namespace adaptive {

using symbol = uint8_t;
using table = std::array<symbol, 4>;
using replies = std::array<symbol, 5>;
constexpr table alphabet{0, 1, 2, 3};

struct links {
    table f;
    table g;
};

struct edit {
    symbol a, b;

    symbol operator()(symbol v) const {
        return v == a ? b : v == b ? a : v;
    }
};

constexpr edit jk{0, 1}, jl{0, 2}, jm{0, 3}, kl{1, 2}, km{1, 3}, lm{2, 3};
constexpr std::array<edit, 6> swaps{jk, jl, jm, kl, km, lm};

// Each question exchanges two vaults for that read only. Equality survives
// every renaming of the four outputs, including the unknown permutation G.
inline std::array<edit, 2> finish(symbol a, symbol b, symbol c) {
    if (a == b && b != c) return {jm, km};
    if (a == c && a != b) return {jl, kl};
    if (b == c && a != b) return {jk, kl};
    return {jk, jl};
}

template<class Ask>
replies inquire(Ask ask) {
    const symbol a = ask(0, jk);
    const symbol b = ask(1, jl);
    const symbol c = ask(2, jm);
    const auto tail = finish(a, b, c);
    return {a, b, c, ask(3, tail[0]), ask(3, tail[1])};
}

// Invert the equality constraints on the five replies. Only F is enumerated.
// A missing fourth image of G is forced by bijectivity. Multiple possibilities
// or an impossible transcript must never resolve to a guessed relation.
inline links decode(const replies & y) {
    for (auto v : y) if (v > 3) throw std::invalid_argument("invalid reply");
    const auto tail = finish(y[0], y[1], y[2]);
    table f = alphabet;
    links result{};
    bool found = false;
    do {
        const replies v{jk(f[0]), jl(f[1]), jm(f[2]), tail[0](f[3]), tail[1](f[3])};
        table g{4, 4, 4, 4};
        unsigned seen = 0;
        bool compatible = true;
        for (size_t i = 0; i < v.size(); ++i) {
            auto & entry = g[v[i]];
            if (entry == 4 && !(seen & (1u << y[i]))) {
                entry = y[i];
                seen |= 1u << entry;
            } else if (entry != y[i]) {
                compatible = false;
                break;
            }
        }
        if (!compatible) continue;
        if (found) throw std::invalid_argument("ambiguous transcript");
        for (auto value : alphabet) {
            if (seen & (1u << value)) continue;
            if ((seen | (1u << value)) != 15u) throw std::invalid_argument("incomplete transcript");
            *std::find(g.begin(), g.end(), 4) = value;
        }
        result = {f, g};
        found = true;
    } while (std::next_permutation(f.begin(), f.end()));
    if (!found) throw std::invalid_argument("impossible transcript");
    return result;
}

// G is a permutation of two-bit words, hence affine. G(d) XOR G(d XOR v)
// XOR G(0) = G(v). Re-read F to undo the toggle, even on an exception.
// Volatile forces both the write and the dependent read on the borrowed cell.
struct relay {
    volatile symbol & cell;
    uint64_t reads = 0;
    uint64_t changed = 0;

    symbol ask(const links & s, symbol x, edit action, bool enable = true, bool fault = false) {
        const symbol before = cell; // verification only
        const symbol base = s.g[cell & 3] ^ s.g[0];
        auto toggle = [&] { cell = cell ^ (enable ? action(s.f[x]) : 0); };
        auto project = [&]() -> symbol {
            toggle();
            struct undo {
                decltype(toggle) & apply;
                ~undo() { apply(); }
            } guard{toggle};
            if (fault) throw std::runtime_error("injected read failure");
            changed += cell != before;
            return base ^ s.g[cell & 3];
        };
        const symbol result = project();
        if (cell != before) throw std::runtime_error("loan changed");
        ++reads;
        return result;
    }

    replies capture(const links & s, bool enable = true) {
        return inquire([&](symbol x, edit action) { return ask(s, x, action, enable); });
    }
};

} // namespace adaptive
