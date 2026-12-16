// Immutable little-endian table, including its addressing metadata.
// No external key pool, workspace proportional to n, or expanded index.
#include <cstddef>
#include <cstring>
#include <limits>

using byte = unsigned char;

static unsigned field(const byte *p, unsigned i, unsigned width) {
    if (!width) return 0;
    unsigned b = i * width;
    unsigned word = p[b / 8];
    if (b % 8 + width > 8) word |= unsigned(p[b / 8 + 1]) << 8;
    return (word >> (b % 8)) & ((1u << width) - 1);
}

extern "C" int lookup(const byte *blob, size_t size, const double *start,
                      const double *cue, double *out) {
    if (size < 5) return 0;
    unsigned n = blob[0], m = blob[1], bits = blob[2], fused = blob[3], q6 = blob[4];
    if (!m || m > n || n > 64 || bits > 6 || m > (1u << bits) || fused > 1 || q6 > 1) return 0;
    unsigned offset = 5 + 256*m + (n-m)*(q6 ? 24 : 256);
    if (size != offset + (n*bits + 7)/8) return 0;
    const byte *keys = blob + 5, *links = blob + offset;
    double best = std::numeric_limits<double>::infinity();
    unsigned row = n;
    for (unsigned i = 0; i < n; ++i) {
        double d = 0;
        for (unsigned j = 0; j < 32; ++j) {
            double k;
            if (q6 && i >= m) {
                unsigned w = field(keys + 256*m, 32*(i-m) + j, 6);
                k = (int(w) - 31) / 50.;
            } else {
                std::memcpy(&k, keys + 256*i + 8*j, 8);
            }
            double delta = start[j] + cue[j] - k;
            d += delta*delta;
        }
        if (d < best) { best = d; row = i; }
    }
    if (row >= n) return 0;
    row = field(links, row, bits);
    if (row >= m) return 0;
    if (!fused) row = field(links, row, bits);
    if (row >= m) return 0;
    std::memcpy(out, keys + 256*row, 256);
    return 1;
}
