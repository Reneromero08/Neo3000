// Top-level NEO UART application and link-time hooks for AGS 2a3e5a4c6.
// No edits to the AGS sources. No pointers or executable code from the wire.
#include "holo_v11_abi.h"
#include "../../kernel.h"
#include "bins.h"

enum { VOCAB = 248320, BF_BYTES = 2048, GGUF_AT = 10961696,
       GGUF_LEN = 1516744736, STEPS = 32, DEMO = 64 };
extern void kmain(uint32_t, uint32_t);
extern int neo_install(void);
extern int neo_route_ok(uint32_t, const uint8_t *, uint32_t);
extern void neo_main(uint32_t, const mb_info_t *);

void v11_register_external_modules(void) { check(neo_install(), 60); }
int v11_external_route_ok(uint32_t op, const uint8_t *p, uint32_t n) {
    return neo_route_ok(op, p, n);
}

_Static_assert(sizeof(HoloPktHeader) == 64 && offsetof(HoloPktHeader, flags) == 16 &&
               offsetof(HoloPktHeader, payload_bytes) == 20 &&
               offsetof(HoloPktHeader, holo_json_sha) == 24 &&
               offsetof(HoloPktHeader, tape_seed) == 56 && offsetof(HoloPktHeader, reserved) == 60,
               "HOLO140");
static const uint8_t model_id[32] = { NEO_MODEL_BYTES };
typedef struct {
    uint32_t version, rows, steps, interrupt;
    uint8_t head_sha[32], domain[32];
} plan;
typedef struct {
    uint32_t step, prior;
    uint8_t parent[32];
    uint16_t hidden[WIDTH];
    uint8_t check[32];
} request;
typedef struct {
    uint32_t step, prior, token, first, second, switches;
    uint8_t request_sha[32], scores[32], changed[2][32], returned[32], seal[32];
} receipt;
_Static_assert(sizeof(plan)==80 && sizeof(request)==2120 && sizeof(receipt)==216, "wire");
static uint32_t logits[VOCAB];
static uint8_t owner[32];
static const volatile uint16_t *weights;
static uint32_t count;

// A row reads its own original BF16 data while using a different 4 KiB
// of the same tensor. Verify the full return before switching borrowers.
static void returned(uint8_t out[32]) {
    hash_range(0, TAPE_CELLS, out);
    check(sha_eq(owner, out), 61);
}

static void scores(receipt *r, int enabled, int interrupt) {
    unsigned active_lane = 2, seen = 0;
    uint32_t exact[LIMBS];
    r->switches = 0;
    for (unsigned row = 0; row < count; ++row) {
        const volatile uint16_t *w = weights + row*WIDTH;
        uintptr_t a = (uintptr_t)w;
        unsigned lane = a < TAPE_ADDR+4096U && a+BF_BYTES > TAPE_ADDR;
        volatile uint32_t *loan = ram + lane*2048;
        if (lane != active_lane) {
            returned(r->returned);
            ++r->switches;
            active_lane = lane;
        }
        if (enabled) scatter(loan, w, 0);
        if (enabled && !(seen & (1U<<lane))) {
            hash_range(0, TAPE_CELLS, r->changed[lane]);
            check(!sha_eq(r->changed[lane], owner), 62);
            seen |= 1U<<lane;
        }
        extract(loan, base[lane], exact);
        if (enabled && interrupt && row == 0) {
            returned(r->returned); // must fail before publishing any token
            stop(63);
        }
        if (enabled) scatter(loan, w, 1);
        logits[row] = rounded(exact);
    }
    returned(r->returned);
    check(!enabled || seen == 3, 64);
    // Finish scanning all entries before any score hash or selection.
    for (unsigned i = 0; i < count; ++i)
        check((logits[i] & 0x7f800000U) != 0x7f800000U && (enabled || !logits[i]), 65);
    uint32_t best = 0, next = 1;
    if (order_key(logits[next]) > order_key(logits[best])) { best = 1; next = 0; }
    for (unsigned i = 2; i < count; ++i) {
        if (order_key(logits[i]) > order_key(logits[best])) { next = best; best = i; }
        else if (order_key(logits[i]) > order_key(logits[next])) next = i;
    }
    r->token = best;
    r->first = logits[best];
    r->second = logits[next];
    sha256_bytes((const uint8_t *)logits, count*4, r->scores);
}

#ifdef NEO_FIRST_LAYER
#include "../input/first.h"
#endif

