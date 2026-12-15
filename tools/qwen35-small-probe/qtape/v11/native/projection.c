// Native AGS V11 plugin. Use two unmodified NEO head objects with public
// operands from the initrd and a lease on the AGS pipeline's dirty prefix.
#include "holo_v11_abi.h"
#include "admission.h"
#include "ags_leaf.h"
#include "../../head.h"

enum { NEO_PROJECT = 0x4e454f0c };
typedef struct {
    uint32_t abi, head, layout, hidden[NEO_WIDTH], weights[NEO_WEIGHTS];
#ifdef NEO_PROFILE
    uint32_t disable;
#endif
} operands;

_Static_assert(HOLO_V11_ABI_VERSION == NEO_ABI && HOLO_OP_PIPELINE == 18 &&
               HOLO_V11_TAPE_ADDR == 0x04000000U && HOLO_V11_KILL_ADDR == 0x04100000U &&
               HOLO_V11_TAPE_BYTES == 16384 && HOLO_V11_BUS_BASE == 4000 &&
               HOLO_V11_WORK_BYTES == 16000 && HOLO_V11_BUS_WORDS == 8, "review geometry");
#ifdef NEO_PROFILE
enum { operand_size = 12304 };
#else
enum { operand_size = 12300 };
#endif
_Static_assert(sizeof(operands) == operand_size && (int)WORK == (int)NEO_RULE_WORDS, "wire format");
extern const neo_module *const __start_neo_modules[], *const __stop_neo_modules[];

static const neo_module *select_head(const operands *p) {
    if (p->abi != NEO_ABI || p->layout > 1) return 0;
    const neo_module *head = 0;
    for (const neo_module *const *it = __start_neo_modules; it < __stop_neo_modules; ++it) {
        if (validate_module(*it, HOLO_V11_BUS_BASE)) return 0;
        const neo_spec *s = &(*it)->spec;
        if (s->id == p->head) {
            if (head || s->role != NEO_HEAD || s->scratch_words) return 0;
            head = *it;
        }
    }
    return head;
}

static int acceptable(uint32_t op, const uint8_t *data, uint32_t n) {
    const HoloModuleDesc *m = v11_find_module(op);
    if (!m || !m->fn || m->return_policy != HOLO_RET_EXACT_SHA256 ||
        m->range_lo > m->range_hi || m->range_hi >= HOLO_V11_BUS_BASE ||
        m->scratch_bound > 1U + m->range_hi - m->range_lo) return 0;
    if (m->cap_policy == HOLO_CAP_POLICY_CAP10) {
        if (n < m->cap_payload_off + HOLO_V11_CAP10_BYTES) return 0;
        uint8_t check[32];
        if (!v11_verify_cap11((const HoloCapV11 *)(data + m->cap_payload_off), check)) return 0;
    } else if (m->cap_policy != HOLO_CAP_POLICY_NONE) return 0;
    if (op != NEO_PROJECT) return 1;
    const operands *p = (const operands *)data;
    if (n != sizeof *p || !select_head(p)) return 0;
#ifdef NEO_PROFILE
    if (p->disable > 1 || p->head != 200 || p->layout) return 0;
#endif
    for (unsigned i = 0; i < NEO_WIDTH; ++i)
        if (!valid_bits(p->hidden[i])) return 0;
    for (unsigned i = 0; i < NEO_WEIGHTS; ++i)
        if (!valid_bits(p->weights[i]) || !valid_bits(p->weights[i] << 16)) return 0;
    return 1;
}

#ifdef NEO_IR
#include "ir.h"
#endif

// Run the same operand validation before any single leaf or pipeline stage.
// Each payload in the pipeline is padded to a whole Q32 cell.
int neo_route_ok(uint32_t op, const uint8_t *data, uint32_t n) {
    if ((uintptr_t)data % 4) return 0;
#ifdef NEO_IR
    in_ir=op==HOLO_OP_IR_ROUTER;
    if (in_ir) return route_ir(data,n);
#endif
    if (op != HOLO_OP_PIPELINE) return acceptable(op, data, n);
    if (n < 4) return 0;
    unsigned count = *(const uint32_t *)data;
    if (!count || count > 16) return 0;
    n -= 4;
    data += 4;
    while (count--) {
        if (n < 8) return 0;
        const uint32_t *stage = (const uint32_t *)data;
        unsigned bytes = stage[1];
        n -= 8;
        if (bytes > n || bytes > UINT32_MAX - 3U) return 0;
        unsigned padded = (bytes + 3U) & ~3U;
        if (padded > n || !acceptable(stage[0], data+8, bytes)) return 0;
        data += 8 + padded;
        n -= padded;
    }
    return n == 0;
}

