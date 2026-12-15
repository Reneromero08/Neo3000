/* NEO extensions of AGS V15 leaves. All packets are standalone, little endian.
 * This unit is appended to the pinned TaskHolo unit to use p58_check_3node.
 * No floating point, payload output targets or learned corrections in OP57.
 */
#define NEO_MAX 1024U
#define NEO_Q 67108864U
#define NEO_LIMIT 3072U
#define NEO_MAGIC 0x3531454eU
typedef struct {
    uint32_t magic, version, rows, width, rank, outputs, mode, epoch;
} neo_hdr;

static void json(const char *s) { v11_serial_puts(s); }
static void number(uint32_t v) { v11_serial_put_u32(v); }
static void hash(const uint8_t *h) { v11_serial_put_sha(h); }

static void tape_hash(volatile uint32_t *t, uint8_t *h) {
    v11_sha256_bytes((const uint8_t *)t, HOLO_V11_TAPE_BYTES, h);
}

static uint32_t snapshot[NEO_LIMIT];
static uint32_t word(volatile uint32_t *t, uint32_t i) { return t[i]-snapshot[i]; }

static void emit(volatile uint32_t *t, uint32_t start, uint32_t n) {
    const char *hex = "0123456789abcdef";
    json(",\"vector\":\"");
    for (uint32_t j=0;j<n;j++) {
        uint32_t u=word(t,start+j);
        for (unsigned k=0;k<4;k++,u>>=8) {
            v11_serial_putc(hex[(u>>4)&15U]);
            v11_serial_putc(hex[u&15U]);
        }
    }
    json("\"");
}

static void mark(volatile uint32_t *t,const char *key) {
    uint8_t h[32];
    tape_hash(t,h);
    json(",\""); json(key); json("\":\""); hash(h); json("\"");
}

static int bounded(uint32_t u) { return u<=NEO_Q || u>=0U-NEO_Q; }
static int valid_float(uint32_t u) { return (u & 0x7f800000U)!=0x7f800000U; }

static int admit(uint32_t op,const neo_hdr *h,const uint32_t *v,uint32_t bytes) {
    if (bytes<32U || h->magic!=NEO_MAGIC || h->version!=1 || h->rows<1 || h->rows>256 ||
        h->width<1 || h->width>NEO_MAX || h->mode>1) return 0;
    uint32_t n=h->width, b=h->rows, r=h->rank, m=h->outputs, count=0;
    if (op==57) {
        if (b>16 || !m || m>NEO_MAX || !r || r>64 || n+r+m>NEO_LIMIT || h->epoch) return 0;
        count=n*r+r*m+n*b;
    } else if (op==55) {
        if (r || m || h->mode || b>16 || h->epoch>4096) return 0;
        count=2*b*n;
    } else if (op==58) {
        if (n!=3 || r || m || h->mode || !h->epoch) return 0;
        count=b*12;
    } else return 0;
    if (bytes!=32U+4U*count) return 0;
    for (uint32_t i=0;i<count;i++) {
        if (op==57 && !bounded(v[i])) return 0;
        if (op==55 && !valid_float(v[i])) return 0;
        if (op==58 && ((i%4==2 && !valid_float(v[i])) || (i%4==3 && v[i]>1))) return 0;
    }
    return 1;
}

/* Dot products are bounded by 1024 * 2^52 = 2^62. Round unsigned magnitudes
 * to nearest, ties away from zero. The shared shift conserves dynamic range. */
static uint64_t mag64(int64_t x) { return (uint64_t)(x<0 ? -x : x); }

static unsigned project(volatile uint32_t *t,uint32_t src,uint32_t dst,
                        uint32_t n,uint32_t m,const int32_t *w) {
    int64_t dot[NEO_MAX];
    uint64_t peak=0;
    for (uint32_t j=0;j<m;j++) {
        int64_t a=0;
        for (uint32_t i=0;i<n;i++)
            a+=(int64_t)(int32_t)word(t,src+i)*w[j*n+i];
        dot[j]=a;
        if (mag64(a)>peak) peak=mag64(a);
    }
    unsigned s=0;
    while (peak>NEO_Q) { peak=(peak+1U)>>1; ++s; }
    for (uint32_t j=0;j<m;j++) {
        uint32_t a=(uint32_t)((mag64(dot[j])+((1ULL<<s)>>1))>>s);
        t[dst+j]+=dot[j]<0 ? 0U-a : a;
    }
    return s;
}

static void inverse(volatile uint32_t *t,uint32_t start,uint32_t n,const uint32_t *delta) {
    while (n) { --n; t[start+n]-=delta[n]; }
}

