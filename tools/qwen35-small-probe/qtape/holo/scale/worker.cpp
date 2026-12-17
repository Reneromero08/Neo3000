// Opt-in CatCAS study. The text and continuous paths run in separate processes.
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

namespace {
constexpr int rows=800, train=500, views=2;
int width, skip, skipped, cuts;
bool text_mode;
ggml_tensor *taps[3];
void check(bool ok, const char *what) {
    if (!ok) throw std::runtime_error(what);
}
template<typename T> void emit(const T *p, size_t n) {
    check(fwrite(p,sizeof(T),n,stdout)==n,"write");
}
}
bool scale_skip(int layer) {
    if (layer!=skip) return false;
    ++skipped;
    return true;
}
bool scale_hidden() {
    if (text_mode) return false;
    ++cuts;
    return true;
}
void scale_tap(int layer, ggml_tensor *t) {
    if (text_mode || skip) return;
    int i = layer==6 ? 0 : layer==12 ? 1 : layer==24 ? 2 : -1;
    if (i>=0) {
        ggml_set_output(t);
        taps[i]=t;
    }
}

static void language(llama_context *ctx, const llama_vocab *v) {
    const int vocab=llama_vocab_n_tokens(v);
    check(vocab>100000 && vocab<300000,"vocab");
    for (int doc=0; doc<4; ++doc) {
        char line[2048];
        check(fgets(line,sizeof(line),stdin) && strchr(line,'\n'),"passage");
        llama_token ids[192];
        int n=llama_tokenize(v,line,int(strlen(line))-1,ids,192,false,false);
        check(n>20 && n<=192,"text size");
        llama_memory_clear(llama_get_memory(ctx),true);
        llama_batch b{};
        std::array<int8_t,192> all{};
        all.fill(1);
        b.n_tokens=n-1;
        b.token=ids;
        b.logits=all.data();
        check(llama_decode(ctx,b)==0,"text decode");
        llama_synchronize(ctx);
        check(!skipped && !cuts,"text graph");
        printf("%d %d %d",doc,n,ids[0]);
        for (int i=1; i<n; ++i) {
            const float *p=llama_get_logits_ith(ctx,i-1);
            check(p && ids[i]>=0 && ids[i]<vocab,"target");
            double high=*std::max_element(p,p+vocab), sum=0;
            for (int k=0;k<vocab;++k) sum+=std::exp(double(p[k])-high);
            double loss=(high-double(p[ids[i]]))+std::log(sum);
            check(std::isfinite(loss) && loss>=0,"loss");
            printf(" %d %.17g",ids[i],loss);
        }
        printf("\n");
        fflush(stdout);
    }
    check(getchar()==EOF,"extra passage");
}

static void continuous(llama_context *ctx, std::vector<float> &input) {
    auto run=[&](int row) {
        llama_memory_clear(llama_get_memory(ctx),true);
        llama_batch b{};
        llama_pos axes[4]={0,0,0,0};
        int8_t last=1;
        b.n_tokens=1;
        b.pos=axes;
        b.embd=input.data()+row*width;
        b.logits=&last;
        check(llama_decode(ctx,b)==0,"continuous decode");
        llama_synchronize(ctx);
        const float *h=ctx->get_embeddings_nextn_ith(-1);
        check(h && cuts>0 && (skipped>0)==(skip!=0) &&
              llama_memory_seq_pos_max(llama_get_memory(ctx),0)==0,"graph");
        std::vector<float> result;
        auto add=[&](const float *p) {
            check(p && std::all_of(p,p+width,[](float x){return std::isfinite(x);}),"nonfinite");
            result.insert(result.end(),p,p+width);
        };
        if (!skip) for (auto *t:taps) {
            check(t && t->type==GGML_TYPE_F32 && ggml_is_contiguous(t) &&
                  ggml_nelements(t)==width && t->data,"tap");
            add(ggml_get_data_f32(t));
        }
        add(h);
        return result;
    };
    auto a=run(0), b=run(1), again=run(0);
    check(!memcmp(a.data(),again.data(),a.size()*4) && a!=b,"A/B/A");
    for (int v=0;v<views;++v) {
        for (int j=skip ? train : 0;j<rows;++j) {
            auto y=run(v*rows+j);
            emit(y.data(),y.size());
            if ((j+1)%100==0) {
                check(!fflush(stdout),"flush");
                fprintf(stderr,"scale skip=%d view=%d rows=%d\n",skip,v,j+1);
            }
        }
    }
}

int main(int argc,char **argv) try {
    utsname os{};
    check(!uname(&os) && !strcmp(os.nodename,"catcas") && getuid()==1000 && geteuid()==1000,"host");
    check(argc==3,"args");
    bool small=!strcmp(argv[1],"08");
    check(small || !strcmp(argv[1],"2"),"size");
    width=small ? 1024 : 2048;
    text_mode=!strcmp(argv[2],"text");
    check(text_mode || !strcmp(argv[2],"digits"),"mode");
    llama_backend_init();
    struct backend { ~backend(){llama_backend_free();} } cleanup;
    auto mp=llama_model_default_params();
    mp.n_gpu_layers=0;
    mp.split_mode=LLAMA_SPLIT_MODE_NONE;
    mp.use_extra_bufts=mp.use_mmap=mp.use_direct_io=false;
    auto file=small?"models/Qwen3.5-0.8B-BF16.gguf":"models/Qwen3.5-2B-BF16.gguf";
    std::unique_ptr<llama_model,decltype(&llama_model_free)> model(
        llama_model_load_from_file(file,mp),llama_model_free);
    check(model && model->arch==LLM_ARCH_QWEN35 && model->hparams.n_layer()==24 &&
          llama_model_n_embd(model.get())==width && model->hparams.n_pos_per_embd()==4,"model");
    auto tp=ggml_threadpool_params_default(6);
    std::fill_n(tp.cpumask,6,true);
    tp.strict_cpu=true;
    tp.poll=0;
    std::unique_ptr<ggml_threadpool,decltype(&ggml_threadpool_free)> pool(
        ggml_threadpool_new(&tp),ggml_threadpool_free);
    check(bool(pool),"pool");
    std::vector<float> input;
    if (!text_mode) {
        input.resize(views*rows*width);
        check(fread(input.data(),4,input.size(),stdin)==input.size() && getchar()==EOF,"input");
    }
    for (int block:{0,13,21}) {
        skip=block;
        cuts=skipped=0;
        std::fill_n(taps,3,nullptr);
        auto cp=llama_context_default_params();
        cp.n_ctx=cp.n_batch=cp.n_ubatch=text_mode?256:64;
        cp.n_seq_max=1;
        cp.n_threads=cp.n_threads_batch=6;
        cp.offload_kqv=cp.op_offload=false;
        cp.type_k=cp.type_v=GGML_TYPE_F16;
        cp.pooling_type=LLAMA_POOLING_TYPE_NONE;
        cp.flash_attn_type=LLAMA_FLASH_ATTN_TYPE_ENABLED;
        std::unique_ptr<llama_context,decltype(&llama_free)> ctx(llama_init_from_model(model.get(),cp),llama_free);
        check(bool(ctx),"context");
        llama_attach_threadpool(ctx.get(),pool.get(),pool.get());
        if (text_mode) language(ctx.get(),llama_model_get_vocab(model.get()));
        else {
            ctx->set_embeddings_nextn(true,true);
            continuous(ctx.get(),input);
        }
        llama_detach_threadpool(ctx.get());
        if (text_mode) break;
    }
    return fflush(stdout)==0?0:4;
} catch (const std::exception &e) {
    fprintf(stderr,"scale: %s\n",e.what());
    return 3;
}
