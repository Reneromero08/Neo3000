/* Single-sequence Qwen3.5 BF16, native CatCAS F16 flash-attention cache.
 * This specialization accepts exactly positions 0 and 1. */
#include "model.h"
enum { HEAD=256, GROUP=512 };
typedef struct {
    F pre[WIDTH];
    B down[WIDTH][FF], left[FF][WIDTH], up[FF][WIDTH];
    F post[WIDTH], kn[HEAD];
    B k[GROUP][WIDTH], out[WIDTH][V];
    F qn[HEAD];
    B q[2*V][WIDTH], v[GROUP][WIDTH];
} Attention;
_Static_assert(sizeof(Attention)==36710400,"attention layout");
static B values[6][GROUP], now_v[GROUP], now_k[GROUP], query[HEAD];
static F qvec[HEAD];

static B half(F x0) {
    F sign=(x0>>16)&32768;
    int e=exp32(x0)-127;
    if(e < -25) return sign;
    if(e>15) return invalid();
    unsigned d=e < -14 ? -1-e : 13;
    F s=sig32(x0), mid=1U<<(d-1), low=s&((mid<<1)-1);
    F n=(s>>d)+(low>mid || (low==mid && ((s>>d)&1)));
    if(e>=-14) n+=(e+14)<<10;
    return n>=31744 ? invalid() : (B)(sign|n);
}
static F single(B b) {
    unsigned e=(b>>10)&31,sign=(b&32768U)<<16;
    if(!e) return pack32(sign,b&1023,-24,0);
    return sign|((e+112)<<23)|((b&1023U)<<13);
}
static void rotate(B *dest,const F *weights,unsigned pos) {
    F scale=norm(qvec,HEAD,1);
    for(unsigned j=0;j<HEAD;j++)
        qvec[j]=times32(times32(qvec[j],scale),weights[j]);
    if(pos) {
        for(unsigned j=0;j<32;j++) {
            F a=qvec[j], b=qvec[j+32], c=phase[2*j], s=phase[2*j+1];
            qvec[j]=plus32(times32(a,c),times32(b,s)^SIGN);
            qvec[j+32]=plus32(times32(a,s),times32(b,c));
        }
    }
    for(unsigned j=0;j<HEAD;j++) dest[j]=half(qvec[j]);
}
static F score(unsigned layer_id,unsigned start,unsigned previous) {
    F lanes[32]={0};
    for(unsigned j=0;j<HEAD;j++) {
        unsigned k=start+j;
        B key=previous ? (B)(gdn_read_cell(KEY+layer_id*256+k/2)>>(16*(k&1))) : now_k[k];
        lanes[j%32]=plus32(lanes[j%32],times32(single(query[j]),single(key)));
    }
    for(unsigned n=16;n>=4;n/=2)
        for(unsigned j=0;j<n;j++) lanes[j]=plus32(lanes[j],lanes[j+n]);
    F sum=plus32(plus32(lanes[0],lanes[1]),plus32(lanes[2],lanes[3]));
    return times32(sum,0x3d800000U);
}
static void attention(const Attention *w,unsigned id,unsigned pos) {
    normalize(w->pre);
    for(unsigned h=0;h<2;h++) {
        unsigned k=h*HEAD;
        for(unsigned j=0;j<HEAD;j++) {
            qvec[j]=project_n(u,w->k[k+j],WIDTH);
            now_v[k+j]=half(project_n(u,w->v[k+j],WIDTH));
        }
        rotate(now_k+k,w->kn,pos);
    }
    if(!pos) {
        for(unsigned j=0;j<GROUP;j++) values[id][j]=now_v[j];
        for(unsigned j=0;j<GROUP;j+=2)
            gdn_write_cell(KEY+id*256+j/2,now_k[j]|((F)now_k[j+1]<<16));
    }
    for(unsigned h=0;h<8;h++) {
        unsigned base=(h/4)*HEAD, offset=h*2*HEAD;
        for(unsigned j=0;j<HEAD;j++) qvec[j]=project_n(u,w->q[offset+j],WIDTH);
        rotate(query,w->qn,pos);
        F past=0, present=ONE, inv=ONE;
        if(pos) {
            F change=plus32(score(id,base,0),score(id,base,1)^SIGN);
            past=(change&SIGN)?ONE:exponential(change^SIGN);
            present=(change&SIGN)?exponential(change):ONE;
            inv=quotient32(ONE,plus32(past,present));
        }
        for(unsigned j=0;j<HEAD;j++) {
            unsigned k=base+j;
            F old=single(half(times32(single(values[id][k]),past)));
            F acc=single(half(plus32(old,times32(single(now_v[k]),present))));
            F gate=project_n(u,w->q[offset+HEAD+j],WIDTH);
            F sigmoid=quotient32(ONE,plus32(ONE,exponential(gate^SIGN)));
            z[h*HEAD+j]=bf(times32(times32(acc,inv),sigmoid));
        }
    }
    for(unsigned j=0;j<WIDTH;j++) x[j]=plus32(x[j],project_n(z,w->out[j],V));
    finish(w->post,w->down,w->left,w->up);
}
