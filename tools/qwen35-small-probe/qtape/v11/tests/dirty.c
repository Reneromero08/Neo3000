// Test-only leaf, linked solely into fault.elf. The next stage must never run.
#include "holo_v11_abi.h"
#include "ags_leaf.h"

static void dirty(NEO_LEAF_ARGS) {
    (void)kill_tape; (void)pay; (void)pay_len; (void)sha_before;
    (void)initrd_sha; (void)holo_sha; (void)initrd_len; (void)abc_sha;
    tape[0] ^= 1;
    v11_emit_json_begin();
    v11_serial_puts("{\"dirty_test\":true}");
    v11_emit_json_end();
}

extern int __real_neo_install(void);
int __wrap_neo_install(void) {
    static const HoloModuleDesc test = {
        .opcode = 401, .name = "TEST_BAD_RETURN", .scratch_bound = 1,
        .return_policy = HOLO_RET_EXACT_SHA256, .fn = dirty
    };
    return __real_neo_install() && !v11_find_module(401) && v11_register_module(&test);
}
