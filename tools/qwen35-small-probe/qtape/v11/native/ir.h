// Additional pre-seed checks for the optional AGS V12 graph container.
// Keep the router and registry byte-for-byte upstream. The router owns
// the bus return. NEO publishes its first maximal row after its loan check.
#pragma once
enum { IR_COUNT=16, IR_END=255, ROW_SLOT=4 };
static int in_ir;

typedef struct {
    uint32_t magic, version;
    uint16_t count, steps, entry, flags;
} ir_header;

typedef struct {
    uint32_t op, offset, length, mask, value;
    uint8_t kind, slot, shift, yes, no, reserved[7];
} ir_node;

_Static_assert(sizeof(ir_header)==16 && sizeof(ir_node)==32 &&
               HOLO_OP_IR_ROUTER==44 && HOLO_V11_BUS_WORDS==8,"review OP 44");

static int route_ir(const uint8_t *data, uint32_t length) {
    if (length<sizeof(ir_header)) return 0;
    const ir_header *h=(const ir_header *)data;
    if (h->magic!=0x52493434 || h->version!=1 || h->flags || !h->count ||
        h->count>IR_COUNT || h->entry>=h->count || !h->steps || h->steps>IR_COUNT) return 0;
    const ir_node *nodes=(const ir_node *)(h+1);
    unsigned start=sizeof *h+h->count*sizeof *nodes;
    if (start>length) return 0;
    uint8_t writes[IR_COUNT]={0};
    for (unsigned i=0; i<h->count; ++i) {
        const ir_node *p=nodes+i;
        for (unsigned j=0; j<sizeof p->reserved; ++j) if (p->reserved[j]) return 0;
        if (!p->op || p->op==HOLO_OP_PIPELINE || p->op==HOLO_OP_IR_ROUTER ||
            p->op==HOLO_OP_NEO_UART_RESERVED || p->kind>5 || p->slot>=8 || p->shift>=32 ||
            (p->yes!=IR_END && p->yes>=h->count) || (p->no!=IR_END && p->no>=h->count) ||
            (p->offset&3) || p->offset>length-start || p->length>length-start-p->offset) return 0;
        const uint8_t *body=data+start+p->offset;
        if (!acceptable(p->op,body,p->length)) return 0;
        // A registered "may write" bit does not prove production. Credit
        // only values guaranteed available after the reviewed leaf returns.
        if (p->op==NEO_PROJECT) writes[i]=1U<<ROW_SLOT;
        if (p->op==HOLO_OP_HDC_MEMORY) {
            const uint32_t *words=(const uint32_t *)body;
            if (p->length>12 || (p->length&3) || (p->length && words[0]>2) ||
                (p->length==12 && words[2]>1)) return 0;
            if (p->length<12 || words[2]) writes[i]=0xc9; // magic, regime, slots 6 and 7
        }
        if (p->op==HOLO_OP_KURAMOTO_LAB && (p->length>8 || (p->length&3))) return 0;
        if (writes[i] & ~v11_find_module(p->op)->bus_write_mask) return 0;
    }

    // Exact step unrolling. Intersect guarantees at joins, including loops
    // that reach a predicate before they reach any producer.
    unsigned live=1U<<h->entry;
    uint8_t in[IR_COUNT]={0};
    for (unsigned step=0; step<h->steps && live; ++step) {
        uint8_t next[IR_COUNT]={0};
        unsigned reached=0;
        for (unsigned i=0; i<h->count; ++i) if (live&(1U<<i)) {
            const ir_node *p=nodes+i;
            unsigned known=in[i]|writes[i];
            if (p->kind && !(known&(1U<<p->slot))) return 0;
            for (unsigned edge=0; edge<1U+(p->kind!=0); ++edge) {
                unsigned j=edge ? p->no : p->yes;
                if (j==IR_END) continue;
                next[j]=reached&(1U<<j) ? next[j]&known : known;
                reached|=1U<<j;
            }
        }
        live=reached;
        for (unsigned i=0; i<h->count; ++i) in[i]=next[i];
    }
    return 1;
}

static void publish_row(volatile uint32_t *tape, const uint32_t *score) {
    const score_t *s=(const score_t *)score;
    unsigned best=0;
    for (unsigned i=1; i<OPTIONS; ++i) if (compare_score(s+i,s+best)>0) best=i;
    v11_bus_write(tape,ROW_SLOT,best);
}
