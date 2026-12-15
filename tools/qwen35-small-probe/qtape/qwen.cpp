// Dedicated CatCAS CPU side. Exports model data and post-RMSNorm vectors.
// It cannot supply an F -> G choice. Native logits are withheld until the
// caller has received a sealed-direction vote from the guest.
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
#include <string>
#include <vector>
#include <sys/utsname.h>
#include <unistd.h>

// Keep Debian 13's libm ABI when cross-building on the development host.
extern "C" float catcas_sqrtf(float);
asm(".symver catcas_sqrtf,sqrtf@GLIBC_2.2.5");
extern "C" float __wrap_sqrtf(float x) { return catcas_sqrtf(x); }

using token = llama_token;
using triple = std::array<int32_t, 3>;
constexpr int rows = 384, width = 1024, vocab_size = 248320;
static_assert(sizeof(triple) == 12 && sizeof(token) == 4);

static void need(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}
static void send_bytes(const void *p, size_t n) {
    need(fwrite(p, 1, n, stdout) == n, "output");
}
static void receive(void *p, size_t n) {
    need(fread(p, 1, n, stdin) == n, "truncated request");
}
static void flush() { need(fflush(stdout) == 0, "flush"); }

static std::string encode(const std::string &text) {
    std::string out;
    for (char c : text) {
        if (c == ' ') out += "\xc4\xa0";
        else if (c == '\n') out += "\xc4\x8a";
        else out += c;
    }
    return out;
}

static void vocabulary(const llama_vocab &v) {
    need(v.n_tokens() == vocab_size && v.get_type() == LLAMA_VOCAB_TYPE_BPE &&
         !v.get_ignore_merges(), "wrong vocabulary");
    // Close the fixed lexeme set under substring splits, independent of
    // table permutations, queries, tokenization outcomes or answers.
    std::vector<std::string> lexical = {
        "Copy"," the"," matching"," entry"," from"," current"," table",
        ".\n\n","Table",":\n","Lookup"," ->","\n\n"};
    for (char c = 'A'; c <= 'Z'; ++c) lexical.push_back(std::string(" ") + c);
    for (auto &s : lexical) s = encode(s);
    std::vector<std::pair<int, triple>> keep, extra;
    const auto merges = v.get_bpe_merges();
    for (size_t r = 0; r < merges.size(); ++r) {
        const auto &s = merges[r];
        const size_t split = s.find(' ');
        need(split != std::string::npos, "missing merge");
        const auto a = s.substr(0, split), b = s.substr(split+1), both = a+b;
        bool needed = std::any_of(lexical.begin(), lexical.end(),
            [&](const std::string &w) { return w.find(both) != std::string::npos; });
        if (!needed && extra.size() >= rows) continue;
        triple t{v.text_to_token(a), v.text_to_token(b), v.text_to_token(both)};
        if (*std::min_element(t.begin(), t.end()) < 0) {
            need(!needed, "incomplete grammar");
            continue;
        }
        need(v.find_bpe_rank(a, b) == int(r), "rank disagreement");
        (needed ? keep : extra).emplace_back(int(r), t);
    }
    need(keep.size() <= rows && extra.size() >= rows, "unexpected merge closure");
    uint32_t stats[] = {uint32_t(merges.size()), uint32_t(keep.size())};
    send_bytes(stats, sizeof stats);
    keep.insert(keep.end(), extra.begin(), extra.begin() + (rows - keep.size()));
    std::sort(keep.begin(), keep.end());
    for (const auto &it : keep) send_bytes(it.second.data(), sizeof(triple));
    for (int i = 0; i < 128; ++i) {
        token id = -1;
        if ((i >= 32 && i < 127) || i == 10) {
            id = v.text_to_token(encode(std::string(1, char(i))));
            need(id >= 0, "byte symbol");
        }
        send_bytes(&id, sizeof id);
    }
}

