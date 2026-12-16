/* OP164. Natural cue selection, binary linear storage and inverse on occupied words.
 * The leaf saves projections of the owner, never the whole loan or previous writes.
 * All vector operations are on unsigned words, including the bits of signed Q24. */
#include "holo_v11_abi.h"
enum { D=32, W=64, MAX=32, ACTIVE=W*D };
typedef struct { uint32_t magic,version,n,count,fault; } Config;
typedef struct { int16_t k[D]; } Key;
typedef struct { uint32_t x[D]; } Cell;
typedef struct { Key key; Cell val; } Write;
typedef struct { uint32_t bits[2]; } Mask;
typedef struct {
    Key keys[MAX];
    Mask rows[MAX], dual[MAX];
    Cell anchor[MAX];
    uint8_t route[2*MAX];
} State;
static State state;
_Static_assert(sizeof(Key)==64 && sizeof(Cell)==128 && sizeof(Write)==192 && sizeof(Config)==20,"wire");

static void erase(void *p,uint32_t bytes) {
    volatile uint8_t *b=p;
    while(bytes--) *b++=0;
}
static void send(const void *p,unsigned bytes) {
    const uint8_t *s=p;
    while(bytes--) v11_serial_putc((char)*s++);
}
static void get(void *p,unsigned bytes) {
    uint8_t *d=p;
    while(bytes--) {
        while(!(v11_inb(0x3fd)&1U)) {}
        *d++=v11_inb(0x3f8);
    }
}
static void hash(const volatile void *p,unsigned bytes,uint8_t h[32]) {
    v11_sha256_bytes((const uint8_t *)p,bytes,h);
}
static int receive(void *p,unsigned bytes) {
    uint8_t expected[32],actual[32];
    get(p,bytes);
    get(expected,32);
    hash(p,bytes,actual);
    return v11_sha_eq(actual,expected);
}
static void tapehash(volatile uint32_t *t,uint8_t h[32]) {
    hash(t,HOLO_V11_TAPE_BYTES,h);
}
static int key_ok(const Key *a) {
    uint32_t norm=0;
    for(unsigned j=0;j<D;j++) {
        int x=a->k[j];
        if(x < -8192 || x>8192) return 0;
        norm+=(uint32_t)(x*x);
    }
    return norm>=67000000U && norm<=67200000U;
}
static unsigned closest(const Key *a,unsigned n,int exact) {
    if(!key_ok(a)) return MAX;
    unsigned best=MAX, low=0xffffffffU;
    for(unsigned i=0;i<n;i++) {
        uint32_t dist=0;
        for(unsigned j=0;j<D;j++) {
            int x=(int)a->k[j]-(int)state.keys[i].k[j];
            dist+=(uint32_t)(x*x);
        }
        if(dist<low) { best=i; low=dist; }
    }
    return (exact && low) ? MAX : best;
}
static int enroll(unsigned n) {
    Mask work[MAX];
    unsigned pivot[MAX];
    uint32_t transform[MAX];
    for(unsigned i=0;i<n;i++) {
        if(!key_ok(&state.keys[i])) return 0;
        for(unsigned b=0;b<2;b++) {
            uint32_t plane=0;
            for(unsigned j=0;j<D;j++)
                plane|=(uint32_t)(((uint16_t)state.keys[i].k[j]>>b)&1U)<<j;
            state.rows[i].bits[b]=plane;
            state.dual[i].bits[b]=0;
        }
        work[i]=state.rows[i];
        transform[i]=1U<<i;
    }
    /* Reduce the selected columns to identity, tracking the left row operations. */
    unsigned rank=0;
    for(unsigned j=0;j<W && rank<n;j++) {
        uint32_t bit=1U<<(j%32);
        unsigned r=rank;
        while(r<n && !(work[r].bits[j/32]&bit)) r++;
        if(r==n) continue;
        Mask temp=work[rank]; work[rank]=work[r]; work[r]=temp;
        uint32_t a=transform[rank]; transform[rank]=transform[r]; transform[r]=a;
        for(unsigned i=0;i<n;i++) if(i!=rank && (work[i].bits[j/32]&bit)) {
            work[i].bits[0]^=work[rank].bits[0];
            work[i].bits[1]^=work[rank].bits[1];
            transform[i]^=transform[rank];
        }
        pivot[rank++]=j;
    }
    if(rank!=n) return 0;
    for(unsigned i=0;i<n;i++) for(unsigned j=0;j<n;j++)
        if(transform[i]&(1U<<j)) state.dual[j].bits[pivot[i]/32]|=1U<<(pivot[i]%32);
    for(unsigned i=0;i<n;i++) for(unsigned j=0;j<n;j++) {
        uint32_t v=(state.rows[i].bits[0]&state.dual[j].bits[0]) ^
                   (state.rows[i].bits[1]&state.dual[j].bits[1]);
        unsigned parity=0;
        while(v) { parity^=1; v&=v-1; }
        if(parity!=(i==j)) return 0;
    }
    return 1;
}
static void project(volatile uint32_t *t,unsigned slot,Cell *out) {
    for(unsigned r=0;r<D;r++) out->x[r]=0;
    for(unsigned b=0;b<2;b++) for(uint32_t z=state.dual[slot].bits[b];z;z&=z-1) {
        volatile uint32_t *p=t+D*(32*b+__builtin_ctz(z));
        for(unsigned r=0;r<D;r++) out->x[r]^=p[r];
    }
}
static void read_cell(volatile uint32_t *t,unsigned slot,Cell *out) {
    project(t,slot,out);
    for(unsigned r=0;r<D;r++) out->x[r]^=state.anchor[slot].x[r];
}
static void spread(volatile uint32_t *t,unsigned slot,const Cell *change) {
    for(unsigned b=0;b<2;b++) for(uint32_t z=state.rows[slot].bits[b];z;z&=z-1) {
        volatile uint32_t *p=t+D*(32*b+__builtin_ctz(z));
        for(unsigned r=0;r<D;r++) p[r]^=change->x[r];
    }
}
static void write_cell(volatile uint32_t *t,unsigned slot,const Cell *value) {
    Cell change;
    read_cell(t,slot,&change);
    for(unsigned r=0;r<D;r++) change.x[r]^=value->x[r];
    spread(t,slot,&change);
    erase(&change,sizeof(change));
}
static void swap_pairs(volatile uint32_t *t,unsigned n) {
    Cell a,b;
    for(unsigned i=0;i<n;i+=2) {
        read_cell(t,i,&a);
        read_cell(t,i+1,&b);
        for(unsigned r=0;r<D;r++) a.x[r]^=b.x[r];
        spread(t,i,&a);
        spread(t,i+1,&a);
    }
    erase(&a,sizeof(a));
    erase(&b,sizeof(b));
}
static int undo(volatile uint32_t *t,unsigned n) {
    Cell c;
    uint32_t bad=0;
    for(unsigned i=0;i<n;i++) {
        read_cell(t,i,&c);
        spread(t,i,&c);
    }
    for(unsigned i=0;i<n;i++) {
        read_cell(t,i,&c);
        for(unsigned r=0;r<D;r++) bad|=c.x[r];
    }
    erase(&c,sizeof(c));
    return !bad;
}
static uint32_t next_random(uint32_t *s) {
    *s=1664525U*(*s)+1013904223U;
    return *s;
}
static void distract(volatile uint32_t *t,unsigned a,uint32_t *s) {
    Cell val;
    for(unsigned r=0;r<D;r++) val.x[r]=next_random(s);
    write_cell(t,a,&val);
    erase(&val,sizeof(val));
}
static int messages(volatile uint32_t *t,unsigned n,unsigned odd) {
    Write w;
    uint32_t seen=0;
    unsigned error=0;
    for(unsigned j=0;j<n/2;j++) {
        if(!receive(&w,sizeof(w))) { error=4; break; }
        unsigned a=closest(&w.key,n,1);
        if(a==MAX || (a&1)!=odd || (seen&(1U<<a))) { error=5; break; }
        seen|=1U<<a;
        for(unsigned r=0;r<D;r++) {
            int32_t v=(int32_t)w.val.x[r];
            if(v<=-(1<<25) || v>=(1<<25)) error=6;
        }
        if(error) break;
        write_cell(t,a,&w.val);
    }
    erase(&w,sizeof(w));
    return error;
}
static void emit_reads(volatile uint32_t *t,unsigned n) {
    Cell c;
    for(unsigned i=0;i<n;i++) {
        read_cell(t,state.route[i],&c);
        send(&c,sizeof(c));
    }
    erase(&c,sizeof(c));
}
static unsigned checkpoint(volatile uint32_t *t,unsigned n,unsigned fault) {
    uint8_t h[32],z[32],back[32];
    tapehash(t,h);
    v11_serial_putc('H'); send(h,32);
    for(unsigned i=0;i<2*n;i++) {
        Key q;
        if(!receive(&q,sizeof(q))) return 4;
        unsigned a=closest(&q,n,0);
        if(a==MAX) return 7;
        state.route[i]=(uint8_t)a;
    }
    /* A test-only fault comes with its own known inverse. It must cause refusal. */
    if(fault==2) t[733]^=32U;
    tapehash(t,z);
    if(fault==2) t[733]^=32U;
    if(!v11_sha_eq(h,z)) return 8;
    v11_serial_putc('Y'); send(state.route,2*n);
    emit_reads(t,2*n);
    swap_pairs(t,n);
    tapehash(t,z);
    send(z,32);
    emit_reads(t,n);
    swap_pairs(t,n);
    tapehash(t,back);
    send(back,32);
    if(v11_sha_eq(h,z) || !v11_sha_eq(h,back)) return 9;
    return 0;
}
static unsigned history(volatile uint32_t *t,const Config *cfg,unsigned *checks) {
    unsigned n=cfg->n;
    uint32_t seed;
    if(!receive(&seed,4) || !receive(state.keys,n*sizeof(Key))) return 4;
    if(!enroll(n)) return 3;
    for(unsigned i=0;i<n;i++) project(t,i,&state.anchor[i]);
    for(unsigned i=0;i<n;i++) distract(t,i,&seed);
    unsigned err=messages(t,n,0);
    unsigned cursor=n+n/2;
    for(unsigned end=512;!err && end<=8192;end*=16) {
        while(cursor<end-n/2) {
            unsigned a=1+2*((next_random(&seed)>>16)%(n/2));
            distract(t,a,&seed);
            cursor++;
            if(cfg->fault==1 && cursor==257) { err=2; break; }
        }
        if(!err) err=messages(t,n,1);
        cursor+=n/2;
        if(!err) err=checkpoint(t,n,cfg->fault);
        if(!err) (*checks)++;
    }
    if(!undo(t,n)) return 10;
    return err;
}
/* Test owner only. It changes the kernel seed image to arbitrary incoming bytes.
 * It receives the inverse only after the inner lease has passed its return check. */
