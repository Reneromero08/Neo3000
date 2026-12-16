/* Same C implementation and UART transcript, guards around every host byte. */
#define NEO_HOST_CHECK
#define main previous_host_main
#include "../natural/host.c"
#undef main
#include "certified.c"

int main(void) {
    assert(!setvbuf(stdout,NULL,_IONBF,0));
    uint32_t data[4098],copy[4098];
    Config cfg;
    uint8_t h[32],tag[32],pin[32];
    data[0]=0x21fe9743U;
    data[4097]=0xbca90531U;
    assert(fread(data+1,4,4096,stdin)==4096);
    assert(fread(&cfg,sizeof(cfg),1,stdin)==1);
    assert(fread(pin,1,32,stdin)==32);
    memcpy(copy,data,sizeof(copy));
    hash(data+1,16384,h);
    hash(&cfg,sizeof(cfg),tag);
    op166(data+1,NULL,(const uint8_t *)&cfg,sizeof(cfg),h,pin,tag,0,NULL);
    assert(!memcmp(copy,data,sizeof(copy)));
    assert(!memcmp(&state,(uint8_t[sizeof(State)]){0},sizeof(State)));
    assert(!memcmp(&lease,(uint8_t[sizeof(Lease)]){0},sizeof(Lease)));
    assert(commits<=1 && getchar()==EOF);
    return commits==1 ? 0 : 3;
}
