/* Study 170. Reuse the exact source from Horizon 168, including its checker. */
#define main horizon168_archived
#include "clock.c"
#undef main

static int ready(const Loan *l) { return (get(l,49)>>4)==10; }
static int mark(Loan *l,int commit) {
    return put(l,49,(uint8_t)((get(l,49)&15)|(commit?160:0)));
}
static int replace(Loan *l,const Pair *v) {
    return mark(l,0) && install(l,v) && mark(l,1);
}
static int transform(Loan *l,int i,int j,int flip) {
    return ready(l) && mark(l,0) && update(l,i,j,flip) && mark(l,1);
}
static int query(const Loan *l, uint16_t a, uint16_t b, int64_t *value) {
    if (!ready(l)) return 0;
    *value=answer(l,a,b);
    return 1;
}
static void release_loan(Loan *l) {
    l->budget=-1;        /* the checker injected a stop in the preceding operation */
    CHECK(mark(l,0) && !ready(l));
    finish(l);
    l->owner=NULL;
    CHECK(!ready(l));
}

/* External checker. An incomplete publication cannot touch the output word. */
typedef struct { unsigned before,blocked,committed,returned; } Counts;
static void check_read(const Loan *l, const Pair *p) {
    int64_t value=INT64_MIN;
    int success=query(l,0xaaaa,0x5555,&value);
    if (!p) {
        CHECK(!success && value==INT64_MIN);
        return;
    }
    CHECK(success);
    int64_t expected=0;
    for (int k=0;k<16;k++) {
        int32_t d=p->x[k]-p->y[k];
        CHECK(pixel(l,k)==d);
        expected+=(int64_t)d*(k%2?2:-2);
    }
    CHECK(value==expected);
}
static void sweep(const Tape *original,int clean,Counts *counts,int kind,
                  const Pair *x,const Pair *y,int i,int j,int flip) {
    Pair changed=*x;
    if (kind==2) {
        swap(changed.x+i,changed.x+j);
        swap(changed.y+i,changed.y+j);
        if (flip) for (int k=0;k<16;k++) swap(changed.x+k,changed.y+k);
    }
    for (int limit=0;limit<100;limit++) {
        Tape t=*original;
        Loan l;
        begin(&l,clean?NULL:t.p);
        check_read(&l,NULL);
        CHECK(!transform(&l,i,j,flip));
        if (kind) CHECK(replace(&l,x));
        l.budget=limit;
        int done=kind==2 ? transform(&l,i,j,flip) : replace(&l,kind?y:x);
        CHECK(l.budget==0);
        if (done) {
            check_read(&l,kind==1?y:&changed);
            counts->committed++;
        } else if (kind && !limit) {
            check_read(&l,x);
            counts->before++;
        } else {
            check_read(&l,NULL);
            CHECK(!transform(&l,j,i,!flip));
            counts->blocked++;
        }
        release_loan(&l);
        returned(&l,&t,original);
        check_read(&l,NULL);
        counts->returned++;
        begin(&l,clean?NULL:t.p);
        CHECK(replace(&l,y));
        check_read(&l,y);
        release_loan(&l);
        returned(&l,&t,original);
        counts->returned++;
        if (done) return;
    }
    CHECK(0);
}
int main(int argc,char **argv) {
    CHECK(argc==2 && argv[1][0]>='0' && argv[1][0]<='5' && !argv[1][1]);
    int worker=argv[1][0]-'0';
    uint64_t seed=UINT64_C(0x1700ca7ca5)+worker;
    Tape t={0x55a5,{0},0x12fc};
    for (int k=0;k<BYTES;k++)
        t.p[k]=(worker<2 ? (worker?65535:0) : (uint16_t)draw(&seed));
    Pair y;
    for (int k=0;k<8;k++) {
        y.x[k]=draw(&seed)%16777216;
        y.x[k+8]=-y.x[k];
        y.y[k]=draw(&seed)%16777216;
        y.y[k+8]=-y.y[k];
    }
    for (int clean=0;clean<=(worker==0);clean++) {
        Counts c={0};
        for (int s=-8;s<=8;s++) {
            Pair x;
            for (int k=0;k<16;k++) {
                int m=(k%2?16777215:-16777215);
                x.x[k]=m+(k==(s>0?0:1)?s:0);
                x.y[k]=-x.x[k];
            }
            sweep(&t,clean,&c,0,&x,&y,0,0,0);
            sweep(&t,clean,&c,1,&x,&y,0,0,0);
            for (int i=0;i<16;i++) for (int j=0;j<16;j++) for (int f=0;f<2;f++)
                sweep(&t,clean,&c,2,&x,&y,i,j,f);
        }
        printf("{\"worker\":%d,\"clean\":%d,\"prior\":%u,\"blocked\":%u,"
               "\"committed\":%u,\"returns\":%u}\n",worker,clean,c.before,
               c.blocked,c.committed,c.returned);
    }
    return 0;
}
