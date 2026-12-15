// Qwen3.5 GGUF tokenizer. All offsets and vocabulary counts are for the
// checksum-bound BF16 release only. No prompt or answer table in the image.
#pragma once
enum { TEXT_CAP = 4096, TABLE = 1<<19, NORMAL = 248044, END_SPECIAL = 248077,
       N_MERGES = 247587, TOK_START = 1783, TOK_END = 4855141, TYPES = 4855190,
       MERGE_START = 5848515, MERGE_END = 10934883 };
typedef struct { uint32_t a, b, id, code; } rule;
static const uint8_t *gguf;
static uint32_t offsets[VOCAB+1], dictionary[TABLE], byte_id[256];
static rule pairs[TABLE];
static uint8_t reverse_byte[324];
static uint32_t symbols[TEXT_CAP], ids_on[TEXT_CAP], ids_off[TEXT_CAP];
static uint32_t cp[TEXT_CAP+2], pos_byte[TEXT_CAP+1];
static uint8_t flags[TEXT_CAP+2], first_write[32];
static unsigned touched, enable_bpe;

static uint32_t tok_len(unsigned id) { return offsets[id+1]-offsets[id]-8; }
static const uint8_t *tok(unsigned id) { return gguf+offsets[id]+8; }
static uint32_t kind(unsigned id) { return rd_u32(gguf+TYPES+4*id); }

static int same_bytes(const uint8_t *a, const uint8_t *b, unsigned n) {
    for (unsigned i=0; i<n; ++i) if (a[i]!=b[i]) return 0;
    return 1;
}

static unsigned word_slot(const uint8_t *s, unsigned n) {
    unsigned h=2166136261U;
    for (unsigned i=0; i<n; ++i) h=(h^s[i])*16777619U;
    unsigned j=h & (TABLE-1);
    while (dictionary[j]) {
        unsigned t=dictionary[j]-1;
        if (tok_len(t)==n && same_bytes(s,tok(t),n)) break;
        j=(j+1)&(TABLE-1);
    }
    return j;
}
static unsigned lookup(const uint8_t *s, unsigned n) {
    unsigned id=dictionary[word_slot(s,n)];
    check(id && id<=NORMAL,80);
    return id-1;
}
static rule *pair_slot(uint32_t a, uint32_t b) {
    unsigned j=(a*2654435761U ^ b*2246822519U) & (TABLE-1);
    while (pairs[j].code && (pairs[j].a!=a || pairs[j].b!=b))
        j=(j+1)&(TABLE-1);
    return pairs+j;
}
static unsigned checked_end(unsigned at, unsigned limit) {
    check(at<=limit-8 && !rd_u32(gguf+at+4),81);
    unsigned n=rd_u32(gguf+at);
    check(n && n<=512 && n<=limit-at-8,82);
    return at+8+n;
}

static void vocabulary(const uint8_t *data) {
    gguf=data;
    offsets[0]=TOK_START;
    for (unsigned i=0; i<VOCAB; ++i) {
        offsets[i+1]=checked_end(offsets[i],TOK_END);
        unsigned k=kind(i);
        check(i<NORMAL ? k==1 : i<END_SPECIAL ? (k==3 || k==4) : k==5,83);
        unsigned p=word_slot(tok(i),tok_len(i));
        check(!dictionary[p],84);
        dictionary[p]=i+1;
    }
    check(offsets[VOCAB]==TOK_END,85);
    unsigned next=256;
    for (unsigned b=0; b<256; ++b) {
        unsigned u=(b>=33 && b<=126) || (b>=161 && b<=172) || b>=174 ? b : next++;
        reverse_byte[u]=b;
        uint8_t enc[2]={u<128 ? u : 192+(u>>6), 128+(u&63)};
        byte_id[b]=lookup(enc,1+(u>=128));
    }
    unsigned at=MERGE_START;
    for (unsigned r=0; r<N_MERGES; ++r) {
        unsigned end=checked_end(at,MERGE_END), n=end-at-8;
        const uint8_t *s=data+at+8;
        unsigned j=0;
        while (j<n && s[j]!=' ') ++j;
        check(j && j+1<n,86);
        unsigned a=lookup(s,j), b=lookup(s+j+1,n-j-1);
        uint8_t combined[512];
        memcpy(combined,s,j);
        memcpy(combined+j,s+j+1,n-j-1);
        rule *p=pair_slot(a,b);
        check(!p->code,87);
        *p=(rule){a,b,lookup(combined,n-1),r+1};
        at=end;
    }
    check(at==MERGE_END,88);
}