static void factored(volatile uint32_t *t,const neo_hdr *h,const uint32_t *v,unsigned b) {
    uint32_t n=h->width,r=h->rank,m=h->outputs;
    const uint32_t *x=v+n*r+r*m+b*n;
    uint32_t z[64], y[NEO_MAX];
    if (!h->mode) for (uint32_t i=0;i<n;i++) t[i]+=x[i];
    mark(t,"input");
    unsigned sa=project(t,0,n,n,r,(const int32_t *)v);
    for (unsigned j=0;j<r;j++) z[j]=word(t,n+j);
    mark(t,"latent");
    unsigned sb=project(t,n,n+r,r,m,(const int32_t *)(v+n*r));
    for (unsigned j=0;j<m;j++) y[j]=word(t,n+r+j);
    mark(t,"output");
    json(",\"a\":"); number(sa); json(",\"b\":"); number(sb);
    emit(t,n+r,m);
    inverse(t,n+r,m,y);
    inverse(t,n,r,z);
    if (!h->mode) inverse(t,0,n,x);
}

/* Delta the actual F32 words over the accepted checkpoint. An excessive
 * distance in ordered FP32 encodings reverses the new suffix only. */
static uint32_t ordered(uint32_t u) { return (u>>31) ? ~u : (u^0x80000000U); }

static void guard(volatile uint32_t *t,const neo_hdr *h,const uint32_t *v,unsigned b) {
    uint32_t n=h->width,max=0,d[NEO_MAX];
    const uint32_t *base=v+2*b*n,*trial=base+n;
    for (uint32_t i=0;i<n;i++) t[i]+=base[i];
    mark(t,"prefix");
    for (uint32_t i=0;i<n;i++) { d[i]=trial[i]-base[i]; t[i]+=d[i]; }
    mark(t,"draft");
    for (uint32_t i=0;i<n;i++) {
        uint32_t x=ordered(word(t,i)), y=ordered(base[i]);
        uint32_t err=x>=y ? x-y : y-x;
        if (err>max) max=err;
    }
    int flinch=max>h->epoch;
    if (flinch) inverse(t,0,n,d);
    json(",\"ulp\":"); number(max);
    json(",\"flinch\":"); number((uint32_t)flinch);
    mark(t,"selected");
    emit(t,0,n);
    if (!flinch) inverse(t,0,n,d);
    mark(t,"recovered");
    inverse(t,0,n,base);
}

static void agree(volatile uint32_t *t,const neo_hdr *h,const uint32_t *v,unsigned b) {
    const uint32_t *x=v+12*b;
    P58Vote votes[3];
    for (uint32_t i=0;i<12;i++) t[i]+=x[i];
    mark(t,"claims");
    for (uint32_t i=0;i<3;i++) {
        uint32_t k=4*i, margin=word(t,k+2);
        votes[i].node_id=word(t,k);
        votes[i].epoch=word(t,k+1);
        votes[i].claim_hash=(margin>>31) ? 0xffffffffU : 1U;
        votes[i].inv_ok=word(t,k+3) && (margin&0x7fffffffU) &&
            votes[i].node_id>=1 && votes[i].node_id<=3;
    }
    uint32_t accepted=p58_check_3node(votes,h->epoch);
    uint32_t verdict=accepted ? votes[0].claim_hash : 0;
    t[12]+=verdict;
    emit(t,12,1);
    t[12]-=verdict;
    inverse(t,0,12,x);
}

void neo_vector(uint32_t op,volatile uint32_t *t,const uint8_t *pay,uint32_t bytes,
                const uint8_t *before,const uint8_t *initrd,const uint8_t *tag) {
    const neo_hdr *h=(const neo_hdr *)pay;
    const uint32_t *v=(const uint32_t *)(pay+32);
    uint8_t check[32];
    v11_sha256_bytes(pay,bytes,check);
    v11_emit_json_begin();
    json("{\"opcode\":"); number(op);
    json(",\"initrd_sha256\":\""); hash(initrd);
    json("\",\"sha_tape_before\":\""); hash(before); json("\"");
    int valid=v11_sha_eq(tag,check) && admit(op,h,v,bytes);
    json(",\"accepted\":"); json(valid?"true":"false");
    json(",\"rows\":[");
    if (valid) {
        for (unsigned i=0;i<NEO_LIMIT;i++) snapshot[i]=t[i];
        for (unsigned b=0;b<h->rows;b++) {
            if (b) json(",");
            json("{\"index\":"); number(b);
            if (op==57) factored(t,h,v,b);
            if (op==55) guard(t,h,v,b);
            if (op==58) agree(t,h,v,b);
            mark(t,"closed");
            json("}");
        }
    }
    tape_hash(t,check);
    json("],\"sha_tape_after\":\""); hash(check);
    json("\",\"tape_restored_exact\":"); json(v11_sha_eq(before,check)?"true":"false");
    json("}");
    v11_emit_json_end();
}
