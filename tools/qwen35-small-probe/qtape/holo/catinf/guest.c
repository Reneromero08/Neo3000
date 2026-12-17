/* OP195. Two multiboot modules: a checked V16 packet and the unchanged
 * OP189 weight image. The borrowed tape is used in place, with no pad and
 * no clean backing copy. */
#include "../natural/natural.c"
#include "loop.h"
enum { PREFIX=72<<20 };
static const uint8_t *weights;
static uint8_t trace[STEPS][32], seals[3][32];
static void witness(unsigned step) { hash(x,sizeof(x),trace[step]); }
static void bank_seal(unsigned index) { tapehash(loan,seals[index]); }
void catinf_image(unsigned start,unsigned end) {
    if(start<32U*1024*1024 && end>start && end-start==PREFIX+MODEL_BYTES &&
       end<=1200U*1024*1024) weights=(const uint8_t *)(start+PREFIX);
}
typedef struct { F magic, mode, input[WIDTH]; uint8_t sha[32]; } Request;
_Static_assert(USED<=HOLO_V11_BUS_BASE && sizeof(Request)==4136,"loan and wire");
static void execute(volatile F *t,volatile F *kill,const uint8_t *pay,F len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  F bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    const Request *r=(const Request *)pay;
    uint8_t h[32],entry[32],after[32],image[32];
    unsigned err=100;
    tapehash(t,entry);
    for(unsigned j=0;j<32;j++) after[j]=entry[j];
    hash(pay,len,h);
    if(weights && len==sizeof(Request) && v11_sha_eq(h,tag) &&
       r->magic==195 && r->mode<=3) {
        err=101;
        hash(weights,MODEL_BYTES,image);
        if(v11_sha_eq(image,r->sha)) {
            loan=t;
            cat_reset_state();
            cat_mode=r->mode;
            cat_target_pending=1;
            cat_layer=~0U;
            cat_pos=~0U;
            numeric_error=0;
            tapehash(t,entry);
            if(!v11_sha_eq(entry,before)) {
                err=103;
            } else {
                err=infer(weights,r->input,0);
                tapehash(t,after);
                if(!err) {
                    if(!v11_sha_eq(after,entry)) err=102;
                    else if(r->mode==2) err=104;
                }
            }
        }
    }
    if(!v11_sha_eq(after,before) && (err==0 || err==103)) err=103;
    if(!err) {
        v11_serial_putc('Q');
        send(initrd,32); send(image,32); send(entry,32); send(after,32);
        send(seals,sizeof(seals)); send(trace,sizeof(trace)); send(x,sizeof(x));
    }
    v11_emit_json_begin();
    v11_serial_puts("{\"opcode\":195,\"before\":\"");
    v11_serial_put_sha(entry);
    v11_serial_puts("\",\"after\":\"");
    v11_serial_put_sha(after);
    v11_serial_puts("\",\"error\":"); v11_serial_put_u32(err);
    v11_serial_puts("}");
    if(!err) v11_leaf_complete();
    v11_emit_json_end();
}
void catinf_register(void) {
    static const HoloModuleDesc desc={195,"NEO_CATINF",0,USED-1,USED,0,0,
                                     HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,execute};
    (void)v11_register_payload_module(&desc,195);
}
