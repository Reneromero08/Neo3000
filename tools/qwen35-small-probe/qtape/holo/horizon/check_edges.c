/* Borrower boundary tests with worst allowed Q24 pixels. No model or guest. */
#define main clock_main
#include "clock.c"
#undef main

int main(void) {
    static const int32_t m=(1<<24)-1;
    Tape gold={0x1234,{0},0x9876};
    for (int k=0;k<BYTES;k++) gold.p[k]=(uint16_t)(k*39217+29765);
    unsigned count=0;
    for (int s=-8;s<=8;s++) {
        Pair p;
        for (int k=0;k<16;k++) {
            p.x[k]=(k%2?m:-m);
            p.y[k]=-p.x[k];
        }
        int n=s>0?0:1;
        p.x[n]+=s;
        p.y[n]-=s;
        for (int i=0;i<16;i++) for (int j=0;j<16;j++) for (int f=0;f<2;f++) {
            Tape t=gold;
            Loan l;
            begin(&l,t.p);
            CHECK(install(&l,&p));
            compare(&l,&p);
            CHECK(update(&l,i,j,f));
            Pair expected=p;
            swap(expected.x+i,expected.x+j);
            swap(expected.y+i,expected.y+j);
            if (f) for (int k=0;k<16;k++) swap(expected.x+k,expected.y+k);
            compare(&l,&expected);
            CHECK(update(&l,i,j,f));
            compare(&l,&p);
            CHECK(answer(&l,0xaaaa,0x5555)>0);
            finish(&l);
            returned(&l,&t,&gold);
            /* A pre-install read is invalid. All-zero fields decode a biased
               total of -16 and produce -32 here, the wrong sign. */
            begin(&l,t.p);
            l.budget=0;
            CHECK(!install(&l,&p) && answer(&l,0xaaaa,0x5555)==-32);
            finish(&l);
            returned(&l,&t,&gold);
            count++;
        }
    }
    printf("%u boundary updates, inverses and write-disabled controls passed\n",count);
    return 0;
}
