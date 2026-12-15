// Included only in the input variant of the V11 application.
#pragma once
#include "tokenizer.h"

enum { QROWS=6144, QOFF=508727424, NCOLS=224,
       LEX_ONLY=1, PROJECT=2, FINISH=3, DISABLE_QKV=4 };
static unsigned route, prefill;
static uint32_t projected[QROWS*NCOLS];
typedef struct {
    uint32_t step, prior, cols;
    uint8_t parent[32];
    uint16_t operand[NCOLS*WIDTH];
} q_request;
static q_request qin;
typedef struct {
    uint8_t request_sha[32], changed[32], restored[32], output_sha[32], seal[32];
} q_record;
_Static_assert(offsetof(q_request,operand)==44 && sizeof(q_record)==160,"projection protocol");

static void lex_dialog(const uint8_t *data, uint8_t parent[32]) {
    uint8_t h[32], got[32], now[32];
    vocabulary(data);
    piece_digest(h);
    serial_putc('L'); emit(h,32);
    for (;;) {
        struct {
            uint8_t parent[32];
            uint32_t op, parse, bytes;
            uint8_t text[TEXT_CAP];
        } frame;
        memcpy(frame.parent,parent,32);
        get(&frame.op,12);
        check(frame.bytes<=TEXT_CAP && frame.parse<=1 && frame.op>=1 && frame.op<=4,99);
        for (unsigned i=0; i<frame.bytes;) {
            uint32_t chunk;
            get(&chunk,4);
            check(chunk && chunk<=frame.bytes-i,111);
            get(frame.text+i,chunk);
            i+=chunk;
        }
        get(got,32);
        sha256_bytes(frame.parent,44+frame.bytes,h);
        check(sha_eq(h,got),100);
        memcpy(parent,h,32);
        route=frame.op;
        if (route==FINISH) { check(!frame.bytes && !frame.parse,101); return; }
        unsigned off=tokenize(frame.text,frame.bytes,frame.parse,0,ids_off);
        returned(now);
        prefill=tokenize(frame.text,frame.bytes,frame.parse,1,ids_on);
        returned(now);
        check(off>=prefill && (off>prefill)==touched,102);
        if (route!=LEX_ONLY) check(frame.parse && prefill && prefill<=NCOLS && touched,103);
        serial_putc('I'); emit(&prefill,4); emit(&off,4); emit(first_write,32); emit(now,32);
        emit(ids_on,prefill*4); emit(ids_off,off*4);
        if (route!=LEX_ONLY) return;
    }
}

static void project(unsigned step, unsigned prior, uint8_t parent[32]) {
    unsigned n=step ? 1 : prefill;
    unsigned size=44+n*BF_BYTES;
    get(&qin,44);
    check(qin.step==step && qin.prior==prior && qin.cols==n && sha_eq(qin.parent,parent),104);
    get(qin.operand,n*BF_BYTES);
    uint8_t got[32];
    get(got,32);
    q_record r={0};
    sha256_bytes((const uint8_t *)&qin,size,r.request_sha);
    check(sha_eq(r.request_sha,got),105);
    const volatile uint16_t *qkv=weights+QOFF/2;
    int enabled=route==PROJECT;
    for (unsigned col=0; col<n; ++col) {
        check(load_hidden(qin.operand+col*WIDTH),106);
        for (unsigned j=0; j<QROWS; ++j) {
            const volatile uint16_t *w=qkv+j*WIDTH;
            uint32_t exact[LIMBS];
            if (enabled) scatter(ram,w,0);
            if (enabled && !col && !j) {
                hash_range(0,TAPE_CELLS,r.changed);
                check(!sha_eq(owner,r.changed),107);
            }
            extract(ram,base[0],exact);
            if (enabled) scatter(ram,w,1);
            projected[col*QROWS+j]=rounded(exact);
        }
        returned(r.restored);
    }
    for (unsigned i=0; i<n*QROWS; ++i)
        check((projected[i]&0x7f800000U)!=0x7f800000U && (enabled || !projected[i]),108);
    sha256_bytes((const uint8_t *)projected,n*QROWS*4,r.output_sha);
    sha256_bytes((const uint8_t *)&r,offsetof(q_record,seal),r.seal);
    memcpy(parent,r.seal,32);
    serial_putc('Q'); emit(&r,sizeof r); emit(projected,n*QROWS*4);
}

static void front(const uint8_t *data, uint8_t parent[32]) {
    lex_dialog(data,parent);
    if (route==FINISH) return;
    _Static_assert(GGUF_AT+QOFF+QROWS*BF_BYTES<GGUF_LEN,"QKV range");
    const volatile uint16_t *w=weights+QOFF/2;
    check((uintptr_t)w>=TAPE_ADDR+TAPE_BYTES,109);
    for (unsigned i=0; i<QROWS*WIDTH; ++i) check((w[i]&0x7f80U)!=0x7f80U,110);
    uint8_t h[32];
    sha256_bytes((const uint8_t *)w,QROWS*BF_BYTES,h);
    serial_putc('W'); emit(h,32);
}

static void emit_piece(unsigned id) {
    uint8_t piece[512];
    unsigned n=piece_bytes(id,piece);
    emit(&n,4); emit(piece,n);
}
