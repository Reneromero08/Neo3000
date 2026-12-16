/* Local synthetic test of the exact leaf. Stdio substitutes for guest UART.
 * SHA comes from OpenSSL. Only this observer keeps a pristine full memory copy. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <openssl/sha.h>
#include "stream.c"

static unsigned commits;
void v11_serial_puts(const char *s) { fputs(s,stdout); }
void v11_serial_putc(char c) { putchar((unsigned char)c); }
void v11_serial_put_u32(uint32_t n) { printf("%u",n); }
void v11_serial_put_sha(const uint8_t h[32]) {
    for(unsigned i=0;i<32;i++) printf("%02x",h[i]);
}
void v11_sha256_bytes(const uint8_t *p,uint32_t n,uint8_t h[32]) { assert(SHA256(p,n,h)); }
int v11_sha_eq(const uint8_t a[32],const uint8_t b[32]) { return !memcmp(a,b,32); }
uint8_t v11_inb(uint16_t port) {
    if(port==0x3fd) return 1;
    assert(port==0x3f8);
    int b=getchar();
    assert(b!=EOF);
    return (uint8_t)b;
}
void v11_emit_json_begin(void) { puts("QEMU_JSON_BEGIN"); }
void v11_emit_json_end(void) { puts("\nQEMU_JSON_END"); }
void v11_leaf_complete(void) { commits++; }
void ne15_register(void) {}
int v11_register_payload_module(const HoloModuleDesc *desc,uint32_t logical) {
    return logical==desc->opcode;
}

int main(void) {
    uint32_t data[4098],copy[4098];
    Config cfg;
    uint8_t h[32],tag0[32],initrd[32];
    data[0]=0x21fe9743U;
    data[4097]=0xbca90531U;
    assert(fread(data+1,4,4096,stdin)==4096);
    assert(fread(&cfg,sizeof(cfg),1,stdin)==1);
    assert(fread(initrd,1,32,stdin)==32);
    memcpy(copy,data,sizeof(copy));
    hash(data+1,16384,h);
    hash(&cfg,sizeof(cfg),tag0);
    op(data+1,NULL,(const uint8_t *)&cfg,sizeof(cfg),h,initrd,tag0,0,NULL);
    assert(!memcmp(copy,data,sizeof(copy)));
    assert(!memcmp(block,(uint8_t[sizeof(block)]){0},sizeof(block)));
    assert(!memcmp(response,(uint8_t[sizeof(response)]){0},sizeof(response)));
    assert(!memcmp(original,(uint8_t[sizeof(original)]){0},sizeof(original)));
    assert(!memcmp(&request,(uint8_t[sizeof(request)]){0},sizeof(request)));
    assert(commits<=1);
    return commits==1 ? 0 : 3;
}
