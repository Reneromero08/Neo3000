/* One public calibration position, never blind data. No hidden-vector output. */
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/utsname.h>
#include <string.h>
#include <unistd.h>
#include "word_n.h"

static unsigned block;
static uint32_t traced_silu(uint32_t a) {
    if ((a&~SIGN)>0x42ae0000U) {
        float f;
        memcpy(&f,&a,4);
        printf("block %u silu input %.9g bits %08x\n",block,f,a);
    }
    return silu32(a);
}
#define silu32(a) traced_silu(a)
#define invalid() (fprintf(stderr,"invalid at %s:%d\n",__func__,__LINE__),invalid())
#include "../loop/loop.h"
static F tape[USED];
static void bank_seal(unsigned i) { (void)i; }
static void witness(unsigned step) {
    if(step==24) exit(0);
    block=step+1;
}
int main(void) {
    struct utsname name;
    if(uname(&name)||strcmp(name.nodename,"catcas")||getuid()!=1000) return 1;
    FILE *f=fopen("models/Qwen3.5-0.8B-BF16.gguf","rb");
    if(!f) return 2;
    const uint8_t *model=mmap(NULL,1516744736,PROT_READ,MAP_PRIVATE,fileno(f),0);
    if(model==MAP_FAILED) return 3;
    F input[WIDTH];
    if(fread(input,sizeof(input),1,stdin)!=1) return 4;
    loan=tape;
    unsigned err=infer(model+10961696+508559360,input,0);
    printf("numeric fault %u\n",err);
    return err==0;
}
