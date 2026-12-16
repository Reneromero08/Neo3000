/* OP163. Streaming neutral Qwen head 8, with and without write feedback.
 * Each matrix lives only as XOR against its original 512 dirty words.
 * The original 1,024 words are explicit restoration space. No per-write log. */
#include "holo_v11_abi.h"

enum { COL=16, ROW=32, AREA=512, LOAN=1024, BLOCK=8 };
typedef struct { uint32_t magic,version,histories,limit,fault; } Config;
typedef struct { int8_t k[COL]; int32_t x[ROW]; } Write;
typedef struct { int8_t k[2][COL]; } Ask;
static uint32_t original[LOAN];
static Write block[BLOCK];
static Ask request;
static int32_t response[5][2][ROW];
static uint32_t checked;
_Static_assert(sizeof(Write)==144 && sizeof(Ask)==32 && sizeof(Config)==20,"wire");

static void clear(void *buf, unsigned n) {
    volatile uint8_t *p=buf;
    while(n--) *p++=0;
}
static void emit(const void *buf,unsigned n) {
    const uint8_t *p=buf;
    while(n--) v11_serial_putc((char)*p++);
}
static void hash(const volatile void *buf,unsigned n,uint8_t *h) {
    v11_sha256_bytes((const uint8_t *)buf,n,h);
}
static void receive(void *buf,unsigned n) {
    uint8_t *p=buf;
    while(n--) {
        while(!(v11_inb(0x3fd)&1U)) {}
        *p++=v11_inb(0x3f8);
    }
}
static int valid(const int8_t *k) {
    unsigned common=0,part=0;
    for(unsigned i=0;i<COL;i++) {
        int n=k[i];
        if(n==2 || n==-2) common++;
        else if(n==1 || n==-1) part++;
        else if(n) return 0;
    }
    return common==3 && part==4;
}
static int dual(int n) { return (n==1 || n==-1) ? n : 0; }
static int64_t nearest(int64_t x) {
    return x<0 ? -((-x+16)>>5) : (x+16)>>5;
}
static int32_t cell(volatile uint32_t *t,unsigned i) {
    return (int32_t)(t[i]^original[i]);
}
static int store(volatile uint32_t *t,unsigned i,int64_t v) {
    if(v<=-2147483647LL || v>2147483647LL) return 0;
    t[i]=original[i]^(uint32_t)v;
    return 1;
}

/* k = signed wire / 4. x is Q24, the two matrices are Q26.
 * Ordinary S' = S + (x-Sk) k^T/2. Corrected S' = S + (x-Su) k^T.
 * u has only the four private signs. The correction is exactly integral. */
static unsigned write_one(volatile uint32_t *t,const Write *w) {
    if(!valid(w->k)) return 2;
    for(unsigned r=0;r<ROW;r++) {
        int32_t x=w->x[r];
        if(x<=-(1<<25) || x>=(1<<25)) return 3;
        unsigned b=r*COL;
        int64_t raw=0,prior=0;
        for(unsigned j=0;j<COL;j++) {
            raw+=(int64_t)cell(t,b+j)*w->k[j];
            prior+=(int64_t)cell(t,b+j+AREA)*dual(w->k[j]);
        }
        if(prior%4) return 4;
        int64_t delta=x-prior/4;
        for(unsigned j=0;j<COL;j++) {
            int k=w->k[j];
            if(!k) continue;
            int64_t change=nearest((16LL*x-raw)*k);
            if(!store(t,b+j,cell(t,b+j)+change) ||
               !store(t,b+j+AREA,cell(t,b+j+AREA)+delta*k)) return 5;
        }
    }
    return 0;
}

