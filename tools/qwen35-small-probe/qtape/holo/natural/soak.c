/* Post-opening, host-only endurance and intervention. Call the exact guest
 * primitives. A full reference tape and a clean table belong to this tester. */
#define main uart_test_main
#include "host.c"
#undef main

static uint32_t random_word(void) {
    static uint32_t x=0x9d765d31U;
    x^=x<<13;
    x^=x>>17;
    x^=x<<5;
    return x;
}
static void check_all(uint32_t *t,Cell *table) {
    for(unsigned i=0;i<MAX;i++) {
        Cell got;
        read_cell(t,i,&got);
        assert(!memcmp(&got,&table[i],sizeof(got)));
    }
}
int main(void) {
    uint32_t data[4098],original[4098],*t=&data[1];
    Cell expected[MAX]={0},observed;
    for(unsigned i=0;i<4098;i++) data[i]=random_word();
    memcpy(original,data,sizeof(data));
    /* Input consists only of 32 independently generated synthetic keys. */
    assert(fread(state.keys,sizeof(Key),MAX,stdin)==MAX);
    assert(getchar()==EOF);
    assert(enroll(MAX));
    for(unsigned i=0;i<MAX;i++) project(t,i,&state.anchor[i]);
    unsigned rounds=0;
    for(unsigned i=0;i<1000000U;i++) {
        /* Leave the first binding untouched after the initial write. */
        unsigned slot=(i<MAX)?i:1U+random_word()%(MAX-1U);
        assert(closest(&state.keys[slot],MAX,1)==slot);
        Cell value;
        for(unsigned j=0;j<D;j++) value.x[j]=random_word();
        expected[slot]=value;
        write_cell(t,slot,&value);
        unsigned q=random_word()%MAX;
        read_cell(t,q,&observed);
        assert(!memcmp(&observed,&expected[q],sizeof(Cell)));
        if(i%1024==0) {
            check_all(t,expected);
            rounds++;
        }
    }
    check_all(t,expected);
    assert(memcmp(data,original,sizeof(data)));
    uint8_t before[32],after[32];
    tapehash(t,before);
    swap_pairs(t,MAX);
    for(unsigned i=0;i<MAX;i++) {
        read_cell(t,i,&observed);
        assert(!memcmp(&observed,&expected[i^1],sizeof(Cell)));
    }
    swap_pairs(t,MAX);
    tapehash(t,after);
    assert(!memcmp(before,after,32));
    /* Negative control. A value change made before committing to the tape can
     * leave the lender's bytes perfect. Always check value correctness as well. */
    Cell diff={{1}};
    spread(t,0,&diff);
    read_cell(t,0,&observed);
    assert((observed.x[0]^expected[0].x[0])==1);
    assert(undo(t,MAX));
    assert(!memcmp(data,original,sizeof(data)));
    printf("host only: 1000000 writes, 1000000 immediate reads, %u full sweeps, "
           "cold address intact, all 16384 bytes and guards restored, negative control detected\n",
           rounds+1);
    return 0;
}
