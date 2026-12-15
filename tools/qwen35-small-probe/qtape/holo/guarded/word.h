/* Finite, gradual-underflow binary32 operations for the freestanding i386 guest.
 * Reject unsupported inputs and intermediates instead of saturating. Rounding
 * follows nearest/even at every operation, including GGML's non-FMA polynomial.
 * The exp polynomial and evaluation order follow ggml/src/ggml-cpu/vec.h,
 * ggml_v_expf (SSE2), distributed under this repository's MIT license. */
#ifndef NEO_WORD_H
#define NEO_WORD_H
#include <stdint.h>
#define SIGN 0x80000000U
#define ONE 0x3f800000U
#define HIDDEN 0x800000U

static unsigned numeric_error;
static inline int exp32(uint32_t a) {
    int e=(int)((a>>23)&255);
    return e ? e : 1;
}
static inline uint32_t sig32(uint32_t a) { return (a&0x7fffffU)|((a&0x7f800000U)?HIDDEN:0U); }
static inline uint32_t invalid(void) { numeric_error=1; return 0; }
static inline int admissible(uint32_t a) {
    return exp32(a)<255;
}

/* Encode n * 2^power. The optional nonzero tail is below the low bit. */
static uint32_t pack32(uint32_t sign,uint64_t n,int power,int tail) {
    if (!n) return sign;
    int top=63-__builtin_clzll(n);
    int exp=power+top+127;
    if (exp<1) {
        /* Units of 2^-149. Avoid a second rounding at the normal boundary. */
        int d=-149-power;
        if (d<=0) return sign|((uint32_t)n<<-d);
        if (d>64) return sign;
        uint64_t half=1ULL<<(d-1),lost=n&((half<<1)-1);
        uint32_t q=d==64 ? 0 : (uint32_t)(n>>d);
        return sign | (q+(lost>half || (lost==half && (tail || (q&1)))));
    }
    unsigned m;
    if (top>23) {
        unsigned d=(unsigned)(top-23);
        uint64_t h=1ULL<<(d-1),lost=n&((h<<1)-1);
        m=(unsigned)(n>>d);
        if (lost>h || (lost==h && (tail || (m&1)))) ++m;
        if (m==2*HIDDEN) { ++exp; m=HIDDEN; }
    } else {
        if (tail) return invalid();
        m=(uint32_t)n<<(23-top);
    }
    if (exp<1 || exp>254) return invalid();
    return sign | ((uint32_t)exp<<23) | (m-HIDDEN);
}

static uint32_t times32(uint32_t a,uint32_t b) {
    if (!admissible(a) || !admissible(b)) return invalid();
    uint32_t s=(a^b)&SIGN;
    if (!(a&~SIGN) || !(b&~SIGN)) return s;
    return pack32(s,(uint64_t)sig32(a)*sig32(b),exp32(a)+exp32(b)-300,0);
}

static uint32_t plus32(uint32_t a,uint32_t b) {
    if (!admissible(a) || !admissible(b)) return invalid();
    if ((a&~SIGN)<(b&~SIGN)) { uint32_t tmp=a; a=b; b=tmp; }
    if (!(a&~SIGN)) return a&b&SIGN;
    int d=exp32(a)-exp32(b);
    if (!(b&~SIGN) || d>26) return a;
    uint64_t n=(uint64_t)sig32(a)<<d;
    n=((a^b)&SIGN) ? n-sig32(b) : n+sig32(b);
    return n ? pack32(a&SIGN,n,exp32(b)-150,0) : 0;
}

static uint32_t quotient32(uint32_t a,uint32_t b) {
    if (!admissible(a) || !admissible(b) || !(b&~SIGN)) return invalid();
    if (!(a&~SIGN)) return (a^b)&SIGN;
    uint32_t x=sig32(a),y=sig32(b),q=0;
    int e=exp32(a)-exp32(b);
    while (x<HIDDEN) { x<<=1; --e; }
    while (y<HIDDEN) { y<<=1; ++e; }
    /* Exact 26 fractional bits and a remainder, with no compiler 64-bit divider. */
    for (unsigned k=0;k<27;k++) {
        q=(q<<1)|(x>=y);
        if (x>=y) x-=y;
        x<<=1;
    }
    return pack32((a^b)&SIGN,q,e-26,x!=0);
}

