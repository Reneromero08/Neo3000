/* OP190. Two multiboot modules. A checked V16 packet and a weight image
 * with an unused zero prefix spanning the fixed physical tape addresses. */
#include "../natural/natural.c"
#include "../loop/attention.h"
typedef struct {
    F magic, fault, input[WIDTH], probes[2][WIDTH], heads[2][WIDTH+1];
    uint8_t outputs[2][16];
    F pad[USED];
    uint8_t sha[32];
} Request;
static const Request *request;
static F scores[2], choices[2];
static uint8_t consumed[16];
static unsigned choose(unsigned pos) {
    const F *w=request->heads[pos];
    F s=w[WIDTH];
    for(unsigned j=0;j<WIDTH;j++) s=plus32(s,times32(x[j],w[j]));
    scores[pos]=s;
    return !(s&SIGN) && (s&~SIGN)!=0;
}
#include "policy_loop.h"
enum { PREFIX=72<<20 };
static const uint8_t *weights;
static uint8_t trace[STEPS][32], seals[3][32];
static void witness(unsigned step) { hash(x,sizeof(x),trace[step]); }
static void bank_seal(unsigned index) { tapehash(loan,seals[index]); }
void loop_image(unsigned start,unsigned end) {
    if(start<32U*1024*1024 && end>start && end-start==PREFIX+MODEL_BYTES &&
       end<=1200U*1024*1024) weights=(const uint8_t *)(start+PREFIX);
}
_Static_assert(USED<=HOLO_V11_BUS_BASE && sizeof(Request)==34896,"loan and wire");
static void execute(volatile F *t,volatile F *kill,const uint8_t *pay,F len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  F bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Request *r=(const Request *)pay;
    uint8_t h[32],dirty[32],after[32],image[32];
    unsigned err=100;
    hash(pay,len,h);
    if(weights && len==sizeof(Request) && v11_sha_eq(h,tag) && r->magic==190 && r->fault<=2) {
        err=101;
        hash(weights,MODEL_BYTES,image);
        if(v11_sha_eq(image,r->sha)) {
            loan=t; request=r;
            for(unsigned j=0;j<USED;j++) { t[j]^=r->pad[j]; backing[j]=t[j]; }
            tapehash(t,dirty);
            err=infer(weights,r->input,r->fault);
            for(unsigned j=0;j<USED;j++) t[j]=backing[j];
            tapehash(t,after);
            if(!v11_sha_eq(after,dirty)) err=102;
            for(unsigned j=0;j<USED;j++) t[j]^=r->pad[j];
            erase(backing,sizeof(backing));
        }
    }
    tapehash(t,h);
    if(!v11_sha_eq(h,before)) err=103;
    if(!err) {
        v11_serial_putc('Q');
        send(initrd,32); send(image,32); send(dirty,32); send(after,32);
        send(seals,sizeof(seals)); send(trace,sizeof(trace)); send(x,sizeof(x));
        send(scores,8); send(choices,8); send(consumed,16);
    }
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":190,\"before\":\""); v11_serial_put_sha(before);
    v11_serial_puts("\",\"after\":\""); v11_serial_put_sha(h);
    v11_serial_puts("\",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if(!err) v11_leaf_complete();
    v11_emit_json_end();
}
void loop_register(void) {
    static const HoloModuleDesc desc={190,"NEO_REVISE",0,USED-1,USED,0,0,
                                     HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,execute};
    (void)v11_register_payload_module(&desc,190);
}
