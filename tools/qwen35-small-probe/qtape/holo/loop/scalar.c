/* Public bring-up only. Run the same integer model outside TCG on CatCAS.
 * Outputs are diagnostic. Qualification does not load this executable. */
#include <stdio.h>
#include <sys/mman.h>
#include <sys/utsname.h>
#include <string.h>
#include <unistd.h>
#include "loop.h"
static F tape[USED], rows[STEPS][WIDTH];
static void bank_seal(unsigned index) { (void)index; }
static void witness(unsigned step) { memcpy(rows[step],x,sizeof(x)); }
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
    if(err) fprintf(stderr,"scalar numeric fault at %u\n",err);
    return fwrite(rows,sizeof(rows),1,stdout)!=1 || err;
}
