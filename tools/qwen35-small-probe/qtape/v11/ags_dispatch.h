// Included once by the compatibility build in place of the old switch.
// Require complete frame admission even when an earlier stage is valid.
#include "ags_leaf.h"
#include "module.h"
typedef struct { uint32_t id; ags_leaf *run; } ags_entry;
static const ags_entry registry[] = { NEO_LEAVES };
void ags_result_u32(uint32_t opcode, uint32_t value) {
    emit_json_begin();
    serial_puts("{\"opcode\":"); serial_put_u32(opcode);
    serial_puts(",\"value\":"); serial_put_u32(value);
    serial_putc('}');
    emit_json_end();
}
static ags_leaf *lookup(uint32_t id) {
    for (unsigned i = 0; i < sizeof registry / sizeof *registry; ++i)
        if (registry[i].id == id) return registry[i].run;
    return 0;
}

static int dispatch_single_opcode(uint32_t opcode, NEO_LEAF_ARGS) {
    ags_leaf *run = lookup(opcode);
    if (!run) return 0;
    run(tape, kill_tape, pay, pay_len, sha_before, initrd_sha, holo_sha, initrd_len, abc_sha);
    return 1;
}

static int can_dispatch(uint32_t opcode, const uint8_t *p, uint32_t n) {
    if (opcode != OP_HOLO_PIPELINE) return lookup(opcode) != 0;
    if (n < 4) return 0;
    unsigned stages = rd_u32(p);
    if (!stages || stages > 16) return 0;
    n -= 4;
    p += 4;
    while (stages--) {
        if (n < 8 || !lookup(rd_u32(p))) return 0;
        unsigned length = rd_u32(p + 4);
        n -= 8;
        if (length > n || length > UINT32_MAX - 3U) return 0;
        unsigned padded = (length + 3U) & ~3U;
        if (padded > n) return 0;
        p += 8 + padded;
        n -= padded;
    }
    return n == 0;
}

extern void neo_main(uint32_t, const mb_info_t *);
_Static_assert(TAPE_ADDR == 0x04000000U && TAPE_CELLS == 4096U &&
               BUS_CELL_BASE == 4000U && sizeof(HoloPktHeader) == 64U,
               "review changed AGS memory layout");
