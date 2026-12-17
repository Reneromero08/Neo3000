/* Independent hardware FP32 squares, FP64 sum and rounded square root.
 * Never touches a checkpoint or evaluates the network. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../block/math32.h"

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
    assert(!numeric_error);
    assert(!root(0x7f800000U) && numeric_error);
    puts("8388607 subnormal roots, 400004 norm comparisons, invalid input rejection");
}
