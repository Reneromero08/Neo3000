/* OP189 full-depth kernel. Derived from the frozen OP188 layer. Each
 * recurrent layer has a private spill area. One GDN tile, every pass-zero
 * attention key and the complete feedback vector stay in the V16 loan. */
#include "../block/math32.h"
#include "rotary.h"
enum { WIDTH=1024, V=2048, FF=3584, H=128, BANK=1024, KEY=1024, FEED=2560, USED=3584 };
typedef struct {
    F pre[WIDTH], a[16], conv[3*V][4], bias[16];
    B alpha[16][WIDTH], beta[16][WIDTH], qkv[3*V][WIDTH], gate[V][WIDTH];
    F gn[H];
    B out[WIDTH][V], down[WIDTH][FF], left[FF][WIDTH], up[FF][WIDTH];
    F post[WIDTH];
} Weights;
_Static_assert(sizeof(Weights)==43164288 && USED<=4000,"Qwen layout");
static F backing[USED], parked[17][BANK];
static F store[18][255][BANK], histories[18][3*V][3];
static F (*spill)[BANK], (*gdn_history)[3];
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
    for(unsigned i=0;i<256;i++) {
        unsigned tile=(pos&1)?255-i:i;
        if(i) exchange((pos&1)?tile:tile-1);
        for(unsigned r=0;r<8;r++) {
            unsigned h=r+8*(tile&1), b=r*H, v=h*H+tile/2;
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
static void finish(const F *post,const B down[WIDTH][FF],const B left[FF][WIDTH],const B up[FF][WIDTH]) {
    normalize(post);
    for(unsigned i=0;i<FF;i++)
        hidden[i]=bf(times32(silu32(project_n(u,left[i],WIDTH)),project_n(u,up[i],WIDTH)));
    for(unsigned i=0;i<WIDTH;i++) x[i]=plus32(x[i],project_n(hidden,down[i],FF));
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
    finish(w->post,w->down,w->left,w->up);
}
