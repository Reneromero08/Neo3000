/* Independent hardware FP32 squares, FP64 sum and rounded square root.
 * Never touches a checkpoint or evaluates the network. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../block/math32.h"
#ifdef NDEBUG
#error "Verification requires assertions"
#endif

static F bits(float x){ F v; memcpy(&v,&x,4); return v; }
static float value(F x){ float v; memcpy(&v,&x,4); return v; }

static void sums(F small, F large) {
    F a[4]={small,large,small,small};
    double total=0;
    for(unsigned i=0;i<4;i++) {
        volatile float z=value(a[i])*value(a[i]);
        total+=z;
    }
    for(unsigned rms=0;rms<2;rms++) {
        float v=rms?(float)(total/4)+value(EPS):(float)total;
        float r=1.0f/fmaxf(sqrtf(v),value(EPS));
        assert(norm(a,4,rms)==bits(r));
        assert(!numeric_error);
    }
}

static void wide(unsigned n) {
    F a[1024],s=190;
    for(unsigned row=0;row<512;row++) {
        double total=0;
        for(unsigned j=0;j<n;j++) {
            s=s*1664525U+1013904223U;
            F exponent=(row&1)?(52+(s>>27)):(118+(s>>30));
            a[j]=(exponent<<23)|(s&0x7fffffU);
            volatile float z=value(a[j])*value(a[j]);
            total+=z;
        }
        for(unsigned rms=0;rms<2;rms++) {
            float v=rms?(float)(total/n)+value(EPS):(float)total;
            float r=1.0f/fmaxf(sqrtf(v),value(EPS));
            assert(norm(a,n,rms)==bits(r));
            assert(!numeric_error);
        }
    }
}

int main(void) {
    for(F i=1;i<HIDDEN;i++) {
        assert(root(i)==bits(sqrtf(value(i))));
        assert(!numeric_error);
    }
    F rng=190;
    for(unsigned i=0;i<100000;i++) {
        rng=rng*1664525U+1013904223U;
        F small=((53+i%11)<<23)|(rng&0x7fffffU);
        sums(small,small);
        sums(small,0x3f000000U|(rng&0x7fffffU));
    }
    sums(0,0);
    sums(0x20000000U,0x20000000U);
    wide(128);
    wide(1024);
    for(F i=HIDDEN;i<2*HIDDEN;i++) {
        for(F e=127;e<=128;e++) {
            F x=((e-1)<<23)+i;
            assert(root(x)==bits(sqrtf(value(x))));
        }
    }
    assert(!numeric_error);
    assert(!root(0x7f800000U) && numeric_error);
    puts("8388607 subnormal and 16777216 normal roots, 402052 norms, invalid input rejection");
}
