/* V16 extension OP187. A single borrowed bank lives across two neural reads.
 * XOR stores binary32 patterns exactly. Charge one clean owner word per cell.
 * No floating-point arithmetic or teacher signal is available to this leaf. */
#include "../natural/natural.c"
enum { N = 32, CELLS = 4 + 1 + N + 1 };
static uint32_t owner[CELLS];

static uint32_t logical_word(volatile uint32_t *t, unsigned i) {
    return t[i] ^ owner[i];
}
static int finite_word(uint32_t w) {
    return (w & 0x7f800000U) != 0x7f800000U;
}
static unsigned episode(volatile uint32_t *t, unsigned fault) {
    uint32_t buf[N+1], result[N], second;
    uint8_t h[32];
    unsigned err=4;
    if (!receive(buf,16)) return 4;
    for (unsigned i=0;i<4;i++) {
        if ((buf[i]&0x7fffffffU)!=0x3f800000U) return 6;
        t[i]^=buf[i];
    }
    erase(buf,sizeof(buf));
    if (!receive(buf,sizeof(buf))) return 4;
    for (unsigned i=0;i<N+1;i++) {
        if (!finite_word(buf[i])) return 6;
        t[i+4]^=buf[i];
    }
    erase(buf,sizeof(buf));
    tapehash(t,h);
    v11_serial_putc('J'); send(h,32);
    if (fault) { t[7]^=1; return 8; }
    /* Score sign addresses the instrument. Compose only its polarity
       with the actual continuous message. Zero scores are invalid. */
    uint32_t score=logical_word(t,4);
    if (!(score&0x7fffffffU)) return 6;
    uint8_t a=1U-(score>>31);
    uint32_t flip=logical_word(t,a)&0x80000000U;
    for (unsigned i=0;i<N;i++) {
        t[5+i]^=flip;
        result[i]=logical_word(t,5+i);
    }
    tapehash(t,h);
    send(&a,1); send(result,sizeof(result)); send(h,32);
    erase(result,sizeof(result));
    if (!receive(&second,4)) return err;
    if (!finite_word(second) || !(second&0x7fffffffU)) return 6;
    t[CELLS-1]^=second;
    second=0;
    uint8_t b=1U-(logical_word(t,CELLS-1)>>31);
    uint32_t y=logical_word(t,2+b);
    tapehash(t,h);
    v11_serial_putc('Y'); send(&b,1); send(&y,4); send(h,32);
    return 0;
}
static void resident(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,
                     uint32_t len,const uint8_t *before,const uint8_t *initrd,
                     const uint8_t *tag,uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    uint8_t h[32];
    unsigned err=1, done=0;
    const Config *c=(const Config*)pay;
    hash(pay,len,h);
    if (len==sizeof(Config) && v11_sha_eq(h,tag) && c->magic==187 && c->version==1
        && c->n==N && c->count && c->count<=512 && c->fault<=1) {
        v11_serial_putc('R'); send(initrd,32); send(before,32);
        uint32_t pad[CELLS];
        if (receive(pad,sizeof(pad))) {
            for (unsigned i=0;i<CELLS;i++) { t[i]^=pad[i]; owner[i]=t[i]; }
            uint8_t seal[32];
            tapehash(t,seal); v11_serial_putc('D'); send(seal,32);
            while (done<c->count) {
                err=episode(t,c->fault);
                for (unsigned i=0;i<CELLS;i++) t[i]=owner[i];
                tapehash(t,h);
                if (!v11_sha_eq(seal,h)) err=10;
                v11_serial_putc('Z'); send(h,32);
                if (err) break;
                done++;
            }
            for (unsigned i=0;i<CELLS;i++) t[i]^=pad[i];
        } else err=4;
        erase(pad,sizeof(pad));
        erase(owner,sizeof(owner));
    }
    tapehash(t,h);
    if (!v11_sha_eq(h,before)) err=10;
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":187,\"before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"done\":"); v11_serial_put_u32(done);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if (!err) v11_leaf_complete();
    v11_emit_json_end();
}
void resident_register(void) {
    static const HoloModuleDesc desc={187,"NEO_RES",0,CELLS-1,CELLS,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,resident};
    (void)v11_register_payload_module(&desc,187);
}
