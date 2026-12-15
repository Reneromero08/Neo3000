// Isolated CPU probe. Forward one continuous observation at a time.
// The graph cut compiled with this worker removes the vocabulary projection.
#include "llama.h"
#include "ggml-cpu.h"
#include "llama-model.h"
#include "llama-context.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <sys/utsname.h>
#include <unistd.h>

extern "C" float catcas_sqrtf(float);
asm(".symver catcas_sqrtf,sqrtf@GLIBC_2.2.5");
extern "C" float __wrap_sqrtf(float x) { return catcas_sqrtf(x); }

static unsigned cuts = 0;
extern "C" bool neo_end_at_hidden() { ++cuts; return true; }

namespace {
constexpr int64_t size = 1516744736;
constexpr size_t block = 1u << 20;
constexpr unsigned width = 1024;
void require(bool ok, const char *reason) {
    if (!ok) throw std::runtime_error(reason);
}

// glibc FILE cookie. The model loader gets a seekable view over a pipe.
// Only the controller can open the indexed archive. No file fallback.
struct Source {
    int64_t pos = 0;
    bool error = false;
    uint64_t requests = 0;

    static int seek(void *opaque, off64_t *offset, int origin) {
        Source &s = *static_cast<Source *>(opaque);
        int64_t base = origin == SEEK_SET ? 0 : origin == SEEK_CUR ? s.pos :
                       origin == SEEK_END ? size : -1;
        if (base < 0 || *offset < -base || *offset > size-base) return -1;
        *offset = s.pos = base + *offset;
        return 0;
    }
    static ssize_t read(void *opaque, char *buf, size_t n) {
        Source &s = *static_cast<Source *>(opaque);
        if (s.error) return -1;
        n = std::min({n, block, size_t(size-s.pos)});
        if (!n) return 0;
        uint32_t request[] = {uint32_t(s.pos), uint32_t(n)};
        if (++s.requests > 200000 || fwrite(request, 1, 8, stdout) != 8 ||
            fflush(stdout) || fread(buf, 1, n, stdin) != n) {
            s.error = true;
            return -1;
        }
        s.pos += n;
        return n;
    }
};
bool finite(const float *x) {
    return std::all_of(x,x+width,[](float f){return std::isfinite(f);});
}
}

int main(int argc, char **argv) try {
    Source source;
    if (argc == 2 && !strcmp(argv[1],"--check")) {
        off64_t k = -1;
        require(Source::seek(&source,&k,SEEK_END)==0 && k==size-1, "seek");
        k = 2;
        require(Source::seek(&source,&k,SEEK_CUR)<0, "bound");
        return 0;
    }
    utsname os{};
    require(!uname(&os) && !strcmp(os.nodename,"catcas") && getuid()==1000 && geteuid()==1000,"host");
    const bool packed = argc==2 && !strcmp(argv[1],"holo");
    require(packed || (argc==2 && !strcmp(argv[1],"dense")), "mode");
    llama_backend_init();
    struct backend { ~backend(){llama_backend_free();} } cleanup;
    auto mp = llama_model_default_params();
    mp.n_gpu_layers=0;
    mp.split_mode=LLAMA_SPLIT_MODE_NONE;
    mp.use_extra_bufts=false;
    mp.use_mmap=false;
    mp.use_direct_io=false;
    std::array<char,65536> buf{};
    auto close_file=[](FILE *f){ fclose(f); };
    std::unique_ptr<FILE,decltype(close_file)> fp(packed ?
        fopencookie(&source, "rb", {Source::read,nullptr,Source::seek,nullptr}) :
        fopen("models/Qwen3.5-0.8B-BF16.gguf","rb"),close_file);
    require(fp && !setvbuf(fp.get(),buf.data(),_IOFBF,buf.size()),"stream");
    std::unique_ptr<llama_model,decltype(&llama_model_free)> model(
        llama_model_load_from_file_ptr(fp.get(),mp),llama_model_free);
    require(model && !source.error && (!packed || source.requests) &&
            model->arch==LLM_ARCH_QWEN35 && llama_model_n_layer(model.get())==24 &&
            llama_model_n_embd(model.get())==width,"model");
    fp.reset();
    auto cp=llama_context_default_params();
    cp.n_ctx=cp.n_batch=cp.n_ubatch=64;
    cp.n_seq_max=1;
    cp.n_threads=cp.n_threads_batch=6;
    cp.offload_kqv=cp.op_offload=false;
    cp.type_k=cp.type_v=GGML_TYPE_F16;
    cp.pooling_type=LLAMA_POOLING_TYPE_NONE;
    cp.flash_attn_type=LLAMA_FLASH_ATTN_TYPE_ENABLED;
    // A dedicated pool keeps CatCAS's six workers on distinct CPUs.
    // The default pool can put five spinning helpers on two housekeeping cores.
    auto tp = ggml_threadpool_params_default(6);
    std::fill_n(tp.cpumask, 6, true);
    tp.strict_cpu = true;
    tp.poll = 0;
    std::unique_ptr<ggml_threadpool, decltype(&ggml_threadpool_free)> pool(
        ggml_threadpool_new(&tp), ggml_threadpool_free);
    require(bool(pool), "threadpool");
    std::unique_ptr<llama_context,decltype(&llama_free)> ctx(
        llama_init_from_model(model.get(),cp),llama_free);
    require(bool(ctx),"context");
    llama_attach_threadpool(ctx.get(),pool.get(),pool.get());
    ctx->set_embeddings_nextn(true,true);
    uint32_t ready[2]={0xffffffff,width};
    require(fwrite(ready,1,8,stdout)==8 && !fflush(stdout),"ready");
    for (unsigned i=0; i<=2048; ++i) {
        uint32_t command;
        require(fread(&command,4,1,stdin)==1,"request");
        if (command==0) {
            llama_detach_threadpool(ctx.get());
            return 0;
        }
        std::array<float,width> x;
        require(command==width && i<2048 && fread(x.data(),4,width,stdin)==width &&
                finite(x.data()),"input");
        llama_memory_clear(llama_get_memory(ctx.get()),true);
        llama_batch batch{};
        batch.n_tokens=1;
        batch.embd=x.data();
        int8_t output=1;
        batch.logits=&output;
        require(!llama_decode(ctx.get(),batch),"decode");
        llama_synchronize(ctx.get());
        const float *h=ctx->get_embeddings_nextn_ith(-1);
        require(cuts && h && finite(h) && llama_memory_seq_pos_max(llama_get_memory(ctx.get()),0)==0,
                "hidden");
        require(fwrite(h,4,width,stdout)==width && !fflush(stdout),"reply");
    }
    return 4;
} catch (const std::exception &e) {
    fprintf(stderr,"latent: %s\n",e.what());
    return 3;
}