// Invert GPT-2's byte alphabet. Pieces can end inside a Unicode character.
static unsigned piece_bytes(unsigned id, uint8_t *dst) {
    const uint8_t *s=tok(id);
    unsigned n=tok_len(id), used=0;
    if (kind(id)==5) return 0;
    if (id>=NORMAL) { memcpy(dst,s,n); return n; }
    for (unsigned j=0; j<n; ++j) {
        unsigned u=s[j];
        if (u>=128) {
            check(j+1<n && (u>>5)==6 && (s[j+1]>>6)==2,89);
            u=((u&31)<<6) | (s[++j]&63);
        }
        check(u<sizeof reverse_byte,90);
        dst[used++]=reverse_byte[u];
    }
    return used;
}

static void piece_digest(uint8_t out[32]) {
    static uint8_t packed[TOK_END];
    unsigned n=0;
    for (unsigned i=0; i<VOCAB; ++i) {
        check(n+4+tok_len(i)<=sizeof packed,91);
        unsigned k=piece_bytes(i,packed+n+4);
        memcpy(packed+n,&k,4);
        n+=k+4;
    }
    sha256_bytes(packed,n,out);
}

// Two arbitrary words per position. Rank zero is encoded as one. Symbols
// stay unchanged through reverse scatter. Select solely from observed deltas.
static void rank_tile(unsigned left, unsigned size, int undo) {
    for (unsigned i=0; i<size; ++i) {
        unsigned j=undo ? size-1-i : i;
        unsigned k=left+j;
        unsigned code=pair_slot(symbols[k],symbols[k+1])->code;
        if (!code) continue;
        unsigned cell=j+(symbols[k]&1)*BINS;
        ram[cell]+=undo ? 0U-code : code;
        if (!touched) {
            hash_range(0,TAPE_CELLS,first_write);
            check(!sha_eq(first_write,owner),92);
            touched=1;
        }
    }
}

static unsigned bpe_word(const uint8_t *s, unsigned n, uint32_t *out) {
    for (unsigned j=0; j<n; ++j) symbols[j]=byte_id[s[j]];
    while (n>1) {
        unsigned best=UINT32_MAX, at=0;
        for (unsigned left=0; left+1<n; left+=BINS) {
            unsigned size=n-left-1;
            if (size>BINS) size=BINS;
            if (enable_bpe) rank_tile(left,size,0);
            for (unsigned j=0; j<size; ++j) {
                unsigned code=ram[j]+ram[j+BINS]-base[0][j];
                if (code && code<best) { best=code; at=left+j; }
            }
            if (enable_bpe) rank_tile(left,size,1);
        }
        if (best==UINT32_MAX) break;
        rule *p=pair_slot(symbols[at],symbols[at+1]);
        check(p->code==best,93);
        symbols[at]=p->id;
        --n;
        for (unsigned j=at+1; j<n; ++j) symbols[j]=symbols[j+1];
    }
    memcpy(out,symbols,4*n);
    return n;
}

static unsigned classify(unsigned u) {
    unsigned a=0, b=sizeof classes/sizeof *classes;
    while (a+1<b) {
        unsigned m=(a+b)/2;
        if ((classes[m]>>3)<=u) a=m; else b=m;
    }
    return classes[a]&7;
}

