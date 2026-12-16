/* Horizon 168. Numerical borrower and a separate external test harness.
   x86-64 little endian, aligned volatile 16-bit stores to ordinary RAM. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <inttypes.h>
#include <openssl/evp.h>

enum { BYTES=50, N=246, T=1048576 };
typedef struct { int32_t x[16], y[16]; } Pair;
typedef struct {
    volatile uint16_t *owner;             /* NULL selects the clean baseline */
    volatile uint8_t a[BYTES];           /* anchor OR clean payload */
    uint64_t stores; int budget;         /* test instrumentation only */
} Loan;

static uint8_t fold(uint16_t z) { return (uint8_t)(z^(z>>8)); }
static uint16_t lift(uint8_t z) {
    uint8_t r=(uint8_t)((z<<1)^((z>>7)*0x1b));
    return (uint16_t)(r|((r^z)<<8));
}
static void begin(Loan *l, volatile uint16_t *p) {
    l->owner=p;
    l->stores=0;
    l->budget=-1;
    for (int i=0;i<BYTES;i++) l->a[i]=p ? fold(p[i]) : 0;
}
static uint8_t get(const Loan *l, int i) {
    return l->a[i]^(l->owner ? fold(l->owner[i]) : 0);
}
static int put(Loan *l, int i, uint8_t b) {
    if (l->budget==0) return 0;
    if (l->budget>0) --l->budget;
    if (l->owner) {
        uint16_t z=l->owner[i];
        l->owner[i]=z^lift(b^fold(z)^l->a[i]);
    } else l->a[i]=b;
    ++l->stores;
    return 1;
}
/* First recover every owner word, keeping all anchors intact until then.
   Repeating the first phase after a partial clear is harmless. */
static void finish(Loan *l) {
    if (l->owner) for (int i=0;i<BYTES;i++) {
        uint16_t z=l->owner[i];
        l->owner[i]=z^lift(fold(z)^l->a[i]);
    }
    for (int i=0;i<BYTES;i++) l->a[i]=0;
}
static int32_t field(const Loan *l, int i) {
    int off=26*i, k=off>>3;
    uint32_t w=0;
    for (int j=(i==15?1:3);j>=0;--j) w=(w<<8)|get(l,k+j);
    w>>=off&7;
    if (i==15) return (int32_t)(w&63)-16;
    w&=0x3ffffffu;
    return (int32_t)w-((w>>25)?67108864:0);
}
static int emit(Loan *l, int i, int32_t v) {
    int off=26*i;
    uint32_t w=(i==15?(uint32_t)(v+16):((uint32_t)v&0x3ffffffu))<<(off&7);
    uint32_t mask=(i==15?63u:0x3ffffffu)<<(off&7);
    for (int k=off>>3;mask;++k,mask>>=8,w>>=8)
        if (!put(l,k,(uint8_t)((get(l,k)&~mask)|w))) return 0;
    return 1;
}
static int32_t pixel(const Loan *l, int i) {
    if (i!=15) return field(l,i);
    int32_t s=field(l,15);
    for (int j=0;j<15;++j) s-=field(l,j);
    return s;
}
static int install(Loan *l, const Pair *p) {
    int32_t s=0;
    for (int i=0;i<16;i++) {
        int32_t d=p->x[i]-p->y[i];
        s+=d;
        if (i!=15 && !emit(l,i,d)) return 0;
    }
    return emit(l,15,s);
}
static int update(Loan *l, int i, int j, int flip) {
    int32_t x=pixel(l,i),y=pixel(l,j);
    if (i!=15 && !emit(l,i,y)) return 0;
    if (j!=15 && !emit(l,j,x)) return 0;
    if (flip) for (int k=0;k<16;k++)
        if (!emit(l,k,-field(l,k))) return 0;
    return 1;
}
static int64_t answer(const Loan *l, uint16_t u, uint16_t v) {
    int64_t s=0;
    int32_t last=field(l,15);
    for (int i=0;i<16;i++) {
        int32_t d=i==15 ? last : field(l,i);
        last-=d;
        s+=(int64_t)d*2*(((u>>i)&1)-((v>>i)&1));
    }
    return s;
}

