/* Host check of the guest's conversion routines and two-pass storage
 * addressing. No checkpoint or model is loaded. Compile without NDEBUG. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "loop.h"
static void witness(unsigned step) { (void)step; }
static void bank_seal(unsigned index) { (void)index; }

static void conversions(void) {
    for(unsigned i=0;i<65536;i++) {
        if(((i>>10)&31)==31) continue;
        F v=single(i);
        assert(half(v)==i);
        _Float16 f;
        memcpy(&f,&i,2);
        float expected=f;
        assert(!memcmp(&v,&expected,4));
    }
    F state=189;
    for(unsigned i=0;i<1000000;i++) {
        state=state*1664525u+1013904223u;
        if((state&~SIGN)>=0x477fe000U) continue;
        float x0;
        memcpy(&x0,&state,4);
        _Float16 y0=(_Float16)x0;
        B h=half(state);
        assert(!memcmp(&h,&y0,2));
    }
    assert(!numeric_error);
}

static void tiles(void) {
    /* Seed every row distinctly. A second pass must retrieve the identical
     * tag for each (layer, tile), including the last tile on the loan. */
    static F dirty[4096];
    loan=dirty;
    for(unsigned i=0;i<USED;i++) backing[i]=dirty[i]=0x8234133U*i+17;
    for(unsigned turn=0;turn<36;turn++) {
        if(turn) {
            F *slot=parked[(turn-1)%17];
            for(unsigned j=0;j<BANK;j++) {
                F old=gdn_read_cell(j);
                gdn_write_cell(j,slot[j]);
                slot[j]=old;
            }
        }
        spill=store[turn%18];
        for(unsigned i=0;i<256;i++) {
            unsigned tile=turn>=18?255-i:i;
            if(i) exchange(turn>=18?tile:tile-1);
            for(unsigned j=0;j<BANK;j++) {
                F tag=((turn%18)*256+tile)*BANK+j+1;
                assert(gdn_read_cell(j)==(turn>=18?tag:0));
                gdn_write_cell(j,turn>=18?0:tag);
            }
        }
    }
    assert(!memcmp(dirty,backing,sizeof(backing)));
}

int main(void) {
    (void)infer;
    conversions();
    tiles();
    puts("FP16 and recurrent addressing checks passed");
}
