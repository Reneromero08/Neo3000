// Live ABI has no callbacks, selector, diagnostic output or intermediate input.
// A row consists of a 32-double key immediately followed by its 32-double value.
#include <array>
#include <cmath>

namespace {
using Vec = std::array<double, 32>;
static_assert(sizeof(double) == 8);

Vec combine(const double *anchor, const double *cue) {
    Vec q{};
    for (unsigned j = 0; j < 32; ++j) q[j] = anchor[j] + cue[j];
    return q;
}

// Identical scalar circuit on both hops. No row ID, argmax, next pointer
// or value-dependent table index. Read every key and sum gated values.
[[gnu::noinline]] Vec read_once(const double *rows, unsigned n, const Vec &q) {
    Vec result{};
    for (unsigned i = 0; i < n; ++i) {
        const double *row = rows + i*64;
        double d = 0;
        for (unsigned j = 0; j < 32; ++j) {
            double x = q[j] - row[j];
            d += x*x;
        }
        constexpr double inner = .04*.04, outer = .12*.12;
        double weight = d <= inner ? 1. : d >= outer ? 0. : (outer-d)/(outer-inner);
        for (unsigned j = 0; j < 32; ++j) result[j] += weight*row[32+j];
    }
    return result;
}

bool emit(const Vec &x, double *dest) {
    for (double v : x) if (!std::isfinite(v)) return false;
    for (unsigned j = 0; j < 32; ++j) dest[j] = x[j];
    return true;
}
} // namespace

#ifndef DIAGNOSTIC
extern "C" int chain(const double *rows, unsigned n, const double *anchor,
                     const double *cue, double *endpoint) {
    if (!n || n > 64) return 0;
    const Vec middle = read_once(rows, n, combine(anchor, cue));
    return emit(read_once(rows, n, middle), endpoint);
}
#else
// The diagnostic donor is a complete binding stream plus a query. Derive
// its state here. Never accept a correct intermediate or endpoint as input.
extern "C" int inspect_chain(const double *rows, unsigned n, const double *anchor,
                             const double *cue, unsigned intervention,
                             const double *donor, const double *other_cue,
                             double *before, double *after, double *endpoint) {
    if (!n || n > 64) return 0;
    const Vec q = combine(anchor, cue);
    Vec middle = read_once(rows, n, q);
    if (!emit(middle, before)) return 0;
    switch (intervention) {
        case 0: break;
        case 1: middle.fill(0.); break;
        case 2: middle = read_once(donor, n, combine(anchor, other_cue)); break;
        case 3: middle = q; break;
        default: return 0;
    }
    if (!emit(middle, after)) return 0;
    return emit(read_once(rows, n, middle), endpoint);
}
#endif
