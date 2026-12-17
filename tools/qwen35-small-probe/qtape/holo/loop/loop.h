#include "attention.h"
enum { MODEL_BYTES=997223680, STEPS=50 };
static const F offsets[24]={
    0,43164288,498609792,707977344,744687744,787852032,831016320,874180608,
    910891008,954055296,86328576,129492864,166203264,209367552,252531840,
    295696128,332406528,375570816,418735104,461899392,541774080,584938368,
    628102656,671266944
};
static void witness(unsigned step);
static void bank_seal(unsigned index);

/* Each layer receives its previous tile after 17 intervening exchanges.
 * The other 255 tiles per layer have private backing. No I/O in the loop. */
static unsigned infer(const uint8_t *model,const F *seed,unsigned fault) {
    for(unsigned j=0;j<WIDTH;j++) x[j]=seed[j];
    unsigned turn=0;
    for(unsigned pos=0;pos<2;pos++) {
        if(pos) {
            bank_seal(0);
            if(fault==1) for(unsigned j=0;j<BANK;j++) gdn_write_cell(j,0);
            if(fault==2) for(unsigned j=KEY;j<FEED;j++) gdn_write_cell(j,0);
            if(fault==3) for(unsigned j=FEED;j<USED;j++) loan[j]^=SIGN;
            bank_seal(1);
            for(unsigned j=0;j<WIDTH;j++) x[j]=gdn_read_cell(FEED+j);
        }
        for(unsigned il=0;il<24;il++) {
            const void *p=model+offsets[il];
            if((il&3)==3) attention(p,il/4,pos);
            else {
                if(turn) {
                    F *slot=parked[(turn-1)%17];
                    for(unsigned j=0;j<BANK;j++) {
                        F old=gdn_read_cell(j);
                        gdn_write_cell(j,slot[j]);
                        slot[j]=old;
                    }
                }
                spill=store[turn%18];
                gdn_history=histories[turn%18];
                layer(p,pos);
                turn++;
            }
            if(numeric_error) return 1+25*pos+il;
            witness(pos*25+il);
        }
        const F *last=(const F *)(model+MODEL_BYTES-WIDTH*4);
        F scale=norm(x,WIDTH,1);
        for(unsigned j=0;j<WIDTH;j++) x[j]=times32(times32(x[j],scale),last[j]);
        witness(pos*25+24);
        if(!pos) {
            for(unsigned j=0;j<WIDTH;j++) {
                gdn_write_cell(FEED+j,times32(x[j],0x3b800000U));
                x[j]=0;
            }
        }
        if(numeric_error) return 25*(pos+1);
    }
    bank_seal(2);
    return 0;
}
