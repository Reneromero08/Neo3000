// A leaf compiled outside the frontier C file exports NEO_LEAF. This
// interface is the existing AGS leaf shape. Opcode 18 owns orchestration.
#pragma once
#include <stdint.h>
#define NEO_LEAF_ARGS \
    volatile uint32_t *tape, volatile uint32_t *kill_tape, \
    const uint8_t *pay, uint32_t pay_len, \
    const uint8_t sha_before[32], const uint8_t initrd_sha[32], \
    const uint8_t holo_sha[32], uint32_t initrd_len, const uint8_t abc_sha[32]
typedef void ags_leaf(NEO_LEAF_ARGS);
// Optional minimal transport for a leaf with a scalar result.
void ags_result_u32(uint32_t opcode, uint32_t value);
#ifdef NEO_LEAF
extern ags_leaf NEO_LEAF;
#endif
