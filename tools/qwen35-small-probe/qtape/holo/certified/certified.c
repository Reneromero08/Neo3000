/* OP166. Admit a route against an independent observation before the
 * query payload read. Cache locations on exact identity, never values. */
#include "../chain165/chain.c"
#include "../chain165/guard.h"

enum { STOPPED=5, EDITS=5 };
typedef struct {
    Image previous[STEPS][LANES];
    uint8_t slot[STEPS][LANES];   /* zero = invalid, otherwise slot + 1 */
    int16_t witness[MAX][PIXELS];
} Lease;
static Lease lease;
_Static_assert(sizeof(Lease)==2584,"space");

/* All inputs are Q24. Reject out-of-range signed words before negating. */
static int observe(const Image *q,int16_t *dst) {
    for (unsigned j=0;j<PIXELS;j++) {
        int32_t x=(int32_t)q->x[j];
        if (x < -(1<<24) || x > (1<<24)) return 0;
        dst[j]=(int16_t)(x<0 ? -((-x+512)>>10) : ((x+512)>>10));
    }
    return 1;
}

static int identical(const Image *a,const Image *b) {
    uint32_t diff=0;
    for (unsigned j=0;j<PIXELS;j++) diff|=a->x[j]^b->x[j];
    return !diff;
}

static unsigned epoch166(volatile uint32_t *t,unsigned reuse,unsigned fault) {
    Action paths[LANES];
    Image x[LANES];
    Cell v;
    Key proposal;
    uint8_t h[32],z[32],expected[32],status[LANES]={0};
    unsigned err=0;
    if (!receive(expected,32)) return 4;
    for (unsigned i=0;i<MAX;i++) {
        if (!receive(&v,sizeof(v))) {err=4; goto done;}
        if (!valid(&v)) {err=6; goto done;}
        if (fault==1 && i==5) v.x[0]^=1;
        write_cell(t,i,&v);
    }
    erase(&v,sizeof(v));
    if (!logical(t,expected)) {err=11; goto done;}
    tapehash(t,h);
    v11_serial_putc('H'); send(h,sizeof(h));
    if (!receive(x,sizeof(x))) {err=4; goto done;}
    for (unsigned i=0;i<LANES;i++)
        for (unsigned j=0;j<PIXELS;j++) paths[i].pull[j]=(uint8_t)j;
    for (unsigned s=0;s<STEPS;s++) {
        uint8_t need=0;
        for (unsigned i=0;i<LANES;i++) {
            if (status[i]) {status[i]=STOPPED; continue;}
            if (!reuse || !lease.slot[s][i] || !identical(&x[i],&lease.previous[s][i]))
                need|=(uint8_t)(1U<<i);
        }
        v11_serial_putc('Q'); send(&need,1);
        for (unsigned i=0;i<LANES;i++) {
            if (status[i]) continue;
            unsigned a;
            if (need&(1U<<i)) {
                lease.slot[s][i]=0;
                if (!receive(&proposal,sizeof(proposal))) {err=4; goto done;}
                a=closest(&proposal,MAX,0);
                if (a>=MAX) {err=7; goto done;}
            } else a=(unsigned)lease.slot[s][i]-1;
            int16_t camera[PIXELS];
            if (!observe(&x[i],camera)) {err=6; goto done;}
            status[i]=(uint8_t)neo165_check(lease.witness,camera,a);
            if (status[i]) {
                lease.slot[s][i]=0;
                erase(&x[i],sizeof(x[i]));
                continue;
            }
            if (reuse) {
                lease.previous[s][i]=x[i];
                lease.slot[s][i]=(uint8_t)(a+1);
            }
            /* Every hit rereads the live value and recomposes the action. */
            read_cell(t,a,&v);
            if (!valid(&v)) {err=6; goto done;}
            Action prev=paths[i];
            for (unsigned j=0;j<PIXELS;j++)
                paths[i].pull[j]=prev.pull[v.x[PIXELS+j]];
            for (unsigned j=0;j<PIXELS;j++)
                x[i].x[j]=v.x[s==2 ? paths[i].pull[j] : j];
        }
        if (fault==3 && s==0) t[677]^=1;
        tapehash(t,z);
        if (fault==3 && s==0) t[677]^=1;
        if (!v11_sha_eq(h,z)) {err=8; goto done;}
        v11_serial_putc('Y'); send(status,LANES); send(x,sizeof(x));
        if (s==0 && fault==2) {err=2; goto done;}
    }
done:
    erase(paths,sizeof(paths)); erase(x,sizeof(x));
    erase(&v,sizeof(v)); erase(&proposal,sizeof(proposal));
    return err;
}
static unsigned run166(volatile uint32_t *t,unsigned fault) {
    uint32_t mode;
    if (!receive(&mode,4) || mode>3 || !receive(state.keys,sizeof(state.keys))
        || !receive(lease.witness,sizeof(lease.witness))) return 4;
    for (unsigned i=0;i<MAX;i++) for (unsigned j=0;j<PIXELS;j++) {
        int a=lease.witness[i][j];
        if (a< -16384 || a>16384) return 6;
    }
    if (!enroll(MAX)) return 3;
    for (unsigned i=0;i<MAX;i++) project(t,i,&state.anchor[i]);
    unsigned err=0;
    for (unsigned n=0;n<(mode>=2 ? EDITS : 1) && !err;n++)
        err=epoch166(t,mode&1U,fault);
    if (!undo(t,MAX)) err=10;
    return err;
}
static void op166(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Config *cfg=(const Config *)pay;
    uint8_t h[32],owner[32];
    unsigned err=1,loans=0;
    hash(pay,len,h);
    if (len==sizeof(Config) && v11_sha_eq(h,tag) && cfg->magic==0x3636314eU &&
        cfg->version==1 && cfg->n==MAX && cfg->count && cfg->count<=16 && cfg->fault<=3) {
        v11_serial_putc('R'); send(initrd,32); send(before,32);
        owner_mask(t);
        tapehash(t,owner);
        v11_serial_putc('D'); send(owner,32);
        for (;loans<cfg->count;loans++) {
            err=run166(t,cfg->fault);
            erase(&state,sizeof(state));
            erase(&lease,sizeof(lease));
            tapehash(t,h);
            if (!v11_sha_eq(owner,h)) err=10;
            v11_serial_putc('Z'); send(h,32);
            if (err) break;
        }
        if (err!=10) {v11_serial_putc('F'); owner_mask(t);}
    }
    tapehash(t,h);
    if (!v11_sha_eq(before,h)) err=10;
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":166,\"initrd_sha256\":\""); v11_serial_put_sha(initrd);
    v11_serial_puts("\",\"sha_tape_before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"sha_tape_after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"tape_restored_exact\":"); v11_serial_puts(err==10?"false":"true");
    v11_serial_puts(",\"loans\":"); v11_serial_put_u32(loans);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if (!err) v11_leaf_complete();
    v11_emit_json_end();
}
void neo166_register(void) {
    static const HoloModuleDesc desc={166,"NEO_CERT",0,ACTIVE-1,ACTIVE,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,op166};
    (void)v11_register_payload_module(&desc,166);
}