// Mirror unicode_regex_split_custom_qwen35 for well-formed UTF-8. The
// contraction suffixes all have ASCII case pairs in upstream Unicode data.
static unsigned lower(unsigned u) { return u>='A' && u<='Z' ? u+32 : u; }
static int newline(unsigned i) { return cp[i]=='\r' || cp[i]=='\n'; }
static unsigned boundary(unsigned i, unsigned end) {
    if (cp[i]=='\'') {
        unsigned a=lower(cp[i+1]), b=lower(cp[i+2]);
        if (a=='s' || a=='t' || a=='m' || a=='d') return i+2;
        if (((a=='r' || a=='v') && b=='e') || (a=='l' && b=='l')) return i+3;
    }
    if (!newline(i) && !(flags[i]&1) && ((flags[i]|flags[i+1])&2)) {
        do { ++i; } while (flags[i]&2);
        return i;
    }
    if (flags[i]&1) return i+1;
    unsigned j=i+(cp[i]==' ');
    if (j<end && !flags[j]) {
        while (j<end && !flags[j]) ++j;
        while (newline(j)) ++j;
        return j;
    }
    unsigned line=0;
    for (j=i; flags[j]&4; ++j) if (newline(j)) line=j+1;
    if (line) return line;
    return j-(j>i+1 && j<end);
}

static unsigned ordinary(const uint8_t *s, unsigned n, uint32_t *out) {
    unsigned m=0;
    for (unsigned i=0; i<n;) {
        pos_byte[m]=i;
        unsigned c=s[i++], v=c;
        if (c>=128) {
            check(c>=194 && c<=244,94);
            unsigned count=c<224 ? 1 : c<240 ? 2 : 3;
            v=c & (63U>>count);
            check(i+count<=n,94);
            for (unsigned k=0; k<count; ++k) {
                check((s[i]>>6)==2,94);
                v=v*64+(s[i++]&63);
            }
            check(v>=(count==1 ? 128U : count==2 ? 2048U : 65536U)
                  && v<=0x10ffff && !(v>=0xd800 && v<=0xdfff),94);
        }
        flags[m]=classify(v);
        cp[m++]=v;
    }
    pos_byte[m]=n;
    cp[m]=cp[m+1]=UINT32_MAX;
    flags[m]=flags[m+1]=0;
    unsigned used=0;
    for (unsigned i=0; i<m;) {
        unsigned j=boundary(i,m);
        check(j>i && j<=m,95);
        used+=bpe_word(s+pos_byte[i],pos_byte[j]-pos_byte[i],out+used);
        i=j;
    }
    return used;
}

static unsigned tokenize(const uint8_t *s, unsigned n, unsigned parse, int enabled, uint32_t *out) {
    unsigned used=0, start=0;
    touched=0;
    memset(first_write,0,sizeof first_write);
    enable_bpe=enabled;
    for (unsigned i=0; i<n;) {
        unsigned len=0, chosen=0;
        if (s[i]=='<') {
            for (unsigned j=NORMAL; j<END_SPECIAL; ++j) {
                if (!parse && kind(j)==3) continue;
                unsigned k=tok_len(j);
                if (k>len && k<=n-i && same_bytes(s+i,tok(j),k)) { chosen=j; len=k; }
            }
        }
        if (!len) { ++i; continue; }
        used+=ordinary(s+start,i-start,out+used);
        out[used++]=chosen;
        start=i+=len;
    }
    used+=ordinary(s+start,n-start,out+used);
    check(used<=n,96);
    // Independently decode every result back to the exact original bytes.
    unsigned p=0;
    for (unsigned i=0; i<used; ++i) {
        uint8_t buf[512];
        unsigned k=piece_bytes(out[i],buf);
        check(p+k<=n && same_bytes(s+p,buf,k),97);
        p+=k;
    }
    check(p==n,98);
    return used;
}
