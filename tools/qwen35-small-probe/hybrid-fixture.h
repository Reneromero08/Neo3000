#pragma once

#include "llama-batch.h"
#include "llama-context.h"
#include "llama-memory-hybrid.h"
#include "llama-model.h"

#include <stdexcept>

namespace neo_fixture {

// Empty metadata only. The test never opens a GGUF, initializes a tokenizer,
// constructs an inference context or evaluates a graph.
struct test_geometry final : llama_model_base {
    test_geometry() : llama_model_base(llama_model_params{}) {
        hparams.n_layer_all = 24;
        hparams.set_recr_pattern(4);
        hparams.n_head_arr.fill(1);
        hparams.n_head_kv_arr.fill(1);
        hparams.n_embd_head_k_full = hparams.n_embd_head_v_full = 8;
        hparams.ssm_d_inner = 8;
        hparams.ssm_d_state = 4;
        hparams.ssm_d_conv = 2;
    }
    void load_arch_hparams(llama_model_loader &) override { throw std::logic_error("test fixture"); }
    void load_arch_tensors(llama_model_loader &) override { throw std::logic_error("test fixture"); }
    std::unique_ptr<llm_graph_context> build_arch_graph(const llm_graph_params &) const override {
        throw std::logic_error("test fixture");
    }
};

struct hybrid {
    test_geometry geometry;
    llama_memory_hybrid memory{geometry, GGML_TYPE_F16, GGML_TYPE_F16, false, 32, 8,
                               0, LLAMA_SWA_TYPE_NONE, GGML_TYPE_F32, GGML_TYPE_F32,
                               3, 3, 0, false, true};

    void occupy(int sequence, int start, int n) {
        llama_batch_allocr allocator(1);
        auto batch = allocator.ubatch_reserve(n, 1);
        batch.seq_id_unq[0] = sequence;
        for (int i = 0; i < n; ++i) {
            batch.pos[i] = start + i;
            batch.n_seq_id[i] = 1;
            batch.seq_id[i] = batch.seq_id_unq;
        }
        const auto slot = memory.get_mem_attn()->find_slot(batch, false);
        if (slot.empty() || !memory.get_mem_recr()->find_slot(batch)) {
            throw std::runtime_error("synthetic placement failed");
        }
        memory.get_mem_attn()->apply_ubatch(slot, batch);
    }
};

} // namespace neo_fixture
