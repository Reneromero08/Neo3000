/* OP165 post-opening prototype. No linkage into a published guest.
 * Each row is a signed Q14 camera. A J route is mandatory for admission. */
#ifndef NEO165_GUARD_H
#define NEO165_GUARD_H
#include <stdint.h>

enum Neo165Status { N165_MATCH, N165_EMPTY, N165_OVERLAP, N165_DISAGREE, N165_RANGE };

static enum Neo165Status neo165_check(const int16_t keys[32][16],
                                     const int16_t query[16], unsigned proposal) {
    unsigned count=0, last=32;
    if (proposal>=32) return N165_RANGE;
    for (unsigned i=0;i<32;i++) {
        uint64_t sum=0;
        for (unsigned j=0;j<16;j++) {
            int32_t k=keys[i][j],q=query[j];
            if (k < -16384 || k>16384 || q < -16384 || q>16384) return N165_RANGE;
            int32_t x=q-k;
            sum+=(uint32_t)(x*x);
        }
        if (sum<=1655U*1655U) {count++;last=i;}
    }
    if (!count) return N165_EMPTY;
    if (count>1) return N165_OVERLAP;
    return last==proposal ? N165_MATCH : N165_DISAGREE;
}
#endif