static uint8_t mid[32];
static unsigned marks;

static void snapshot(uint8_t hash[32]) {
    __asm__ volatile ("" ::: "memory");
    v11_sha256_bytes((const uint8_t *)HOLO_V11_TAPE_ADDR, HOLO_V11_TAPE_BYTES, hash);
}

static void mark(void) {
    ++marks;
    snapshot(mid);
}

__attribute__((noreturn)) void neo_refuse(void) {
    v11_serial_puts("QEMU_JSON_BEGIN\n{\"error\":\"neo_route_refused\"}\nQEMU_JSON_END\n");
    while (!(v11_inb(0x3fd) & 0x40U)) {}
    v11_outb(0xf4, 1);
    for (;;) __asm__ volatile ("hlt");
}

static void project(NEO_LEAF_ARGS) {
    (void)kill_tape; (void)sha_before; (void)initrd_sha; (void)holo_sha;
    (void)initrd_len; (void)abc_sha;
    if (pay_len != sizeof(operands) || (uintptr_t)tape != HOLO_V11_TAPE_ADDR) neo_refuse();
    const operands *p = (const operands *)pay;
    const neo_module *head = select_head(p);
    if (!head) neo_refuse();
    uint8_t before[32], after[32], result[32];
    uint32_t score[NEO_SCORES] = {0};
    neo_call c = {.loan = tape, .owner = p->weights, .input = p->hidden, .length = NEO_WIDTH,
                  .output = score, .layout = p->layout, .write_enabled = 1, .mark = mark};
#ifdef NEO_PROFILE
    c.write_enabled = !p->disable;
#endif
    marks = 0;
    snapshot(before);
#ifdef NEO_PROFILE
    if (!c.write_enabled) snapshot(mid);
#endif
    unsigned n = head->apply(&c);
    snapshot(after);
#ifdef NEO_PROFILE
    if (n != NEO_SCORES || marks != (unsigned)c.write_enabled || !v11_sha_eq(before, after)) neo_refuse();
#else
    if (n != NEO_SCORES || marks != 1 || !v11_sha_eq(before, after)) neo_refuse();
#endif
#ifdef NEO_IR
    if (in_ir && v11_get_in_pipeline()) publish_row(tape,score);
#endif
    v11_sha256_bytes((const uint8_t *)score, sizeof score, result);
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":"); v11_serial_put_u32(NEO_PROJECT);
    v11_serial_puts(",\"head\":"); v11_serial_put_u32(p->head);
    v11_serial_puts(",\"input_tape\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"mid\":\""); v11_serial_put_sha(mid);
    v11_serial_puts("\",\"exact\":\""); v11_serial_put_sha(result);
#ifdef NEO_PROFILE
    // The receiver needs the full signed dyadic measurements. Neither the
    // winning row nor its digest can reconstruct a continuous message.
    _Static_assert(sizeof score == 9 * 32, "profile framing");
    v11_serial_puts("\",\"dyadic\":\"");
    for (unsigned j = 0; j < sizeof score; j += 32)
        v11_serial_put_sha(((const uint8_t *)score) + j);
#endif
    v11_serial_puts("\",\"tape_restored_exact\":true}");
    v11_emit_json_end();
}

int neo_install(void) {
    static const HoloModuleDesc desc = {
        .opcode = NEO_PROJECT, .name = "NEO_EXACT_PROJECT",
#ifdef NEO_IR
        .bus_write_mask = 1U<<ROW_SLOT,
#endif
        .range_lo = 0, .range_hi = NEO_RULE_WORDS-1, .scratch_bound = NEO_RULE_WORDS,
        .return_policy = HOLO_RET_EXACT_SHA256, .cap_policy = HOLO_CAP_POLICY_NONE, .fn = project
    };
    return !v11_find_module(NEO_PROJECT) && v11_register_module(&desc);
}
