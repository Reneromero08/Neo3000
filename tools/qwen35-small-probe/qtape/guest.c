// NEO private V10 opcode. Serial is the only transport. The packet contains
// a model binding, never a target, score, rank answer or guest program.
#include "kernel.h"
#include "bpe.h"
#include "head.h"
_Static_assert((int)WORK == (int)RULE_WORDS, "use the BPE table itself");
_Static_assert(WIDTH * OPTIONS == 2 * MODEL_WORDS, "weight span");

static unsigned decide(const uint32_t h[WIDTH], evidence *log, score_t *y) {
    const volatile uint16_t *rows = (const volatile uint16_t *)(ram + RULE_WORDS);
    volatile uint32_t *rules = borrow(QWEN);
    unsigned flip = layout ? WIDTH / 2 : 0;
    fold(rules, y, 1);
    scatter(rules, h, rows, flip, 0, 0);
    fold(rules, y, 0);
    check(winner(y) == OPTIONS, 40);
    for (unsigned i = 0; i < OPTIONS; ++i)
        for (unsigned j = 0; j < LIMBS; ++j) check(!y[i].limb[j], 40);
    fold(rules, y, 1);
    scatter(rules, h, rows, flip, 0, 1);
    witness(QWEN, log);
    fold(rules, y, 0);
    if (fault != QWEN) scatter(rules, h, rows, flip, 1, 1);
    release(QWEN);
    unsigned choice = winner(y);
    check(choice < OPTIONS, 41);
    return choice;
}

static void question(capsule *out, uint8_t *text, unsigned len, unsigned j) {
    unsigned key = 'E' + j;
    if (out->generation == 2) {
        unsigned v = bus_read(ram, j);
        check(v && v <= 4, 8);
        key = 'J' + v - 1;
    }
    text[len++] = key;
    text[len++] = ' ';
    text[len++] = '-';
    text[len++] = '>';
    uint32_t ids[MAX_TEXT];
    evidence lex = {0}, head = {0};
    unsigned disabled = tokenize(text, len, ids, &lex, 0);
    check(disabled == len && lex.uses == 0, 35);
    unsigned n = tokenize(text, len, ids, &lex, 1);
    check(n && n < disabled && lex.uses == disabled - n, 36);
    extend(out, ids, n * 4);
    serial_putc('T');
    serial_putc((char)key);
    emit(&n, 4);
    emit(ids, n * 4);
    emit(&lex, sizeof lex);

    uint32_t h[WIDTH];
    uint8_t claimed[32], actual[32];
    get(h, sizeof h);
    get(claimed, 32);
    sha256_bytes((const uint8_t *)h, sizeof h, actual);
    check(sha_eq(claimed, actual), 9);
    for (unsigned i = 0; i < WIDTH; ++i) check(valid_bits(h[i]), 9);
    extend(out, h, sizeof h);
    score_t y[OPTIONS] = {0};
    unsigned choice = decide(h, &head, y);
    extend(out, y, sizeof y);
    bus_write(ram, j + 4, choice + 1);
    serial_putc('Y');
    emit(y, sizeof y);
    emit(&head, sizeof head);
    serial_putc((char)choice);
}

void neo_main(uint32_t magic, const mb_info_t *info) {
    serial_init();
    check(magic == 0x2badb002 && (info->flags & 8) && info->mods_count == 1, 2);
    const mb_mod_t *mod = (const mb_mod_t *)info->mods_addr;
    check(mod->mod_start >= 0x100000 && mod->mod_end <= TAPE_ADDR &&
          mod->mod_end - mod->mod_start == sizeof(HoloPktHeader), 3);
    const HoloPktHeader *hdr = (const HoloPktHeader *)mod->mod_start;
    check(rd_u32(hdr->magic) == 0x4f4c4f48 && rd_u32(hdr->magic+4) == 0x00303431 &&
          hdr->version == 1 && hdr->opcode == OP_NEO && !hdr->flags &&
          !hdr->payload_bytes && !hdr->reserved && !hdr->tape_seed, 4);
    capsule out = { .magic = {'N','E','O','1','0','B','P','E'} };
    memcpy(out.model, hdr->holo_json_sha, 32);
    serial_putc('R');
    emit(out.model, 32);
    uint8_t args[4], text[MAX_TEXT];
    get(args, 4);
    out.generation = args[0];
    out.layout = layout = args[1];
    fault = args[2];
    unsigned len = args[3];
    check(out.generation >= 1 && out.generation <= 2 && layout <= 1 &&
          fault <= 2 && len && len <= MAX_TEXT - 4, 6);
    get(out.panel, 32);
    get(out.parent, 32);
    get(out.tape, 32);
    get(text, len);
    get((void *)TAPE_ADDR, TAPE_BYTES);
    uint8_t full[32];
    hash_range(0, TAPE_CELLS, full);
    check(sha_eq(out.tape, full), 10);
    hash_range(0, BUS_CELL_BASE, initial);
    for (unsigned i = 0; i < MODEL_WORDS; ++i) {
        unsigned pair = ram[RULE_WORDS + i];
        check(valid_bits(pair & 0xffff0000U) && valid_bits(pair << 16), 11);
    }
    for (unsigned j = 0; j < 8; ++j) g_bus_base[j] = ram[BUS_CELL_BASE + j];
    g_in_pipeline = 1;
    if (out.generation == 2) inherit(&out);
    else for (unsigned i = 0; i < 32; ++i) check(!out.parent[i], 7);
    extend(&out, text, len);
    for (unsigned j = 0; j < 4; ++j) question(&out, text, len, j);
    for (unsigned j = 0; j < 4; ++j) {
        unsigned v = bus_read(ram, 4 + j);
        check(v && v <= OPTIONS, 12);
        out.choices[j] = v - 1;
    }
    for (unsigned j = 0; j < 8; ++j) ram[BUS_CELL_BASE + j] ^= bus_read(ram, j);
    g_in_pipeline = 0;
    hash_range(0, TAPE_CELLS, full);
    check(sha_eq(full, out.tape), 14);
    sha256_bytes((const uint8_t *)&out, HOLO_CAP10_SEAL_OFF, out.seal);
    serial_putc('C');
    emit(&out, sizeof out);
    emit((const void *)TAPE_ADDR, TAPE_BYTES);
    stop(0);
}