static void owner_mask(volatile uint32_t *t) {
    for(unsigned i=0;i<ACTIVE;i++) {
        uint32_t x;
        get(&x,4);
        t[i]^=x;
    }
}
static void op(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
               const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
               uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Config *cfg=(const Config *)pay;
    uint8_t h[32],owner[32];
    unsigned err=1,loans=0,checks=0;
    hash(pay,len,h);
    if(len==sizeof(Config) && v11_sha_eq(h,tag) && cfg->magic==0x3436314eU && cfg->version==1 &&
       (cfg->n==4 || cfg->n==8 || cfg->n==16 || cfg->n==32) && cfg->count && cfg->count<=16 && cfg->fault<=2) {
        v11_serial_putc('R'); send(initrd,32); send(before,32);
        owner_mask(t);
        tapehash(t,owner);
        v11_serial_putc('D'); send(owner,32);
        for(;loans<cfg->count;loans++) {
            err=history(t,cfg,&checks);
            erase(&state,sizeof(state));
            tapehash(t,h);
            if(!v11_sha_eq(h,owner)) err=10;
            v11_serial_putc('Z'); send(h,32);
            if(err) break;
        }
        if(err!=10) {
            v11_serial_putc('F');
            owner_mask(t);
        }
    }
    tapehash(t,h);
    if(!v11_sha_eq(before,h)) err=10;
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":164,\"initrd_sha256\":\""); v11_serial_put_sha(initrd);
    v11_serial_puts("\",\"sha_tape_before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"sha_tape_after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"tape_restored_exact\":"); v11_serial_puts(err==10?"false":"true");
    v11_serial_puts(",\"loans\":"); v11_serial_put_u32(loans);
    v11_serial_puts(",\"checks\":"); v11_serial_put_u32(checks);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if(!err) v11_leaf_complete();
    v11_emit_json_end();
}
void neo164_register(void) {
    static const HoloModuleDesc desc={164,"NEO_NATURAL",0,ACTIVE-1,ACTIVE,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,op};
    (void)v11_register_payload_module(&desc,164);
}
