/* OP162. XOR-borrow, check, extract and uncompute twice over the same words.
   The original 6 KiB is classical restoration storage. IEEE bits never rounded. */
#include "holo_v11_abi.h"

enum { LIVE, OFF, FAULT, N=1536, D=32, W=6144, K=192, PAIRS=496 };
typedef struct {
    uint32_t magic, version, mode, steps, width, chosen, dim, bits;
    uint32_t group[K], base[8*W], pulse[8*W];
    int32_t x[3][D];
} Packet;
static uint32_t clean[N], delta[N];
static uint64_t wedge[PAIRS];
static void digest(const void *p,unsigned n,uint8_t *out) {
    v11_sha256_bytes((const uint8_t *)p,n,out);
}
static void str(const char *s) { v11_serial_puts(s); }
static void hex(const void *p,unsigned n) {
    const char *s="0123456789abcdef";
    const uint8_t *b=p;
    for (unsigned i=0;i<n;i++) {
        v11_serial_putc(s[b[i]>>4]); v11_serial_putc(s[b[i]&15]);
    }
}
static unsigned extract(volatile uint32_t *t,const Packet *p) {
    for (unsigned j=0;j<K;j++)
        if (p->group[j]>=W || (j && p->group[j]<=p->group[j-1])) return 2;
    for (unsigned j=0;j<3;j++) for (unsigned i=0;i<D;i++)
        if (p->x[j][i]<=-(1<<28) || p->x[j][i]>=(1<<28)) return 3;
    for (unsigned i=0;i<N;i++) clean[i]=t[i];
    if (p->mode!=OFF) for (unsigned i=0;i<N;i++) {
        unsigned k=(i/K)*W+p->group[i%K];
        t[i]^=p->base[k]^p->pulse[k];
    }
    uint8_t expected[32],actual[32];
    digest((const void *)t,4*N,expected);
    if (p->mode==FAULT) t[3*K+7]^=1U;
    digest((const void *)t,4*N,actual);
    int ok=v11_sha_eq(expected,actual);
    for (unsigned i=0;i<N;i++) {
        delta[i]=t[i]^clean[i];
        t[i]^=delta[i];
    }
    if (!ok) return 7;
    for (unsigned i=0;i<N;i++) if (t[i]!=clean[i]) return 4;
    /* x = (b, theta_ab/sin(theta_ab)*a, theta_bc/sin(theta_bc)*c).
       b wedge (a_scaled + c_scaled) gives signed changes of all 496 components. */
    unsigned k=0;
    if (p->mode!=OFF) for (unsigned i=0;i<D;i++) for (unsigned j=i+1;j<D;j++) {
        int64_t u=p->x[0][i],v=p->x[0][j];
        uint64_t z=(uint64_t)(u*(p->x[1][j]+p->x[2][j])-v*(p->x[1][i]+p->x[2][i]));
        t[k++]^=(uint32_t)z;
        t[k++]^=(uint32_t)(z>>32);
    }
    for (unsigned i=0;i<PAIRS;i++) {
        uint32_t a=t[2*i]^clean[2*i],b=t[2*i+1]^clean[2*i+1];
        wedge[i]=(uint64_t)a+((uint64_t)b<<32);
        t[2*i]^=a; t[2*i+1]^=b;
    }
    return 0;
}
static void motion(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
                   const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                   uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    uint8_t after[32],hash[32];
    const Packet *p=(const Packet *)pay;
    unsigned error=5;
    digest(pay,len,hash);
    if (len==sizeof(Packet) && v11_sha_eq(tag,hash) && p->magic==0x3833514eU &&
        p->version==1 && p->mode<=FAULT && p->steps==8 && p->width==W &&
        p->chosen==K && p->dim==D && p->bits==20) error=extract(t,p);
    digest((const void *)t,HOLO_V11_TAPE_BYTES,after);
    int restored=v11_sha_eq(before,after);
    if (!restored) error=4;
    v11_emit_json_begin();
    str("{\"opcode\":162,\"initrd_sha256\":\""); hex(initrd,32);
    str("\",\"sha_tape_before\":\""); hex(before,32);
    str("\",\"sha_tape_after\":\""); hex(after,32);
    str("\",\"tape_restored_exact\":"); str(restored?"true":"false");
    str(",\"error\":"); v11_serial_put_u32(error);
    if (!error) {
        str(",\"delta\":\""); hex(delta,sizeof(delta));
        str("\",\"wedge\":\""); hex(wedge,sizeof(wedge)); str("\"");
        v11_leaf_complete();
    }
    str("}");
    v11_emit_json_end();
}

extern void ne15_register(void);
void v11_register_external_modules(void) {
    ne15_register();
    static const HoloModuleDesc desc={162,"NEO_Q38",0,N-1,N,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,motion};
    (void)v11_register_payload_module(&desc,162);
}
