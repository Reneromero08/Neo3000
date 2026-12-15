// CPU-only. The candidate graph ends at h_nextn. Only the independent
// comparison process is allowed to produce or inspect native logits.
#include "llama.h"
#include "llama-model.h"
#include "llama-context.h"
#include "ggml-cpu.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <sys/utsname.h>
#include <unistd.h>
#include <vector>

extern "C" float catcas_sqrtf(float);
asm(".symver catcas_sqrtf,sqrtf@GLIBC_2.2.5");
extern "C" float __wrap_sqrtf(float x) { return catcas_sqrtf(x); }

static constexpr uint32_t width=1024, vocab=248320, steps=32;
static bool guest;
static unsigned cut;
extern "C" bool neo_end_at_hidden() {
    if (guest) ++cut;
    return guest;
}
static void need(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}
static void write_bytes(const void *p, size_t n) {
    need(fwrite(p,1,n,stdout) == n, "send");
}
static void read_bytes(void *p, size_t n) {
    need(fread(p,1,n,stdin) == n, "receive");
}
static void flush() { need(fflush(stdout) == 0, "flush"); }
#ifdef NEO_FIRST_LAYER
#include "../input/cpu.h"
#endif

int main(int argc, char **argv) try {
    if (argc == 2 && !strcmp(argv[1],"--check")) {
        need(ggml_fp32_to_bf16(1.f).bits == 0x3f80 && sizeof(llama_token)==4, "ABI");
        return 0;
    }
#ifdef NEO_FIRST_LAYER
    if (argc==2 && !strcmp(argv[1],"--probe")) return probe();
    lex=argc==3 && !strcmp(argv[2],"lex");
    ablate=argc==3 && !strcmp(argv[2],"ablate");
    guest=ablate || (argc==3 && !strcmp(argv[2],"guest"));
    need(argc==3 && (lex || guest || !strcmp(argv[2],"native")),"input mode");
#else
    need(argc==3 && (!strcmp(argv[2],"guest") || !strcmp(argv[2],"native")), "mode");
    guest = !strcmp(argv[2],"guest");
#endif
    utsname os{};
    need(!uname(&os) && !strcmp(os.nodename,"catcas") && getuid()==1000 && geteuid()==1000, "host");
    uint32_t len;
#ifdef NEO_FIRST_LAYER
    if (lex) len=0;
    else if (guest) {
        read_bytes(&len,4);
        need(len && len<=224,"input IDs");
        len*=4;
    } else {
#endif
    read_bytes(&len,4);
    need(len && len<=2048, "prompt size");
#ifdef NEO_FIRST_LAYER
    }
#endif
    std::vector<char> text(len);
    read_bytes(text.data(), len);
    llama_backend_init();
    struct cleanup { ~cleanup() { llama_backend_free(); } } backend;
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    mp.split_mode = LLAMA_SPLIT_MODE_NONE;
    mp.use_extra_bufts = false;
#ifdef NEO_FIRST_LAYER
    mp.vocab_only=lex;
#endif
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
        llama_model_load_from_file(argv[1], mp), llama_model_free);
#ifdef NEO_FIRST_LAYER
    if (lex) {
        need(model && model->arch==LLM_ARCH_QWEN35,"vocab architecture");
        return vocab_oracle(llama_model_get_vocab(model.get()));
    }
#endif
    need(model && model->arch == LLM_ARCH_QWEN35 && llama_model_n_layer(model.get()) == 24 &&
         llama_model_n_embd(model.get()) == width, "architecture");
    const llama_vocab *v = llama_model_get_vocab(model.get());
#ifdef NEO_FIRST_LAYER
    const auto &layer=model->layers.at(0);
    need(layer.wqkv && layer.wqkv->type==GGML_TYPE_BF16 && layer.wqkv->ne[0]==width &&
         ggml_nrows(layer.wqkv)==rows && !layer.wqkv_s && !layer.wqkv_b,"QKV architecture");
#endif
    const auto *w = model->output;
    need(w && w->type == GGML_TYPE_BF16 && w->ne[0]==width && w->ne[1]==vocab &&
         ggml_is_contiguous(w) && !model->output_b && !model->output_s &&
         llama_vocab_n_tokens(v)==vocab, "output shape");
    std::array<llama_token,256> ids{};
    int n;
