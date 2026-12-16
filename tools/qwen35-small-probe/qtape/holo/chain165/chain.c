/* On each 8 KiB loan, run three queries per lane. The only replies
 * before return are hashes and continuous camera coordinates. */
#ifndef NEO_HOST_CHECK
#include "../natural/natural.c"
#endif

enum { LANES=8, PIXELS=16, STEPS=3 };
typedef struct { uint32_t x[PIXELS]; } Image;
typedef struct { uint8_t pull[PIXELS]; } Action;

static int valid(const Cell *v) {
    unsigned mask=0;
    for (unsigned j=0;j<PIXELS;j++) {
        int32_t x=(int32_t)v->x[j];
        unsigned p=v->x[PIXELS+j];
        if (x<-(1<<24) || x>(1<<24) || p>=PIXELS) return 0;
        mask |= 1U<<p;
    }
    return mask==65535;
}

/* Verify against an independent digest of the *requested* value table.
 * A logical flip can be undone perfectly and still fail this test. */
static int logical(volatile uint32_t *t,const uint8_t expected[32]) {
    Cell x;
    uint8_t buf[64]={0};
    for (unsigned i=0;i<MAX;i++) {
        read_cell(t,i,&x);
        hash(&x,sizeof(x),buf+32);
        hash(buf,sizeof(buf),buf);
    }
    int ok=v11_sha_eq(buf,expected);
    erase(buf,sizeof(buf));
    erase(&x,sizeof(x));
    return ok;
}
static unsigned play(volatile uint32_t *t,unsigned fault) {
    Action paths[LANES];
    Image out[LANES];
    Cell v;
    Key q;
    uint8_t h[32],z[32],expected[32];
    unsigned err=0;
    if (!receive(state.keys,sizeof(state.keys)) || !receive(expected,32)) return 4;
    if (!enroll(MAX)) return 3;
    for (unsigned a=0;a<MAX;a++) project(t,a,&state.anchor[a]);
    for (unsigned i=0;i<MAX;i++) {
        if (!receive(&v,sizeof(v))) {err=4; goto finish;}
        if (!valid(&v)) {err=6; goto finish;}
        if (fault==1 && i==5) v.x[0]^=1;
        write_cell(t,i,&v);
    }
    erase(&v,sizeof(v));
    if (!logical(t,expected)) {err=11; goto finish;}
    tapehash(t,h);
    v11_serial_putc('H'); send(h,sizeof(h));
    for (unsigned i=0;i<LANES;i++)
        for (unsigned j=0;j<PIXELS;j++) paths[i].pull[j]=(uint8_t)j;
    for (unsigned s=0;s<STEPS;s++) {
        for (unsigned i=0;i<LANES;i++) {
            if (!receive(&q,sizeof(q))) {err=4; goto finish;}
            unsigned a=closest(&q,MAX,0);
            if (a>=MAX) {err=7; goto finish;}
            read_cell(t,a,&v);
            if (!valid(&v)) {err=6; goto finish;}
            Action prev=paths[i];
            for (unsigned j=0;j<PIXELS;j++)
                paths[i].pull[j]=prev.pull[v.x[PIXELS+j]];
            for (unsigned j=0;j<PIXELS;j++)
                out[i].x[j]=v.x[s==2 ? paths[i].pull[j] : j];
        }
        tapehash(t,z);
        if (!v11_sha_eq(h,z)) {err=8; goto finish;}
        v11_serial_putc('Y'); send(out,sizeof(out));
        if (s==0 && fault==2) {err=2; goto finish;}
    }
finish:
    if (!undo(t,MAX)) err=10;
    erase(paths,sizeof(paths)); erase(out,sizeof(out));
    erase(&v,sizeof(v)); erase(&q,sizeof(q));
    return err;
}

static void op165(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Config *cfg=(const Config *)pay;
    uint8_t h[32],owner[32];
    unsigned err=1,loans=0;
    hash(pay,len,h);
    if (len==sizeof(Config) && v11_sha_eq(h,tag) && cfg->magic==0x3536314eU &&
        cfg->version==1 && cfg->n==MAX && cfg->count && cfg->count<=16 && cfg->fault<=2) {
        v11_serial_putc('R'); send(initrd,32); send(before,32);
        owner_mask(t);
        tapehash(t,owner);
        v11_serial_putc('D'); send(owner,32);
        for (;loans<cfg->count;loans++) {
            err=play(t,cfg->fault);
            erase(&state,sizeof(state));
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
    v11_serial_puts("{\"opcode\":165,\"initrd_sha256\":\""); v11_serial_put_sha(initrd);
    v11_serial_puts("\",\"sha_tape_before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"sha_tape_after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"tape_restored_exact\":"); v11_serial_puts(err==10?"false":"true");
    v11_serial_puts(",\"loans\":"); v11_serial_put_u32(loans);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if (!err) v11_leaf_complete();
    v11_emit_json_end();
}
void neo165_register(void) {
    static const HoloModuleDesc desc={165,"NEO_CHAIN",0,ACTIVE-1,ACTIVE,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,op165};
    (void)v11_register_payload_module(&desc,165);
}
