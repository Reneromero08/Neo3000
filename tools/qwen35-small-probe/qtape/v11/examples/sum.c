// Independently linked example. Sum little-endian bytes on an occupied
// word and restore it. It does not import any frontier implementation.
#include "ags_leaf.h"

void NEO_LEAF(NEO_LEAF_ARGS) {
    (void)kill_tape; (void)sha_before; (void)initrd_sha;
    (void)holo_sha; (void)initrd_len; (void)abc_sha;
    uint32_t base = tape[0];
    for (uint32_t i = 0; i < pay_len; ++i) tape[0] += pay[i];
    uint32_t result = tape[0] - base;
    for (uint32_t i = pay_len; i; --i) tape[0] -= pay[i-1];
    ags_result_u32(NEO_LEAF_ID, result);
}