static uint32_t silu32(uint32_t a) {
    if (!admissible(a) || (a&~SIGN)>0x42ae0000U) return invalid(); /* |x| <= 87 */
    if (!(a&SIGN) && a>=0x41900000U) return a; /* x >= 18, 1 + exp(-x) rounds to 1 */
    uint32_t x=a^SIGN;
    uint32_t z=plus32(times32(x,0x3fb8aa3bU),0x4b400000U);
    uint32_t n=plus32(z,0xcb400000U);
    uint32_t b=plus32(plus32(x,times32(n,0xbf317200U)),times32(n,0xb5bfbe8eU));
    uint32_t k=(z<<23)+ONE,u=times32(b,b);
    uint32_t p=plus32(times32(0x3c072010U,b),0x3d2b9f17U);
    uint32_t q=plus32(times32(0x3e2aaf33U,b),0x3efffedbU);
    uint32_t j=plus32(times32(plus32(times32(p,u),q),u),times32(0x3f7ffff6U,b));
    return quotient32(a,plus32(ONE,plus32(times32(j,k),k)));
}

/* Match GGML's non-AVX scalar BF16 dot. Each product rounds to binary32,
 * addition is left-to-right binary64, final cast is nearest/even binary32.
 * A 53-bit magnitude and three guard bits suffice. For subtraction with a
 * discarded tail the magnitudes differ by >=2^4, so at most one bit of
 * left normalization follows the right shift with sticky bit. */
static uint32_t project32(const uint16_t *x,const uint16_t *w) {
    uint64_t acc=0;
    int power=0;
    uint32_t sign=0;
    for (unsigned i=0;i<1024;i++) {
        uint32_t a=x[i],b=w[i],ea=(a>>7)&255,eb=(b>>7)&255;
        if (ea==255 || eb==255) return invalid();
        unsigned prod=((ea?128:0)+(a&127))*((eb?128:0)+(b&127));
        if (!prod) continue;
        int e=(int)(ea?ea:1)+(int)(eb?eb:1)-268;
        if (e < -149) {
            unsigned d=(unsigned)(-149-e);
            if (d>16) continue;
            unsigned half=1U<<(d-1), lost=prod&((half<<1)-1);
            prod>>=d;
            prod+=lost>half || (lost==half && (prod&1));
            if (!prod) continue;
            e=-149;
        }
        unsigned top=31U-__builtin_clz(prod);
        e+=(int)top;
        if (e>127) return invalid();
        uint64_t term=(uint64_t)prod<<(52-top);
        uint32_t s=((a^b)&32768U)<<16;
        if (!acc) { acc=term; power=e; sign=s; continue; }
        if (e>power || (e==power && term>acc)) {
            uint64_t tmp=acc; acc=term; term=tmp;
            int p=power; power=e; e=p;
            uint32_t t=sign; sign=s; s=t;
        }
        unsigned d=(unsigned)(power-e);
        if (d>54) continue;
        term<<=3;
        uint64_t aligned=(term>>d)|((term&((1ULL<<d)-1))!=0);
        acc=sign==s ? (acc<<3)+aligned : (acc<<3)-aligned;
        if (!acc) { sign=0; continue; }
        if (acc>>56) {
            acc=(acc>>1)|(acc&1);
            ++power;
        } else if (!(acc>>55)) {
            unsigned left=__builtin_clzll(acc)-8;
            acc<<=left;
            power-=(int)left;
        }
        unsigned rem=(unsigned)acc&7U;
        acc>>=3;
        acc+=rem>4 || (rem==4 && (acc&1));
        if (acc>>53) { acc>>=1; ++power; }
    }
    return pack32(sign,acc,power-52,0);
}
#endif