/* Preserve raw projections in Q28, dual projections in Q26. */
static int sense(volatile uint32_t *t,unsigned arm,unsigned off,int use_dual) {
    for(unsigned q=0;q<2;q++) for(unsigned r=0;r<ROW;r++) {
        int64_t y=0;
        for(unsigned j=0;j<COL;j++) {
            int n=request.k[q][j];
            y+=(int64_t)cell(t,off+r*COL+j)*(use_dual ? dual(n) : n);
        }
        if(y<=-2147483647LL || y>2147483647LL) return 0;
        response[arm][q][r]=(int32_t)y;
    }
    return 1;
}
static void swap_columns(volatile uint32_t *t) {
    for(unsigned j=0;j<COL;j++) {
        if(dual(request.k[0][j])*dual(request.k[1][j])!=-1) continue;
        for(unsigned i=AREA+j;i<LOAN;i+=COL)
            t[i]=original[i]^(0U-(uint32_t)cell(t,i));
    }
}
static unsigned read_pair(volatile uint32_t *t,uint32_t fault) {
    uint8_t h[32],z[32];
    hash(t,HOLO_V11_TAPE_BYTES,h);
    v11_serial_putc('H'); emit(h,32);
    receive(&request,sizeof(request));
    if(!valid(request.k[0]) || !valid(request.k[1])) return 2;
    int a=0,b=0;
    for(unsigned j=0;j<COL;j++) {
        int u=request.k[0][j],v=request.k[1][j];
        a+=u*v;
        b+=dual(u)*dual(v);
        if((u<0?-u:u)!=(v<0?-v:v)) return 6;
    }
    if(a!=12 || b) return 6;
    if(fault==1) t[AREA+7]^=1;
    hash(t,HOLO_V11_TAPE_BYTES,z);
    if(!v11_sha_eq(h,z)) return 7;
    if(!sense(t,0,0,0) || !sense(t,1,0,1) ||
       !sense(t,2,AREA,0) || !sense(t,3,AREA,1)) return 5;
    swap_columns(t);
    if(!sense(t,4,AREA,1)) return 5;
    hash(t,HOLO_V11_TAPE_BYTES,z);
    swap_columns(t);
    uint8_t back[32];
    hash(t,HOLO_V11_TAPE_BYTES,back);
    if(!v11_sha_eq(back,h)) return 8;
    v11_serial_putc('Y'); emit(z,32); emit(back,32); emit(response,sizeof(response));
    checked++;
    clear(response,sizeof(response));
    return 0;
}

static void restore(volatile uint32_t *t) {
    for(unsigned i=0;i<LOAN;i++) t[i]=original[i];
}
static unsigned history(volatile uint32_t *t,const Config *cfg,const uint8_t *before) {
    uint8_t h[32],expected[32];
    unsigned next=8;
    for(unsigned n=0;n<cfg->limit;n+=BLOCK) {
        receive(block,sizeof(block));
        receive(expected,32);
        hash(block,sizeof(block),h);
        if(!v11_sha_eq(h,expected)) return 9;
        for(unsigned i=0;i<BLOCK;i++) {
            unsigned bad=write_one(t,&block[i]);
            if(bad) return bad;
        }
        clear(block,sizeof(block));
        if(n+BLOCK==next) {
            unsigned bad=read_pair(t,cfg->fault);
            if(bad) return bad;
            next*=4;
        }
    }
    restore(t);
    if(!sense(t,3,AREA,1)) return 5;
    hash(t,HOLO_V11_TAPE_BYTES,h);
    if(!v11_sha_eq(h,before)) return 10;
    v11_serial_putc('Z'); emit(h,32); emit(response[3],sizeof(response[3]));
    clear(&request,sizeof(request));
    clear(response,sizeof(response));
    return 0;
}

static void op(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
               const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
               uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Config *cfg=(const Config *)pay;
    uint8_t h[32];
    unsigned err=1,loans=0;
    hash(pay,len,h);
    checked=0;
    if(len==sizeof(Config) && v11_sha_eq(h,tag) && cfg->magic==0x3833554e &&
       cfg->version==1 && cfg->histories && cfg->histories<=32 &&
       (cfg->limit==8 || cfg->limit==32 || cfg->limit==128 || cfg->limit==512 ||
        cfg->limit==2048 || cfg->limit==8192) && cfg->fault<=1) {
        for(unsigned i=0;i<LOAN;i++) original[i]=t[i];
        v11_serial_putc('R'); emit(initrd,32); emit(before,32);
        for(;loans<cfg->histories;loans++) {
            err=history(t,cfg,before);
            if(err) break;
        }
        restore(t);
        for(unsigned i=0;i<LOAN;i++) if(t[i]!=original[i]) err=10;
        clear(original,sizeof(original));
        clear(block,sizeof(block));
        clear(response,sizeof(response));
        clear(&request,sizeof(request));
    }
    hash(t,HOLO_V11_TAPE_BYTES,h);
    if(!v11_sha_eq(before,h)) err=10;
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":163,\"initrd_sha256\":\""); v11_serial_put_sha(initrd);
    v11_serial_puts("\",\"sha_tape_before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"sha_tape_after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"tape_restored_exact\":"); v11_serial_puts(err==10?"false":"true");
    v11_serial_puts(",\"loans\":"); v11_serial_put_u32(loans);
    v11_serial_puts(",\"checks\":"); v11_serial_put_u32(checked);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if(!err) v11_leaf_complete();
    v11_emit_json_end();
}

extern void ne15_register(void);
void v11_register_external_modules(void) {
    ne15_register();
    static const HoloModuleDesc desc={163,"NEO_STREAM",0,LOAN-1,LOAN,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,op};
    (void)v11_register_payload_module(&desc,163);
}
