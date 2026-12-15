/* One contiguous guest operation. Channels are independent until the activation
 * boundary. No host exchanges or serial output during the entire recurrence.
 * The tile's original 6 KiB is classical restoration storage. */
#include "holo_v11_abi.h"
#include "word.h"

#define CHANNELS 6144U
#define TILE 64U
#define STEPS 8U
#define PLANE (TILE*STEPS)
#define OP_CHAIN 161U
#define NWORDS (3U*PLANE)
enum { LIVE, WRITE_OFF, HISTORY_OFF, UNCHECKED, GUARDED, SILU_OFF, CONV_OFF, REFUSE };
typedef struct { uint32_t magic, version, steps, channels, mode, lane, width, pad; } Header;
static uint32_t clean[NWORDS];
static uint32_t terminal[STEPS][CHANNELS];
static uint8_t seals[3][CHANNELS/TILE][32];

static void digest(const void *p,unsigned size,uint8_t *out) {
    v11_sha256_bytes((const uint8_t *)p,size,out);
}
static uint32_t take(volatile uint32_t *t,unsigned i) { return t[i]^clean[i]; }
static void put(volatile uint32_t *t,unsigned i,uint32_t v) { t[i]^=v; }
static void str(const char *s) { v11_serial_puts(s); }
static void num(uint32_t v) { v11_serial_put_u32(v); }
static void hex(const uint8_t *b,unsigned n) {
    const char *digits="0123456789abcdef";
    for (unsigned i=0;i<n;i++) {
        v11_serial_putc(digits[b[i]>>4]); v11_serial_putc(digits[b[i]&15]);
    }
}

static void tile_hash(volatile uint32_t *t,unsigned start,unsigned count,uint8_t *out) {
    /* Temporarily decode for the digest only. No persistent copy of an operand. */
    for (unsigned i=start;i<start+count;i++) t[i]^=clean[i];
    digest((const void *)(t+start),count*4,out);
    for (unsigned i=start;i<start+count;i++) t[i]^=clean[i];
}

static unsigned evaluate(volatile uint32_t *t,const Header *h,unsigned *repaired) {
    const uint16_t *x=(const uint16_t *)(h+1);
    const uint16_t *weights=x+1024*h->steps;
    const uint32_t *kernel=(const uint32_t *)(weights+1024*h->channels);
    for (unsigned i=0;i<NWORDS;i++) clean[i]=t[i];
    numeric_error=0;
    for (unsigned base=0;base<h->channels;base+=TILE) {
        unsigned error=0;
        for (unsigned s=0;s<h->steps && !error;s++) {
            unsigned offset=s*TILE;
            for (unsigned i=0;i<TILE;i++) {
                uint32_t v=project32(x+1024*s,weights+(base+i)*1024);
                if (h->mode!=WRITE_OFF) put(t,offset+i,v);
            }
            uint8_t before[32],after[32];
            tile_hash(t,offset,TILE,before);
            int fault=!s && h->lane>=base && h->lane<base+TILE &&
                (h->mode==GUARDED || h->mode==UNCHECKED || h->mode==REFUSE);
            if (fault) t[h->lane-base]^=SIGN;
            if (h->mode!=UNCHECKED) {
                tile_hash(t,offset,TILE,after);
                if (!v11_sha_eq(before,after)) {
                    /* Replace the complete tile from source. Never accept a host answer. */
                    if (h->mode==REFUSE) { error=2; break; }
                    for (unsigned i=0;i<TILE;i++) {
                        uint32_t v=project32(x+1024*s,weights+(base+i)*1024);
                        t[offset+i]=clean[offset+i]^v;
                    }
                    tile_hash(t,offset,TILE,after);
                    if (!v11_sha_eq(before,after)) { error=3; break; }
                    ++*repaired;
                }
            }
            for (unsigned i=0;i<TILE;i++) {
                uint32_t acc=0;
                for (unsigned j=0;j<4;j++) {
                    int row=(int)s+(int)j-3;
                    uint32_t a=(row<0 || (h->mode==HISTORY_OFF && j<3)) ? 0 :
                        take(t,(unsigned)row*TILE+i);
                    acc=plus32(acc,times32(a,kernel[4*(base+i)+j]));
                }
                if (h->mode!=CONV_OFF) put(t,PLANE+offset+i,acc);
            }
            for (unsigned i=0;i<TILE;i++) {
                uint32_t a=take(t,PLANE+offset+i);
                put(t,2*PLANE+offset+i,h->mode==SILU_OFF ? a : silu32(a));
            }
            if (numeric_error) error=1;
        }
        if (!error) {
            for (unsigned plane=0;plane<3;plane++)
                tile_hash(t,plane*PLANE,h->steps*TILE,seals[plane][base/TILE]);
            for (unsigned s=0;s<h->steps;s++) for (unsigned i=0;i<TILE;i++)
                terminal[s][base+i]=take(t,2*PLANE+s*TILE+i);
        }
        /* Only the sealed terminal tensor and tile digests leave the borrowed area. */
        for (unsigned i=NWORDS;i>0;i--) t[i-1]^=take(t,i-1);
        for (unsigned i=0;i<NWORDS;i++) if (t[i]!=clean[i]) return 4;
        if (error) return error;
    }
    return 0;
}

