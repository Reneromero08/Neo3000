/* Finite, normal-or-zero binary32 operations for the freestanding i386 guest.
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
static inline int exp32(uint32_t a) { return (int)((a>>23)&255); }
static inline uint32_t sig32(uint32_t a) { return (a&0x7fffffU)|HIDDEN; }
static inline uint32_t invalid(void) { numeric_error=1; return 0; }
static inline int admissible(uint32_t a) {
    return !(a&~SIGN) || (exp32(a)>0 && exp32(a)<255);
}

/* Encode n * 2^power. The optional nonzero tail is below the low bit. */
static uint32_t pack32(uint32_t sign,uint64_t n,int power,int tail) {
    if (!n) return sign;
    int top=63-__builtin_clzll(n);
    int exp=power+top+127;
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
    /* Exact 26 fractional bits and a remainder, with no compiler 64-bit divider. */
    for (unsigned k=0;k<27;k++) {
        q=(q<<1)|(x>=y);
        if (x>=y) x-=y;
        x<<=1;
    }
    return pack32((a^b)&SIGN,q,exp32(a)-exp32(b)-26,x!=0);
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

/* Exact signed BF16 products. Three bins with exponent bases -96, -64,
 * -32. Each shifted term has <47 bits, so 1024 terms use <57 bits/bin.
 * Floor carries are arithmetic right shifts on the audited i386 target. */
static uint32_t project32(const uint16_t *x,const uint16_t *w) {
    int64_t sums[3]={0,0,0};
    for (unsigned i=0;i<1024;i++) {
        uint32_t a=x[i],b=w[i],ea=(a>>7)&255,eb=(b>>7)&255;
        if (ea==255 || eb==255 || (!ea && (a&127)) || (!eb && (b&127))) return invalid();
        if (!ea || !eb) continue;
        unsigned shift=ea+eb-268U+96U;
        if (shift>=96) return invalid();
        uint32_t product=(128+(a&127))*(128+(b&127));
        int64_t term=(int64_t)product<<(shift&31);
        sums[shift>>5]+=((a^b)&32768) ? -term : term;
    }
    int64_t m=sums[1]+(sums[0]>>32);
    int64_t h=sums[2]+(m>>32);
    uint32_t sign=h<0 ? SIGN : 0;
    if (sign) {
        sums[0]=-sums[0];
        m=-sums[1]+(sums[0]>>32);
        h=-sums[2]+(m>>32);
    }
    uint32_t lo=(uint32_t)sums[0],mid=(uint32_t)m;
    if (!h) return pack32(sign,((uint64_t)mid<<32)|lo,-96,0);
    if ((uint64_t)h>>32) return pack32(sign,(uint64_t)h,-32,lo||mid);
    return pack32(sign,((uint64_t)h<<32)|mid,-64,lo!=0);
}
#endif