#ifdef NEO_FIRST_LAYER
    if (guest) {
        n=len/4;
        memcpy(ids.data(),text.data(),len);
        for (int j=0; j<n; ++j) need(uint32_t(ids[j])<vocab,"guest token");
    } else
#endif
    n = llama_tokenize(v,text.data(),len,ids.data(),int(ids.size()),false,true);
    need(n>0 && n<=224, "tokenization");
    write_bytes(&n,4); write_bytes(ids.data(),size_t(n)*4); flush();
    std::unique_ptr<ggml_threadpool,decltype(&ggml_threadpool_free)> pool(nullptr,ggml_threadpool_free);
    auto cp = llama_context_default_params();
    cp.n_ctx = cp.n_batch = cp.n_ubatch = 256;
    cp.n_seq_max = 1;
    cp.n_threads = cp.n_threads_batch = 6;
    cp.offload_kqv = cp.op_offload = false;
    cp.type_k = cp.type_v = GGML_TYPE_F16;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    cp.pooling_type = LLAMA_POOLING_TYPE_NONE;
    std::unique_ptr<llama_context,decltype(&llama_free)> ctx(
        llama_init_from_model(model.get(),cp), llama_free);
    need(bool(ctx), "context");
    auto threads = ggml_threadpool_params_default(6);
    std::fill_n(threads.cpumask,6,true);
    threads.strict_cpu = true;
    threads.poll = 0;
    pool.reset(ggml_threadpool_new(&threads));
    need(bool(pool), "threadpool");
    llama_attach_threadpool(ctx.get(),pool.get(),pool.get());
    ctx->set_embeddings_nextn(true,true);
    llama_memory_clear(llama_get_memory(ctx.get()),true);
    llama_token token = -1;
    for (uint32_t i=0; i<steps; ++i) {
        const int size = i ? 1 : n;
        auto *input = i ? &token : ids.data();
        need(!llama_decode(ctx.get(), llama_batch_get_one(input,size)), "decode");
        llama_synchronize(ctx.get());
#ifdef NEO_FIRST_LAYER
        need(calls==i+1,"projection count");
#endif
        const float *h = ctx->get_embeddings_nextn_ith(-1);
        auto finite = [](float x){return std::isfinite(x);};
        need(h && std::all_of(h,h+width,finite), "nonfinite hidden");
        need((cut>0) == guest, "graph selection");
        const auto pos = llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0);
        need(pos == n+int(i)-1, "feedback position");
        uint32_t frame[4] = {i,uint32_t(token),uint32_t(pos),cut};
        write_bytes(frame,sizeof frame);
        write_bytes(h,width*4);
#ifdef NEO_FIRST_LAYER
        if (ablate) { flush(); break; }
#endif
        if (guest) {
            flush();
            read_bytes(&token,4);
        } else {
            const float *scores = llama_get_logits_ith(ctx.get(),-1);
            need(scores && std::all_of(scores,scores+vocab,finite), "nonfinite reference");
            token = llama_token(std::max_element(scores,scores+vocab)-scores);
            write_bytes(scores,4*vocab);
        }
        need(token>=0 && uint32_t(token)<vocab,"token range");
#ifdef NEO_FIRST_LAYER
        if (guest) {
            uint32_t eog=llama_vocab_is_eog(v,token);
            write_bytes(&eog,4); flush();
            if (eog) break;
            continue;
        }
#endif
        std::array<char,1024> piece{};
        int bytes = llama_token_to_piece(v,token,piece.data(),int(piece.size()),0,true);
        need(bytes>=0 && bytes<=int(piece.size()), "token piece");
        uint32_t result[3] = {uint32_t(token),uint32_t(bytes),uint32_t(llama_vocab_is_eog(v,token))};
        write_bytes(result,sizeof result);
        write_bytes(piece.data(),bytes);
        flush();
        if (result[2]) break;
    }
    llama_detach_threadpool(ctx.get());
    return 0;
} catch (const std::exception &e) {
    fprintf(stderr,"NEO decode: %s\n",e.what());
    return 2;
}
