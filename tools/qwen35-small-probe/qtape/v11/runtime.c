// NEO owns dispatch and the V10 wire adapter. No call sites refer to a
// particular tokenizer or projection implementation.
#include "admission.h"
#include "../kernel.h"
#include "../head.h"

extern const neo_module *const __start_neo_modules[], *const __stop_neo_modules[];
static const uint8_t model_id[32] = { NEO_MODEL_BYTES };
static neo_pair selected;
static evidence *pending;
static uint32_t scratch[NEO_MAX_SCRATCH + 1];

_Static_assert(sizeof(neo_plan) == 52, "plan format");
_Static_assert((int)NEO_RULE_WORDS == (int)RULE_WORDS && (int)NEO_WEIGHTS == (int)MODEL_WORDS &&
               (int)NEO_INPUT == (int)MAX_TEXT && (int)NEO_WIDTH == (int)WIDTH,
               "V10 geometry mismatch");

static void mark(void) {
    check(pending && active && pending->uses < MAX_TEXT, REENTRY);
    witness(active, pending);
}

static unsigned invoke(const neo_module *m, const void *input, unsigned count,
                       uint32_t *output, evidence *log, int enabled) {
    check(!pending && !active, REENTRY);
    const neo_spec *s = &m->spec;
    uint8_t before[32], after[32];
    hash_range(BUS_CELL_BASE, TAPE_CELLS - BUS_CELL_BASE, before);
    unsigned capacity = s->role == NEO_LEX ? NEO_INPUT : NEO_SCORES;
    memset(output, 0, capacity * sizeof *output);
    memset(scratch, 0, sizeof scratch);
    scratch[s->scratch_words] = 0xcafe1100U;
    pending = log;
    volatile uint32_t *loan = borrow(s->role);
    check(loan == ram + s->loan.first, BAD_SPAN);
    neo_call call = {
        .owner = ram + s->owner.first, .loan = loan,
        .ascii = s->role == NEO_LEX ? ram + NEO_CHARS : 0,
        .scratch = s->scratch_words ? scratch : 0,
        .input = input, .output = output, .length = count, .layout = layout,
        .write_enabled = enabled, .omit_inverse = fault == s->role, .mark = mark,
    };
    unsigned n = m->apply(&call);
    pending = 0;
    release(s->role); // re-hash the entire prefix even on module failure
    hash_range(BUS_CELL_BASE, TAPE_CELLS - BUS_CELL_BASE, after);
    check(sha_eq(before, after) && scratch[s->scratch_words] == 0xcafe1100U, BAD_RETURN);
    memset(scratch, 0, sizeof scratch);
    check(n && n <= capacity && (s->role == NEO_LEX ? n <= count : n == capacity), BAD_OUTPUT);
    return n;
}

static void query(capsule *out, uint8_t *text, unsigned len, unsigned index) {
    unsigned key = 'E' + index;
    if (out->generation == 2) {
        unsigned v = bus_read(ram, index);
        check(v && v <= OPTIONS, 8);
        key = 'J' + v - 1;
    }
    text[len++] = key;
    text[len++] = ' ';
    text[len++] = '-';
    text[len++] = '>';
    uint32_t ids[MAX_TEXT];
    evidence lex = {0}, head = {0};
    check(invoke(selected.lex, text, len, ids, &lex, 0) == len && !lex.uses, 35);
    unsigned n = invoke(selected.lex, text, len, ids, &lex, 1);
    check(n < len && lex.uses == len - n, 36);
    for (unsigned i = 0; i < n; ++i) check(ids[i] < 248320, BAD_OUTPUT);
    extend(out, ids, n*4);
    serial_putc('T');
    serial_putc((char)key);
    emit(&n, 4);
    emit(ids, n*4);
    emit(&lex, sizeof lex);

    uint32_t h[WIDTH];
    uint8_t claimed[32], actual[32];
    get(h, sizeof h);
    get(claimed, 32);
    sha256_bytes((const uint8_t *)h, sizeof h, actual);
    check(sha_eq(claimed, actual), 9);
    for (unsigned i = 0; i < WIDTH; ++i) check(valid_bits(h[i]), 9);
    extend(out, h, sizeof h);
    uint32_t words[NEO_SCORES];
    invoke(selected.head, h, WIDTH, words, &head, 0);
    check(!head.uses, 40);
    for (unsigned i = 0; i < NEO_SCORES; ++i) check(!words[i], 40);
    invoke(selected.head, h, WIDTH, words, &head, 1);
    check(head.uses == 1, BAD_OUTPUT);
    unsigned choice = winner((const score_t *)words);
    check(choice < OPTIONS, 41);
    extend(out, words, sizeof words);
    bus_write(ram, index + 4, choice + 1);
    serial_putc('Y');
    emit(words, sizeof words);
    emit(&head, sizeof head);
    serial_putc((char)choice);
}