static void run(const char *path, bool lex) {
    utsname system{};
    need(!uname(&system) && !strcmp(system.nodename, "catcas") &&
         getuid() == 1000 && geteuid() == 1000, "expected unprivileged CatCAS worker");
    llama_backend_init();
    struct cleanup { ~cleanup() { llama_backend_free(); } } backend;
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    mp.split_mode = LLAMA_SPLIT_MODE_NONE;
    mp.vocab_only = lex;
    mp.use_extra_bufts = false;
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
        llama_model_load_from_file(path, mp), llama_model_free);
    need(model && model->arch == LLM_ARCH_QWEN35, "wrong architecture");
    // Vocabulary-only loading returns before llama.cpp populates layer geometry.
    if (!lex) need(llama_model_n_layer(model.get()) == 24 &&
                   llama_model_n_embd(model.get()) == width, "wrong dimensions");
    const auto &v = *llama_model_get_vocab(model.get());
    vocabulary(v);
    const std::string symbols = "JKLMABCD";
    std::array<token,8> labels{};
    for (unsigned i = 0; i < symbols.size(); ++i)
        labels[i] = v.text_to_token(encode(std::string(" ") + symbols[i]));
    need(labels == std::array<token,8>{604,710,436,380,357,417,351,414}, "label order");
    if (!lex) {
        const auto *w = model->output;
        need(w && w->type == GGML_TYPE_BF16 && w->ne[0] == width &&
             w->ne[1] == vocab_size && ggml_is_contiguous(w) && !model->output_b, "head shape");
        for (auto label : labels) {
            uint16_t row[width];
            ggml_backend_tensor_get(w, row, size_t(label) * sizeof row, sizeof row);
            send_bytes(row, sizeof row);
        }
    }
    flush();
    std::unique_ptr<ggml_threadpool, decltype(&ggml_threadpool_free)> pool(nullptr, ggml_threadpool_free);
    std::unique_ptr<llama_context, decltype(&llama_free)> ctx(nullptr, llama_free);
    if (!lex) {
        auto cp = llama_context_default_params();
        cp.n_ctx = cp.n_batch = cp.n_ubatch = 256;
        cp.n_seq_max = 1;
        cp.n_threads = cp.n_threads_batch = 6;
        cp.offload_kqv = cp.op_offload = false;
        cp.type_k = cp.type_v = GGML_TYPE_F16;
        cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        cp.pooling_type = LLAMA_POOLING_TYPE_NONE;
        ctx.reset(llama_init_from_model(model.get(), cp));
        need(bool(ctx), "context");
        auto threads = ggml_threadpool_params_default(6);
        std::fill_n(threads.cpumask, 6, true);
        threads.strict_cpu = true;
        threads.poll = 0;
        pool.reset(ggml_threadpool_new(&threads));
        need(bool(pool), "threadpool");
        llama_attach_threadpool(ctx.get(), pool.get(), pool.get());
        ctx->set_embeddings_nextn(true, true);
    }
    for (;;) {
        uint32_t args[3];
        receive(args, sizeof args);
        const unsigned n = args[0], bytes = args[1], stage = args[2];
        if (n == 0) break;
        need(n <= 256 && bytes <= 256 && stage < 2, "invalid query");
        char text[256];
        token ids[256], native[256];
        receive(text, bytes);
        receive(ids, n * sizeof(token));
        int count = llama_tokenize(&v, text, bytes, native, 256, false, false);
        need(count == int(n) && std::equal(ids, ids+n, native), "guest/native token mismatch");
        if (lex) { send_bytes("T", 1); flush(); continue; }
        llama_memory_clear(llama_get_memory(ctx.get()), true);
        // Feed only the guest's actual IDs. There is no replacement route.
        need(!llama_decode(ctx.get(), llama_batch_get_one(ids, int(n))), "decode");
        llama_synchronize(ctx.get());
        const float *hidden = ctx->get_embeddings_nextn_ith(-1);
        const float *logits = llama_get_logits_ith(ctx.get(), -1);
        auto finite = [](float x) { return std::isfinite(x); };
        need(hidden && logits && std::all_of(hidden, hidden+width, finite) &&
             std::all_of(logits, logits+vocab_size, finite), "invalid model output");
        send_bytes(hidden, width * sizeof(float));
        flush();
        uint8_t vote;
        receive(&vote, 1);
        need(vote < 4, "missing guest vote");
        for (unsigned j = 0; j < 4; ++j) send_bytes(logits + labels[stage*4+j], sizeof(float));
        uint32_t top = std::max_element(logits, logits + vocab_size) - logits;
        send_bytes(&top, sizeof top);
        flush();
    }
    if (ctx) llama_detach_threadpool(ctx.get());
}

int main(int argc, char **argv) try {
    need(argc == 3 && (!strcmp(argv[2], "lex") || !strcmp(argv[2], "live")), "model [lex|live]");
    run(argv[1], !strcmp(argv[2], "lex"));
    return 0;
} catch (const std::exception &e) {
    fprintf(stderr, "NEO: %s\n", e.what());
    return 1;
}
