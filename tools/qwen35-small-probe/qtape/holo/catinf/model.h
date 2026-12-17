/* OP195 catalytic MLP over the borrowed V16 tape. The GDN tile, keys and
 * feedback live in private guest RAM; the tape is used in place as 1792
 * 64-bit transparent ring cells and has no clean backing copy. */
#include "../block/math32.h"
#include "rotary.h"

enum { WIDTH=1024, V=2048, FF=3584, H=128, BANK=1024, KEY=1024,
       FEED=2560, USED=3584, CHUNK=FF/2, HS=20, WS=20 };
typedef struct {
    F pre[WIDTH], a[16], conv[3*V][4], bias[16];
    B alpha[16][WIDTH], beta[16][WIDTH], qkv[3*V][WIDTH], gate[V][WIDTH];
    F gn[H];
    B out[WIDTH][V], down[WIDTH][FF], left[FF][WIDTH], up[FF][WIDTH];
    F post[WIDTH];
} Weights;
_Static_assert(sizeof(Weights)==43164288 && USED<=4000,"Qwen layout");
_Static_assert(FF==2*CHUNK && 2*CHUNK==USED,"ring geometry");
_Static_assert(2U*100U+1U<2U*CHUNK,"causal flip word within chunk");

static F state[USED], parked[17][BANK];
static F store[18][255][BANK], histories[18][3*V][3];
static F (*spill)[BANK], (*gdn_history)[3];
static F x[WIDTH], mix[3*V], y[V], decay[16], rate[16];
static B u[WIDTH], z[V];
static volatile F *loan;
static uint64_t o[WIDTH], hclean[FF];
static unsigned cat_mode, cat_target_pending, cat_layer, cat_pos;

static void cat_reset_state(void) {
    for(unsigned i=0;i<USED;i++) state[i]=0;
}
static F gdn_read_cell(unsigned i) { return state[i]; }
static void gdn_write_cell(unsigned i,F a) { state[i]=a; }

static void exchange(unsigned edge) {
    for(unsigned i=0;i<BANK;i++) {
        F a=gdn_read_cell(i);
        gdn_write_cell(i,spill[edge][i]);
        spill[edge][i]=a;
    }
}

/* Match 32-lane SSE accumulation and horizontal reduction on CatCAS. */
static F dot(unsigned base,const F *vec) {
    F lanes[32]={0};
    for(unsigned j=0;j<H;j++)
        lanes[j%32]=plus32(lanes[j%32],times32(gdn_read_cell(base+j),vec[j]));
    for(unsigned n=16;n>=4;n/=2)
        for(unsigned j=0;j<n;j++) lanes[j]=plus32(lanes[j],lanes[j+n]);
    return plus32(plus32(lanes[0],lanes[1]),plus32(lanes[2],lanes[3]));
}

static void delta(unsigned pos) {
    for(unsigned i=0;i<256;i++) {
        unsigned tile=(pos&1)?255-i:i;
        if(i) exchange((pos&1)?tile:tile-1);
        for(unsigned r=0;r<8;r++) {
            unsigned h=r+8*(tile&1), b=r*H, v=h*H+tile/2;
            const F *q=mix+h*H, *k=q+V;
            for(unsigned j=0;j<H;j++) gdn_write_cell(b+j,times32(gdn_read_cell(b+j),decay[h]));
            F d=times32(plus32(mix[2*V+v],dot(b,k)^SIGN),rate[h]);
            for(unsigned j=0;j<H;j++) gdn_write_cell(b+j,plus32(gdn_read_cell(b+j),times32(k[j],d)));
            y[v]=times32(dot(b,q),0x3db504f3U);
        }
    }
}

static void normalize(const F *weights) {
    F scale=norm(x,WIDTH,1);
    for(unsigned i=0;i<WIDTH;i++) u[i]=bf(times32(times32(x[i],scale),weights[i]));
}

/* Exact BF16 -> signed fixed point at scale 2^-shift, nearest-even. Return a
 * two's-complement uint64_t bit pattern; out-of-range or non-finite is an
 * error. */
