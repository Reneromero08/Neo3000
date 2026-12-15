// Host-only exercise of the guest splitter and borrowed rank selector.
// No model, guest I/O, remote service or generated token fixtures.
#include <assert.h>
#include <openssl/sha.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include "classes.h"
#include "../decode/bins.h"

enum { VOCAB=248320, TAPE_CELLS=4096 };
static volatile uint32_t ram[TAPE_CELLS];
static uint8_t owner[32];
static jmp_buf trap;
static void check(int ok, unsigned code) { if (!ok) longjmp(trap,code); }
static int sha_eq(const uint8_t *a, const uint8_t *b) { return !memcmp(a,b,32); }
static uint32_t rd_u32(const uint8_t *s) { uint32_t x; memcpy(&x,s,4); return x; }
static void sha256_bytes(const uint8_t *s, unsigned n, uint8_t *h) { SHA256(s,n,h); }
static void hash_range(unsigned from, unsigned words, uint8_t *out) {
    SHA256((const uint8_t *)(ram+from),words*4,out);
}
#include "tokenizer.h"

static void invalid(const char *s) {
    int code=setjmp(trap);
    if (!code) {
        ordinary((const uint8_t *)s,strlen(s),ids_on);
        assert(0);
    }
    assert(code==94);
}

int main(void) {
    if (setjmp(trap)) return 1;
    for (unsigned i=0; i<256; ++i) byte_id[i]=i;
    // Lowest rank, leftmost overlap, pair exposed by a merge, then a
    // formerly eligible right pair rendered stale by the lower rank.
    *pair_slot('a','a')=(rule){'a','a',256,1};
    *pair_slot(256,'b')=(rule){256,'b',257,2};
    *pair_slot('a','b')=(rule){'a','b',258,3};
    *pair_slot('1','2')=(rule){'1','2',259,4};
    *pair_slot('A','B')=(rule){'A','B',260,5};
    static uint8_t bytes[TEXT_CAP];
    static uint32_t orig[TAPE_CELLS];
    for (unsigned seed=0; seed<3; ++seed) {
        for (unsigned i=0; i<TAPE_CELLS; ++i)
            orig[i]=ram[i]=seed==0 ? 0 : seed==1 ? UINT32_MAX : 0x8125c3U*i;
        hash_range(0,TAPE_CELLS,owner);
        baseline(ram,base[0]);
        touched=0;
        enable_bpe=1;
        assert(bpe_word((const uint8_t *)"aaa",3,ids_on)==2);
        assert(ids_on[0]==256 && ids_on[1]=='a' && touched);
        assert(bpe_word((const uint8_t *)"aab",3,ids_on)==1 && ids_on[0]==257);
        assert(ordinary((const uint8_t *)"12AB",4,ids_on)==3);
        assert(ids_on[0]=='1' && ids_on[1]=='2' && ids_on[2]==260);
        for (unsigned j=511; j<=513; ++j) {
            memset(bytes,'x',sizeof bytes);
            memcpy(bytes+j,"aab",3);
            assert(bpe_word(bytes,sizeof bytes,ids_on)==TEXT_CAP-2 && ids_on[j]==257);
        }
        enable_bpe=0;
        assert(bpe_word(bytes,sizeof bytes,ids_off)==TEXT_CAP);
        for (unsigned i=0; i<TEXT_CAP; ++i) assert(ids_off[i]==bytes[i]);
        for (unsigned i=0; i<TAPE_CELLS; ++i) assert(orig[i]==ram[i]);
    }
    invalid("\x80");
    invalid("\xc0\xaf");
    invalid("\xed\xa0\x80");
    invalid("\xf5\x80\x80\x80");
    invalid("\xe2\x82");
    invalid("\xf0\x80\x80\xaf");
    puts("rank, tie, stale, split, disabled, three owners and six UTF-8 refusals passed");
}