static void chain(volatile uint32_t *t,volatile uint32_t *kill,const uint8_t *pay,uint32_t len,
                  const uint8_t *before,const uint8_t *initrd,const uint8_t *tag,
                  uint32_t bytes,const uint8_t *abc) {
    (void)kill; (void)bytes; (void)abc;
    uint8_t after[32],hash[32];
    const Header *h=(const Header *)pay;
    unsigned repaired=0,error=5;
    digest(pay,len,hash);
    if (len>=sizeof(Header) && v11_sha_eq(tag,hash) && h->magic==0x3148434eU &&
        h->version==1 && h->steps>=1 && h->steps<=STEPS && h->channels>=TILE &&
        h->channels<=CHANNELS && !(h->channels%TILE) && h->mode<=REFUSE &&
        h->lane<h->channels && h->width==1024 && !h->pad &&
        len==sizeof(Header)+2048*h->steps+(2048+16)*h->channels)
        error=evaluate(t,h,&repaired);
    digest((const void *)t,HOLO_V11_TAPE_BYTES,after);
    int restored=v11_sha_eq(before,after);
    if (!restored) error=4;
    v11_emit_json_begin();
    str("{\"opcode\":161,\"initrd_sha256\":\""); hex(initrd,32);
    str("\",\"sha_tape_before\":\""); hex(before,32);
    str("\",\"sha_tape_after\":\""); hex(after,32);
    str("\",\"tape_restored_exact\":"); str(restored?"true":"false");
    str(",\"error\":"); num(error);
    str(",\"repaired\":"); num(repaired);
    if (!error) {
        str(",\"stages\":[");
        for (unsigned i=0;i<3;i++) {
            digest(seals[i],32*(h->channels/TILE),hash);
            if (i) v11_serial_putc(',');
            v11_serial_putc('"'); hex(hash,32); v11_serial_putc('"');
        }
        str("],\"activation\":\"");
        for (unsigned s=0;s<h->steps;s++) hex((const uint8_t *)terminal[s],h->channels*4);
        str("\"");
        v11_leaf_complete();
    }
    str("}");
    v11_emit_json_end();
}

extern void ne15_register(void);
void v11_register_external_modules(void) {
    ne15_register();
    static const HoloModuleDesc desc={OP_CHAIN,"NEO_QKV_CHAIN",0,NWORDS-1,NWORDS,0,0,
                                    HOLO_RET_EXACT_SHA256,HOLO_CAP_POLICY_NONE,0,0,chain};
    (void)v11_register_payload_module(&desc,OP_CHAIN);
}