static uint64_t bf16_to_fixed(B b,unsigned shift) {
    unsigned sign=(b>>15)&1U, e=(b>>7)&255U, frac=b&127U, m;
    if(e==255U) { invalid(); return 0; }
    int k;
    if(!e) {
        m=frac;
        k=-133+(int)shift;
    } else {
        m=128U+frac;
        k=(int)e-134+(int)shift;
    }
    if(!m) return 0;
    uint64_t mag;
    if(k>=0) {
        unsigned top=31U-(unsigned)__builtin_clz(m);
        if(k>(int)(63U-top)) { invalid(); return 0; }
        mag=(uint64_t)m<<k;
    } else {
        unsigned d=(unsigned)(-k);
        if(d>8U) {
            mag=0;
        } else {
            uint64_t half=1ULL<<(d-1U), mask=(half<<1)-1ULL;
            uint64_t q=((uint64_t)m)>>d;
            uint64_t rem=((uint64_t)m)&mask;
            if(rem>half || (rem==half && (q&1ULL))) q++;
            mag=q;
        }
    }
    if(sign) {
        if(mag>(1ULL<<63)) { invalid(); return 0; }
        return (uint64_t)0-mag;
    }
    if(mag>((1ULL<<63)-1ULL)) { invalid(); return 0; }
    return mag;
}

/* One correctly rounded binary32 conversion of the fixed-point value. */
static F fixed_to_float32(uint64_t v,unsigned shift) {
    uint32_t sign=((uint32_t)(v>>63))<<31;
    uint64_t mag=(v>>63) ? (uint64_t)0-v : v;
    if(!mag) return 0;
    return pack32(sign,mag,-(int)shift,0);
}

static B hidden_bf16(unsigned j,const B left[FF][WIDTH],const B up[FF][WIDTH]) {
    return bf(times32(silu32(project_n(u,left[j],WIDTH)),
                      project_n(u,up[j],WIDTH)));
}

/* Ring cell j occupies loan[2j] (low) and loan[2j+1] (high). */
static uint64_t cell_load(unsigned j) {
    unsigned k=2U*j;
    return (uint64_t)loan[k] | ((uint64_t)loan[k+1]<<32);
}
static void cell_add(unsigned j,uint64_t h) {
    unsigned k=2U*j;
    uint32_t lo=loan[k], hi=loan[k+1];
    uint32_t hlo=(uint32_t)h, hhi=(uint32_t)(h>>32);
    uint32_t nlo=lo+hlo;
    uint32_t carry=(nlo<lo);
    uint32_t nhi=hi+hhi+carry;
    loan[k]=nlo;
    loan[k+1]=nhi;
}
static void cell_sub(unsigned j,uint64_t h) {
    unsigned k=2U*j;
    uint32_t lo=loan[k], hi=loan[k+1];
    uint32_t hlo=(uint32_t)h, hhi=(uint32_t)(h>>32);
    uint32_t borrow=(lo<hlo);
    uint32_t nlo=lo-hlo;
    uint32_t nhi=hi-hhi-borrow;
    loan[k]=nlo;
    loan[k+1]=nhi;
}

static void cat_uncompute(unsigned base,unsigned start,unsigned count,
                          const B left[FF][WIDTH],const B up[FF][WIDTH]) {
    for(unsigned j=0;j<count;j++) {
        unsigned local=start+j;
        uint64_t h=bf16_to_fixed(hidden_bf16(base+local,left,up),HS);
        cell_sub(local,h);
    }
}

