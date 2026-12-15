// Additional modes of the private, opt-in worker only.
#pragma once

static uint32_t calls;
static constexpr uint32_t rows=6144;
static bool ablate, lex;
bool neo_external() { return guest; }

static bool finite_tensor(const ggml_tensor *t) {
    auto *p=static_cast<const float *>(t->data);
    return std::all_of(p,p+ggml_nelements(t),[](float x){return std::isfinite(x);});
}

static void relay(ggml_tensor *dst, int ith, int, void *) try {
    if (ith) return;
    auto *x=dst->src[0], *native=dst->src[1];
    uint32_t n=x->ne[1];
    need(n && n<=224 && (!calls || n==1) && x->ne[0]==width && ggml_nrows(x)==n &&
         x->type==GGML_TYPE_F32 && ggml_is_contiguous(x) && finite_tensor(x) &&
         ggml_nrows(dst)==n && dst->ne[0]==rows && dst->type==GGML_TYPE_F32 &&
         dst->data!=x->data && ggml_is_contiguous(dst) && (!native)==guest,"projection inputs");
    uint32_t header[4]={calls++,n,width,rows};
    write_bytes(header,sizeof header);
    write_bytes(x->data,ggml_nbytes(x));
    if (guest) {
        flush();
        uint32_t echo[4];
        read_bytes(echo,sizeof echo);
        need(!memcmp(header,echo,sizeof header),"wrong reply");
        read_bytes(dst->data,ggml_nbytes(dst));
        need(finite_tensor(dst),"invalid guest projection");
    } else {
        need(native->type==GGML_TYPE_F32 && ggml_are_same_shape(native,dst) &&
             ggml_is_contiguous(native) && finite_tensor(native),"native projection");
        memcpy(dst->data,native->data,ggml_nbytes(dst));
        write_bytes(dst->data,ggml_nbytes(dst));
        flush();
    }
} catch (const std::exception &e) {
    fprintf(stderr,"NEO relay: %s\n",e.what());
    _exit(3);
}

ggml_tensor *neo_projection(ggml_context *ctx, ggml_tensor *x, ggml_tensor *native) {
    need((native==nullptr)==guest,"graph bypass");
    ggml_tensor *args[]={x,native};
    return ggml_custom_4d(ctx,GGML_TYPE_F32,rows,x->ne[1],x->ne[2],x->ne[3],
                          args,guest ? 1 : 2,relay,1,nullptr);
}

// Exercise the actual callback with ggml scheduling, including the refusal
// path. Public data, no model and no llama context.
static int probe() {
    guest=true;
    ggml_context *ctx=ggml_init({8u<<20,nullptr,false});
    need(ctx!=nullptr,"probe");
    auto *x=ggml_new_tensor_2d(ctx,GGML_TYPE_F32,width,2);
    ggml_set_f32(x,1.f);
    auto *y=neo_projection(ctx,x,nullptr);
    auto *z=ggml_sqr(ctx,y);
    auto *graph=ggml_new_graph(ctx);
    ggml_build_forward_expand(graph,z);
    need(ggml_graph_compute_with_ctx(ctx,graph,6)==GGML_STATUS_SUCCESS && calls==1,"callback count");
    write_bytes(z->data,ggml_nbytes(z));
    flush();
    ggml_free(ctx);
    return 0;
}

static int vocab_oracle(const llama_vocab *v) {
    need(llama_vocab_n_tokens(v)==vocab,"vocab");
    std::vector<char> pieces;
    for (unsigned i=0; i<vocab; ++i) {
        char b[512];
        int n=llama_token_to_piece(v,i,b,sizeof b,0,true);
        need(n>=0 && n<=512,"piece");
        const char *size=reinterpret_cast<const char *>(&n);
        pieces.insert(pieces.end(),size,size+4);
        pieces.insert(pieces.end(),b,b+n);
    }
    uint32_t size=pieces.size();
    write_bytes(&size,4); write_bytes(pieces.data(),size); flush();
    while (true) {
        uint32_t h[2];
        read_bytes(h,8);
        if (h[0]==2) return 0;
        need(h[0]<=1 && h[1]<=4096,"vocabulary frame");
        char text[4097]={};
        read_bytes(text,h[1]);
        llama_token tokens[4096];
        int n=llama_tokenize(v,text,h[1],tokens,4096,false,h[0]);
        need(n>=0 && uint32_t(n)<=h[1],"native tokenizer");
        write_bytes(&n,4); write_bytes(tokens,n*4); flush();
    }
}