/* Checker only. No pointer to the pristine owner or history enters the borrower. */
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"failed line %d: %s\n",__LINE__,#x); exit(1); } } while (0)
typedef struct { uint16_t before, p[BYTES], after; } Tape;
static void returned(const Loan *l, const Tape *t, const Tape *gold) {
    CHECK(!memcmp(t,gold,sizeof *t));
    for (int i=0;i<BYTES;i++) CHECK(l->a[i]==0);
}
static void compare(const Loan *l, const Pair *p) {
    for (int i=0;i<16;i++) CHECK(pixel(l,i)==p->x[i]-p->y[i]);
    CHECK(!(get(l,49)&240));
}
static unsigned interruptions(const Pair *bank, const Tape *gold) {
    unsigned tests=0;
    for (int kind=0;kind<6;kind++) for (int budget=0;;budget++) {
        Tape t=*gold;
        Loan l;
        begin(&l,t.p);
        if (kind) CHECK(install(&l,bank));
        l.budget=budget;
        int done;
        switch (kind) {
        case 0: case 1: done=install(&l,bank+1); break;
        case 2: done=update(&l,2,11,0); break;
        case 3: done=update(&l,15,3,1); break;
        case 4: done=update(&l,2,11,1); break;
        default:
            for (int q=0;q<budget;q++) CHECK(put(&l,q,0));
            done=budget==BYTES;
        }
        CHECK(l.budget==0);
        finish(&l);
        returned(&l,&t,gold);
        ++tests;
        if (done) break;
    }
    return tests;
}
static uint64_t draw(uint64_t *state) {
    uint64_t r=(*state+=UINT64_C(0x9e3779b97f4a7c15));
    r=(r^(r>>30))*UINT64_C(0xbf58476d1ce4e5b9);
    r=(r^(r>>27))*UINT64_C(0x94d049bb133111eb);
    return r^(r>>31);
}
static void swap(int32_t *a,int32_t *b) { int32_t t=*a; *a=*b; *b=t; }
static void prefix(EVP_MD_CTX *h, int t) {
    unsigned char b[32]; unsigned n;
    EVP_MD_CTX *copy=EVP_MD_CTX_new();
    CHECK(copy && EVP_MD_CTX_copy_ex(copy,h));
    CHECK(EVP_DigestFinal_ex(copy,b,&n) && n==32);
    EVP_MD_CTX_free(copy);
    printf("%s\"%d\":\"",t==1?"":",",t);
    for (unsigned i=0;i<n;i++) printf("%02x",b[i]);
    printf("\"");
}
static void run(Pair *bank, Tape gold, int clean) {
    Tape t=gold;
    Pair p;
    Loan l;
    int zero=0;
    uint64_t state=UINT64_C(0x1670ca7ca5);
    EVP_MD_CTX *h=EVP_MD_CTX_new();
    CHECK(h && EVP_DigestInit_ex(h,EVP_sha256(),NULL));
    printf("{\"prefix\":{");
    clock_t start=clock();
    begin(&l,clean?NULL:t.p);
    for (int step=0;step<T;step++) {
        uint64_t r=draw(&state);
        if (step%257==0) {
            const Pair *source=&bank[(step/257)%N];
            CHECK(install(&l,source));
            p=*source;
        } else {
            int i=r&15,j=(r>>4)&15;
            CHECK(update(&l,i,j,r&256));
            swap(p.x+i,p.x+j); swap(p.y+i,p.y+j);
            if (r&256) for (int k=0;k<16;k++) swap(p.x+k,p.y+k);
        }
        uint16_t u=r>>16,v=r>>32;
        int64_t a=answer(&l,u,v);
        int64_t ref=0;
        for (int k=0;k<16;k++) {
            int x=p.x[k],y=p.y[k];
            ref+=((u>>k)&1 ? x:-x)-((u>>k)&1 ? y:-y);
            ref-=((v>>k)&1 ? x:-x)-((v>>k)&1 ? y:-y);
        }
        CHECK(a==ref);
        zero+=!a;
        CHECK(EVP_DigestUpdate(h,&a,sizeof a));
        if (step==0 || step==255 || step==4095 || step==65535 || step==T-1) {
            compare(&l,&p);
            prefix(h,step+1);
        }
    }
    uint64_t stores=l.stores;
    finish(&l);
    returned(&l,&t,&gold);
    clock_t end=clock();
    EVP_MD_CTX_free(h);
    /* Different source on the same actual returned buffer, no recopy. */
    begin(&l,clean?NULL:t.p);
    CHECK(install(&l,bank+((T-1)/257+1)%N));
    compare(&l,bank+((T-1)/257+1)%N);
    int64_t a=answer(&l,0x3b87,0x8853);
    CHECK(a && update(&l,0,0,1) && answer(&l,0x3b87,0x8853)==-a);
    finish(&l);
    returned(&l,&t,&gold);
    printf("},\"zero\":%d,\"stores\":%" PRIu64 ",\"cpu_seconds\":%.6f,"
           "\"checked\":%d,\"returns\":2,\"negation\":true}",zero,stores,
           (double)(end-start)/CLOCKS_PER_SEC,T);
}
int main(int argc,char **argv) {
    static Pair bank[N];
    Tape gold={0xcafe,{0},0xba5e};
    const uint16_t one=1;
    CHECK(argc==2 && *(const unsigned char *)&one==1 && sizeof(Pair)==128);
    FILE *f=fopen(argv[1],"rb");
    CHECK(f && fread(bank,sizeof *bank,N,f)==N && fread(gold.p,2,BYTES,f)==BYTES);
    CHECK(fgetc(f)==EOF && !ferror(f) && !fclose(f));
    for (int k=0;k<N;k++) {
        int sx=0,sy=0;
        for (int i=0;i<16;i++) {
            int x=bank[k].x[i],y=bank[k].y[i];
            CHECK(x> -16777216 && x<16777216 && y> -16777216 && y<16777216);
            sx+=x; sy+=y;
        }
        CHECK(abs(sx)<=8 && abs(sy)<=8);
    }
    for (int a=0;a<256;a++) for (int b=0;b<256;b++) {
        CHECK(fold(lift(a))==a && (lift(a)^lift(a^b))==lift(b));
        CHECK(!a || ((lift(a)&255) && (lift(a)>>8)));
    }
    /* All words crossed with every payload, including nonzero upper bytes. */
    for (unsigned i=0;i<65536;i++) for (int b=0;b<256;b++) {
        volatile uint16_t word=i;
        uint8_t a=fold(word);
        word^=lift(b);
        CHECK((fold(word)^a)==b);
        word^=lift(fold(word)^a);
        CHECK(word==i);
    }
    printf("{\"loan_struct\":%zu,\"truth_table\":16777216,\"runs\":{",sizeof(Loan));
    const char *names[]={"clean","occupied","zero","ones"};
    Tape random_owner=gold;
    for (int k=0;k<4;k++) {
        if (k>1) memset(gold.p,k==2?0:255,sizeof gold.p);
        printf("%s\"%s\":",k?",":"",names[k]);
        run(bank,gold,k==0);
    }
    printf("},\"interruptions\":[");
    gold=random_owner;
    for (int k=0;k<3;k++) {
        if (k) memset(gold.p,k==1?0:255,sizeof gold.p);
        printf("%s%u",k?",":"",interruptions(bank,&gold));
    }
    printf("]}\n");
    return 0;
}