static void finish(const F *post,const B down[WIDTH][FF],
                   const B left[FF][WIDTH],const B up[FF][WIDTH]) {
    normalize(post);
    if(numeric_error) return;

    /* Mode 1: conventional control with h held in a clean guest array. */
    if(cat_mode==1) {
        for(unsigned j=0;j<FF;j++) {
            hclean[j]=bf16_to_fixed(hidden_bf16(j,left,up),HS);
            if(numeric_error) return;
        }
        for(unsigned i=0;i<WIDTH;i++) o[i]=0;
        for(unsigned c=0;c<2;c++) {
            unsigned base=c*CHUNK;
            for(unsigned j=0;j<CHUNK;j++) {
                uint64_t h=hclean[base+j];
                for(unsigned i=0;i<WIDTH;i++) {
                    uint64_t w=bf16_to_fixed(down[i][base+j],WS);
                    if(numeric_error) return;
                    o[i]+=w*h;
                }
            }
        }
        for(unsigned i=0;i<WIDTH;i++) {
            F add=fixed_to_float32(o[i],WS+HS);
            if(numeric_error) return;
            x[i]=plus32(x[i],add);
        }
        return;
    }

    /* Modes 0, 2 and 3: catalytic transparent program over the tape. */
    for(unsigned i=0;i<WIDTH;i++) o[i]=0;
    for(unsigned c=0;c<2;c++) {
        unsigned base=c*CHUNK;
        int target=(cat_mode==2 || cat_mode==3) && cat_target_pending &&
                   c==0 && cat_pos==0 && cat_layer==0;

        /* Subtract phase: o -= sum_j w_ij * r_j. */
        for(unsigned j=0;j<CHUNK;j++) {
            uint64_t r=cell_load(j);
            for(unsigned i=0;i<WIDTH;i++) {
                uint64_t w=bf16_to_fixed(down[i][base+j],WS);
                if(numeric_error) return;
                o[i]-=w*r;
            }
        }

        /* Increment phase: r_j += h_j, keeping only one scalar h_j. */
        unsigned written=0;
        for(unsigned j=0;j<CHUNK;j++) {
            uint64_t h=bf16_to_fixed(hidden_bf16(base+j,left,up),HS);
            if(numeric_error) {
                cat_uncompute(base,0,written,left,up);
                return;
            }
            cell_add(j,h);
            written=j+1;
        }

        int causal=target && cat_mode==3;
        if(causal) loan[2U*100U+1U]^=0x40000000U;

        /* Add phase: o += sum_j w_ij * r_j. */
        for(unsigned j=0;j<CHUNK;j++) {
            uint64_t r=cell_load(j);
            for(unsigned i=0;i<WIDTH;i++) {
                uint64_t w=bf16_to_fixed(down[i][base+j],WS);
                if(numeric_error) {
                    if(causal) loan[2U*100U+1U]^=0x40000000U;
                    cat_uncompute(base,0,CHUNK,left,up);
                    return;
                }
                o[i]+=w*r;
            }
        }
        if(causal) loan[2U*100U+1U]^=0x40000000U;

        /* Uncompute r_j -= h_j (recomputing h_j), except for the kill. */
        if(!(target && cat_mode==2)) {
            for(unsigned j=0;j<CHUNK;j++) {
                uint64_t h=bf16_to_fixed(hidden_bf16(base+j,left,up),HS);
                if(numeric_error) {
                    cat_uncompute(base,j,CHUNK-j,left,up);
                    return;
                }
                cell_sub(j,h);
            }
        }
        if(c==0 && (cat_mode==2 || cat_mode==3)) cat_target_pending=0;
    }

    for(unsigned i=0;i<WIDTH;i++) {
        F add=fixed_to_float32(o[i],WS+HS);
        if(numeric_error) return;
        x[i]=plus32(x[i],add);
    }
}

static void layer(const Weights *w,unsigned pos) {
    normalize(w->pre);
    for(unsigned h=0;h<16;h++) {
        F a=plus32(project_n(u,w->alpha[h],WIDTH),w->bias[h]);
        decay[h]=exponential(times32(softplus(a),w->a[h]));
        rate[h]=quotient32(ONE,plus32(ONE,exponential(project_n(u,w->beta[h],WIDTH)^SIGN)));
    }
    for(unsigned i=0;i<3*V;i++) {
        F value=project_n(u,w->qkv[i],WIDTH), acc=0;
        F *past=gdn_history[i];
        for(unsigned j=0;j<4;j++) acc=plus32(acc,times32(j==3?value:past[j],w->conv[i][j]));
        past[0]=past[1]; past[1]=past[2]; past[2]=value;
        mix[i]=silu32(acc);
    }
    for(unsigned i=0;i<2*V;i+=H) {
        F scale=norm(mix+i,H,0);
        for(unsigned j=i;j<i+H;j++) mix[j]=times32(mix[j],scale);
    }
    delta(pos);
    for(unsigned i=0;i<V;i+=H) {
        F scale=norm(y+i,H,1);
        for(unsigned j=i;j<i+H;j++) {
            F g=silu32(project_n(u,w->gate[j],WIDTH));
            z[j]=bf(times32(times32(times32(y[j],scale),w->gn[j-i]),g));
        }
    }
    for(unsigned i=0;i<WIDTH;i++) x[i]=plus32(x[i],project_n(z,w->out[i],V));
    finish(w->post,w->down,w->left,w->up);
}
