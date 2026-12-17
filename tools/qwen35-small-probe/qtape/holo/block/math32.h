/* Guest arithmetic. word_n.h is a width-generalized build of guarded/word.h. */
#include "word_n.h"
typedef uint32_t F;
typedef uint16_t B;
typedef uint64_t U;
#define EPS 0x358637bdU
static B bf(F x) {
    if(!admissible(x)) return invalid();
    return (B)((x+0x7fffU+((x>>16)&1U))>>16);
}
/* Nonzero finite magnitude = normalized significand * 2^(e-23).
 * Renormalize a subnormal without changing its numerical value. */
static F normalized_sig(F a,int *e) {
    F m=sig32(a);
    *e=exp32(a)-127;
    if(!m) return invalid();
    while(m<HIDDEN) { m<<=1; --*e; }
    return m;
}
static F root(F a) {
    if(!a) return 0;
    if((a&SIGN)||!admissible(a)) return invalid();
    int e;
    F significand=normalized_sig(a,&e);
    U m=(U)significand<<(23+(e&1));
    F r=0;
    for(F k=HIDDEN;k;k>>=1) if((U)(r+k)*(r+k)<=m) r+=k;
    return pack32(0,r+(m-(U)r*r>r),(e-(e&1))/2-23,0);
}
/* Round each square first. Sum positive terms at binary64 precision. */
static F norm(const F *x,unsigned n,int rms) {
    U a=0;
    int p=0;
    for(unsigned i=0;i<n;i++) {
        F z=times32(x[i],x[i]);
        if(!z) continue;
        int e;
        U b=(U)normalized_sig(z,&e)<<29;
        if(!a) { a=b; p=e; continue; }
        if(e>p) { U t=b; b=a; a=t; int j=p; p=e; e=j; }
        unsigned d=p-e;
        if(d>53) continue;
        U s=a+(b>>d), lost=b&(((U)1<<d)-1);
        if(s>>53) { lost|=(s&1)<<d; s>>=1; d++; p++; }
        U h=((U)1<<d)>>1;
        a=s+(d && (lost>h || (lost==h && (s&1))));
        if(a>>53) { a>>=1; p++; }
    }
    F v=pack32(0,a,p-52-(rms?__builtin_ctz(n):0),0);
    F r=root(rms?plus32(v,EPS):v);
    return quotient32(ONE,r<EPS?EPS:r);
}

/* Positive Q46 multiplication for arguments below four. */
#define Q ((U)1<<46)
#define LN2 48775896626292ULL
static U mulq(U a,U b) {
    F x=a>>24,y=b>>24,u=a&0xffffff,v=b&0xffffff;
    U cross=(U)x*v+(U)y*u+(((U)u*v)>>24);
    return ((U)x*y<<2)+(cross>>22);
}
static U small_div(U a,unsigned d) {
    U q=0;
    for(int i=47;i>=0;i--) {
        U z=(U)d<<i;
        if(a>=z) { a-=z; q|=(U)1<<i; }
    }
    return q;
}
static F exponential(F x) {
    if((x&~SIGN)>0x42ae0000U) return invalid();
    int s=exp32(x)-104;
    if(s < 0) return ONE;
    int64_t z=(U)sig32(x)<<s;
    if(x&SIGN) z=-z;
    int n=0;
    while(z<0) { z+=(int64_t)LN2; n--; }
    while(z>=(int64_t)LN2) { z-=(int64_t)LN2; n++; }
    U a=Q;
    for(unsigned j=16;j;j--) a=Q+small_div(mulq(a,z),j);
    return pack32(0,a,n-46,0);
}
static F softplus(F x) {
    if(!(x&SIGN) && x>0x41a00000U) return x;
    F a=plus32(ONE,exponential(x));
    U m=(U)sig32(a)<<23, fraction=0;
    for(U bit=Q>>1;bit;bit>>=1) {
        m=mulq(m,m);
        if(m>=2*Q) { m>>=1; fraction|=bit; }
    }
    return pack32(0,(exp32(a)-127)*LN2+mulq(fraction,LN2),-46,0);
}