static void run(const HoloPktHeader *hdr, const mb_mod_t *model) {
    const plan *p = (const plan *)(hdr+1);
    count = p->rows;
    fault = p->interrupt;
    int live = count == VOCAB;
    check(p->version == 11 && !hdr->flags && !hdr->tape_seed && !hdr->reserved &&
          sha_eq(hdr->holo_json_sha, model_id) &&
          (live ? p->steps == STEPS && !p->interrupt :
                  count == DEMO && p->steps == 2 && p->interrupt <= 1), 66);
    check(model->mod_end > model->mod_start &&
          model->mod_end - model->mod_start == (live ? GGUF_LEN : count*BF_BYTES) &&
          model->mod_end < 0x80000000U, 67);
    uint32_t addr = model->mod_start + (live ? GGUF_AT : 0);
    if (!live) {
        // Miniature public tensor also straddles both loan ranges.
        check(model->mod_end < TAPE_ADDR-4096, 68);
        memcpy((void *)(TAPE_ADDR-4096), (const void *)addr, count*BF_BYTES);
        addr = TAPE_ADDR-4096;
    }
    check(!(addr & 1) && addr <= TAPE_ADDR && addr+count*BF_BYTES >= TAPE_ADDR+TAPE_BYTES,
          69);
    weights = (const volatile uint16_t *)addr;
    uint8_t hash[32], parent[32];
    sha256_bytes((const uint8_t *)addr, count*BF_BYTES, hash);
    check(sha_eq(hash, p->head_sha), 70);
    for (unsigned i = 0; i < WIDTH*count; ++i)
        check((weights[i] & 0x7f80U) != 0x7f80U, 71);
    prepare();
    baseline(ram, base[0]);
    baseline(ram+2048, base[1]);
    hash_range(0, TAPE_CELLS, owner);
    sha256_bytes((const uint8_t *)hdr, sizeof *hdr+sizeof *p, parent);
    serial_putc('R'); emit(&addr, 4); emit(hash, 32); emit(owner, 32);
#ifdef NEO_FIRST_LAYER
    if (live) front((const uint8_t *)model->mod_start,parent);
#endif
    uint32_t prior = UINT32_MAX;
    for (unsigned i = 0; i < p->steps; ++i) {
#ifdef NEO_FIRST_LAYER
        if (live) {
            if (route==FINISH) break;
            project(i,prior,parent);
            if (route==DISABLE_QKV) break;
        }
#endif
        request in;
        get(&in, sizeof in);
        sha256_bytes((const uint8_t *)&in, offsetof(request, check), hash);
        check(i == in.step && in.prior == prior && sha_eq(parent, in.parent) &&
              sha_eq(hash, in.check), 72);
        check(load_hidden(in.hidden), 73);
        receipt out = { .step=i, .prior=prior };
        memcpy(out.request_sha, hash, 32);
        if (!i) {
            scores(&out, 0, 0);
            serial_putc('D'); emit(&out.token, 4); emit(out.scores, 32);
        }
        scores(&out, 1, fault);
        sha256_bytes((const uint8_t *)&out, offsetof(receipt, seal), out.seal);
        memcpy(parent, out.seal, 32);
        prior = out.token;
        serial_putc('Y'); emit(&out, sizeof out);
#ifdef NEO_FIRST_LAYER
        if (live) emit_piece(out.token);
#endif
        if (!live) emit(logits, count*4);
    }
    sha256_bytes((const uint8_t *)addr, count*BF_BYTES, hash);
    check(sha_eq(hash, p->head_sha), 74);
    serial_putc('C'); emit(hash, 32); emit((const void *)TAPE_ADDR, TAPE_BYTES);
    stop(0);
}

void neo_boot(uint32_t magic, const mb_info_t *info) {
    serial_init();
    check(magic == 0x2badb002 && (info->flags & 8U) &&
          (info->mods_count == 1 || info->mods_count == 2), 75);
    const mb_mod_t *mods = (const mb_mod_t *)info->mods_addr;
    check(mods->mod_start >= 0x100000 && mods->mod_end <= TAPE_ADDR &&
          mods->mod_end > mods->mod_start && mods->mod_end - mods->mod_start >= 64, 76);
    const HoloPktHeader *h = (const HoloPktHeader *)mods->mod_start;
    check(rd_u32(h->magic)==0x4f4c4f48 && rd_u32(h->magic+4)==0x00303431 &&
          h->version==1 && h->payload_bytes == mods->mod_end - mods->mod_start - 64, 77);
    if (h->opcode == HOLO_OP_NEO_UART_RESERVED) {
        if (info->mods_count == 1) { neo_main(magic, info); return; }
        check(h->payload_bytes == sizeof(plan) && mods[1].mod_start >= mods[0].mod_end, 78);
        run(h, mods+1);
    }
    check(info->mods_count == 1, 79);
    kmain(magic, (uint32_t)info);
}