// Bind the selected pair and layout to a public fixture identity. Generation
// changes across a handoff and is checked separately. No answer enters here.
static void bind_plan(neo_plan plan, uint8_t panel[32]) {
    plan.generation = 0;
    sha256_bytes((const uint8_t *)&plan, sizeof plan, panel);
}

static void parent_votes(const capsule *out, uint8_t choices[4]) {
    if (out->generation == 1) {
        for (unsigned i = 0; i < 32; ++i) check(!out->parent[i], 7);
        return;
    }
    capsule in;
    uint8_t seal[32];
    get(&in, sizeof in);
    sha256_bytes((const uint8_t *)&in, HOLO_CAP10_SEAL_OFF, seal);
    check(in.generation == 1 && in.layout == layout &&
          sha_eq(seal, in.seal) && sha_eq(seal, out->parent) &&
          sha_eq(in.model, model_id) && sha_eq(in.panel, out->panel), 7);
    for (unsigned j = 0; j < 8; ++j) check(in.magic[j] == out->magic[j], 7);
    for (unsigned j = 0; j < 12; ++j) check(!in.reserved[j], 7);
    for (unsigned j = 0; j < 4; ++j) {
        check(in.choices[j] < OPTIONS, 7);
        choices[j] = in.choices[j];
    }
}

void neo_main(uint32_t magic, const mb_info_t *info) {
    serial_init();
    check(magic == 0x2badb002 && (info->flags & 8) && info->mods_count == 1, 2);
    const mb_mod_t *mod = (const mb_mod_t *)info->mods_addr;
    check(mod->mod_start >= 0x100000 && mod->mod_end >= mod->mod_start &&
          mod->mod_end <= TAPE_ADDR &&
          mod->mod_end - mod->mod_start == sizeof(HoloPktHeader) + sizeof(neo_plan), 3);
    const HoloPktHeader *hdr = (const HoloPktHeader *)mod->mod_start;
    check(rd_u32(hdr->magic) == 0x4f4c4f48 && rd_u32(hdr->magic+4) == 0x00303431 &&
          hdr->version == 1 && hdr->opcode == NEO_OPCODE && !hdr->flags &&
          hdr->payload_bytes == sizeof(neo_plan) && !hdr->reserved && !hdr->tape_seed, 4);
    check(sha_eq(hdr->holo_json_sha, model_id), BAD_MODEL);
    const neo_plan *plan = (const neo_plan *)(hdr + 1);
    unsigned err = admit(plan, __start_neo_modules, __stop_neo_modules - __start_neo_modules,
                         BUS_CELL_BASE, &selected);
    check(!err, err);
    capsule out = { .magic = {'N','E','O','1','0','B','P','E'} };
    memcpy(out.model, model_id, 32);
    bind_plan(*plan, out.panel);
    serial_putc('R');
    emit(out.model, 32);
    uint8_t args[4], text[MAX_TEXT], panel[32], votes[4] = {0};
    get(args, 4);
    out.generation = args[0];
    out.layout = layout = args[1];
    fault = args[2];
    unsigned len = args[3];
    check(out.generation == plan->generation && layout == plan->layout &&
          fault <= 2 && len && len <= MAX_TEXT-4, BAD_STAGE);
    get(panel, 32);
    check(sha_eq(out.panel, panel), BAD_PANEL);
    get(out.parent, 32);
    get(out.tape, 32);
    get(text, len);
    get((void *)TAPE_ADDR, TAPE_BYTES);
    parent_votes(&out, votes);
    uint8_t full[32];
    hash_range(0, TAPE_CELLS, full);
    check(sha_eq(out.tape, full), 10);
    hash_range(0, BUS_CELL_BASE, initial);
    for (unsigned i = 0; i < MODEL_WORDS; ++i) {
        unsigned pair = ram[RULE_WORDS+i];
        check(valid_bits(pair & 0xffff0000U) && valid_bits(pair << 16), 11);
    }
    for (unsigned j = 0; j < 8; ++j) g_bus_base[j] = ram[BUS_CELL_BASE+j];
    g_in_pipeline = 1;
    if (out.generation == 2)
        for (unsigned j = 0; j < 4; ++j) bus_write(ram, j, votes[j]+1);
    extend(&out, text, len);
    for (unsigned j = 0; j < 4; ++j) query(&out, text, len, j);
    for (unsigned j = 0; j < 4; ++j) {
        unsigned v = bus_read(ram, 4+j);
        check(v && v <= OPTIONS, 12);
        out.choices[j] = v-1;
    }
    for (unsigned j = 0; j < 8; ++j) ram[BUS_CELL_BASE+j] ^= bus_read(ram, j);
    g_in_pipeline = 0;
    hash_range(0, TAPE_CELLS, full);
    check(sha_eq(full, out.tape), 14);
    sha256_bytes((const uint8_t *)&out, HOLO_CAP10_SEAL_OFF, out.seal);
    serial_putc('C');
    emit(&out, sizeof out);
    emit((const void *)TAPE_ADDR, TAPE_BYTES);
    stop(0);
}
