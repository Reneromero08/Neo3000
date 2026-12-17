/* OP188. Online Qwen3.5-0.8B layer zero. The live bank holds two GDN rows
 * per head. Walk the other 63 banks in alternating order, exchanging them
 * in place. Only the occupied bank can supply the last tile at the next step. */
#include "../natural/natural.c"
#include "math32.h"
enum { WIDTH=1024, V=2048, FF=3584, H=128, BANK=4096 };
typedef struct {
    F pre[WIDTH], a[16], conv[3*V][4], bias[16];
    B alpha[16][WIDTH], beta[16][WIDTH], qkv[3*V][WIDTH], gate[V][WIDTH];
    F gn[H];
    B out[WIDTH][V], down[WIDTH][FF], left[FF][WIDTH], up[FF][WIDTH];
    F post[WIDTH];
} Weights;
_Static_assert(sizeof(Weights)==43164288 && HOLO_V11_TAPE_BYTES==BANK*4,"Qwen layout");
static F backing[BANK], spill[63][BANK], gdn_history[3*V][3];
static F x[WIDTH], mix[3*V], y[V], decay[16], rate[16];
static B u[WIDTH], z[V], hidden[FF];
static volatile F *loan;

static F gdn_read_cell(unsigned i) { return loan[i]^backing[i]; }
static void gdn_write_cell(unsigned i,F a) { loan[i]=backing[i]^a; }
static void exchange(unsigned edge) {
    for(unsigned i=0;i<BANK;i++) {
        F a=gdn_read_cell(i);
        gdn_write_cell(i,spill[edge][i]);
        spill[edge][i]=a;
    }
}
/* Match 32-lane SSE accumulation and horizontal reduction on CatCAS. */
static F dot(unsigned base,const F *vec) {
    F lanes[32]={0};
    for(unsigned j=0;j<H;j++)
        lanes[j%32]=plus32(lanes[j%32],times32(gdn_read_cell(base+j),vec[j]));
    for(unsigned n=16;n>=4;n/=2)
        for(unsigned j=0;j<n;j++) lanes[j]=plus32(lanes[j],lanes[j+n]);
    return plus32(plus32(lanes[0],lanes[1]),plus32(lanes[2],lanes[3]));
}
static void delta(unsigned pos) {
    for(unsigned i=0;i<64;i++) {
        unsigned tile=(pos&1)?63-i:i;
        if(i) exchange((pos&1)?tile:tile-1);
        for(unsigned r=0;r<32;r++) {
            unsigned h=r/2, b=r*H, v=h*H+2*tile+(r&1);
            const F *q=mix+h*H, *k=q+V;
            for(unsigned j=0;j<H;j++) gdn_write_cell(b+j,times32(gdn_read_cell(b+j),decay[h]));
            F d=times32(plus32(mix[2*V+v],dot(b,k)^SIGN),rate[h]);
            for(unsigned j=0;j<H;j++) gdn_write_cell(b+j,plus32(gdn_read_cell(b+j),times32(k[j],d)));
            y[v]=times32(dot(b,q),0x3db504f3U);
        }
    }
}
static void normalize(const F *weights) {
    F scale=norm(x,WIDTH,1);
    for(unsigned i=0;i<WIDTH;i++) u[i]=bf(times32(times32(x[i],scale),weights[i]));
}
static void layer(const Weights *w,unsigned pos) {
    normalize(w->pre);
    for(unsigned h=0;h<16;h++) {
        F a=plus32(project_n(u,w->alpha[h],WIDTH),w->bias[h]);
        decay[h]=exponential(times32(softplus(a),w->a[h]));
        rate[h]=quotient32(ONE,plus32(ONE,exponential(project_n(u,w->beta[h],WIDTH)^SIGN)));
    }
    for(unsigned i=0;i<3*V;i++) {
        F value=project_n(u,w->qkv[i],WIDTH), acc=0;
        F *past=gdn_history[i];
        for(unsigned j=0;j<4;j++) acc=plus32(acc,times32(j==3?value:past[j],w->conv[i][j]));
        past[0]=past[1]; past[1]=past[2]; past[2]=value;
        mix[i]=silu32(acc);
    }
    for(unsigned i=0;i<2*V;i+=H) {
        F scale=norm(mix+i,H,0);
        for(unsigned j=i;j<i+H;j++) mix[j]=times32(mix[j],scale);
    }
    delta(pos);
    for(unsigned i=0;i<V;i+=H) {
        F scale=norm(y+i,H,1);
        for(unsigned j=i;j<i+H;j++) {
            F g=silu32(project_n(u,w->gate[j],WIDTH));
            z[j]=bf(times32(times32(times32(y[j],scale),w->gn[j-i]),g));
        }
    }
    for(unsigned i=0;i<WIDTH;i++) x[i]=plus32(x[i],project_n(z,w->out[i],V));
    normalize(w->post);
    for(unsigned i=0;i<FF;i++)
        hidden[i]=bf(times32(silu32(project_n(u,w->left[i],WIDTH)),project_n(u,w->up[i],WIDTH)));
    for(unsigned i=0;i<WIDTH;i++) x[i]=plus32(x[i],project_n(hidden,w->down[i],FF));
}

static void block(volatile F *t,volatile F *kill,const uint8_t *pay,F len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  F bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    uint8_t h[32],seal[32];
    const Config *c=(const Config *)pay;
    unsigned err=1,done=0;
    loan=t;
    hash(pay,len,h);
    if(len==sizeof(Config)+sizeof(Weights)+sizeof(backing) && v11_sha_eq(h,tag)
       && c->magic==188 && c->version==1 && c->n==WIDTH && c->count<=8
       && c->count>=2 && c->fault<=2) {
        const Weights *w=(const Weights *)(c+1);
        const F *pad=(const F *)(w+1);
        for(unsigned i=0;i<BANK;i++) { t[i]^=pad[i]; backing[i]=t[i]; }
        tapehash(t,seal);
        v11_serial_putc('B'); send(initrd,32); send(before,32); send(seal,32);
        err=0;
        while(done<c->count) {
            if(!receive(x,sizeof(x))) { err=4; break; }
            for(unsigned i=0;i<WIDTH;i++) if(!admissible(x[i])) err=6;
            if(err) break;
            if(done==1 && c->fault) {
                for(unsigned i=0;i<BANK;i++) {
                    if(c->fault==1) gdn_write_cell(i,0);
                    else t[i]^=SIGN;
                }
            }
            tapehash(t,h); send(h,32);
            layer(w,done);
            if(numeric_error) { err=7; break; }
            tapehash(t,h); send(h,32); send(x,sizeof(x));
            hash(x,sizeof(x),h); send(h,32);
            done++;
        }
        for(unsigned i=0;i<BANK;i++) t[i]=backing[i];
        tapehash(t,h); send(h,32);
        if(!v11_sha_eq(seal,h)) err=10;
        for(unsigned i=0;i<BANK;i++) t[i]^=pad[i];
        erase(backing,sizeof(backing));
    }
    tapehash(t,h);
    if(!v11_sha_eq(h,before)) err=10;
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":188,\"before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"done\":"); v11_serial_put_u32(done);
    v11_serial_puts(",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if(!err) v11_leaf_complete();
    v11_emit_json_end();
}
void block_register(void) {
    static const HoloModuleDesc desc={188,"NEO_BLOCK",0,BANK-1,BANK,0,0,
                                     HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,block};
    (void)v11_register_payload_module(&desc,188);
}
