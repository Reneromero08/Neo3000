#include "arg.h"
#include "common.h"
#include "llama.h"
#include "llama-context.h"
#include "llama-memory-hybrid.h"
#include "llama-model.h"
#include "log.h"
#include "recurrent-carrier-evidence.h"

#include "ggml-backend.h"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using json = nlohmann::ordered_json;

namespace {

struct terminal_numeric_error : public std::runtime_error {
    explicit terminal_numeric_error(json diagnostic)
        : std::runtime_error("terminal logits are not finite"),
          diagnostic(std::move(diagnostic)) {
    }

    json diagnostic;
};

struct recurrent_receipt {
    uint64_t fnv1a64 = UINT64_C(1469598103934665603);
    uint64_t transferred_bytes = 0;
    uint64_t peak_host_work_bytes = 0;
    uint64_t nonzero_bytes = 0;
    int32_t physical_row = -1;
    llama_pos position = -1;
};

struct recurrent_zero_metrics {
    uint64_t logical_row_bytes = 0;
    uint64_t backend_write_bytes = 0;
    uint64_t tensor_visits = 0;
    int32_t physical_row = -1;
};

struct route_config {
    std::string name;
    std::string f_source;
    bool fixed_attention = true;
    bool zero_recurrent_after_source = false;
    bool mutate_feedback = false;
};

struct route_accounting {
    uint64_t input_tokens = 0;
    uint64_t projected_outputs = 0;
    uint64_t feedback_tokens = 0;
    uint64_t attention_rows_evicted = 0;
    uint64_t maximum_attention_rows = 0;
    uint64_t logical_attention_score_pairs = 0;
    uint64_t logical_attention_score_pairs_all_layers = 0;
    double decode_wall_ms = 0.0;
};

static void print_usage(int, char ** argv) {
    LOG("\nusage:\n\n  %s -m MODEL -f SPEC.json -o RESULT.json\n\n", argv[0]);
}

static void fnv_update(uint64_t & hash, const void * data, size_t size) {
    const auto * bytes = static_cast<const uint8_t *>(data);
    for (size_t i = 0; i < size; ++i) {
        hash ^= bytes[i];
        hash *= UINT64_C(1099511628211);
    }
}

static void fnv_mix_u64(uint64_t & hash, uint64_t value) {
    fnv_update(hash, &value, sizeof(value));
}

static std::string hex64(uint64_t value) {
    std::ostringstream stream;
    stream << std::hex << std::setfill('0') << std::setw(16) << value;
    return stream.str();
}

static llama_memory_hybrid * require_hybrid(llama_context * ctx) {
    auto * hybrid = dynamic_cast<llama_memory_hybrid *>(ctx->get_memory());
    if (!hybrid) {
        throw std::runtime_error("rolling probe requires hybrid attention/recurrent memory");
    }
    return hybrid;
}

static uint64_t backing_id(llama_context * ctx, bool recurrent) {
    auto * hybrid = require_hybrid(ctx);
    std::set<ggml_backend_buffer_t> buffers;
    if (recurrent) {
        auto * memory = hybrid->get_mem_recr();
        for (ggml_tensor * tensor : memory->r_l) {
            if (tensor && tensor->buffer) {
                buffers.insert(tensor->buffer);
            }
        }
        for (ggml_tensor * tensor : memory->s_l) {
            if (tensor && tensor->buffer) {
                buffers.insert(tensor->buffer);
            }
        }
    } else {
        auto * memory = hybrid->get_mem_attn();
        for (uint32_t layer : memory->get_layer_ids()) {
            for (ggml_tensor * tensor : {
                    memory->get_k_storage(static_cast<int32_t>(layer)),
                    memory->get_v_storage(static_cast<int32_t>(layer))}) {
                if (tensor && tensor->buffer) {
                    buffers.insert(tensor->buffer);
                }
            }
        }
    }
    uint64_t hash = UINT64_C(1469598103934665603);
    for (ggml_backend_buffer_t buffer : buffers) {
        fnv_mix_u64(hash, reinterpret_cast<uintptr_t>(buffer));
        fnv_mix_u64(hash, ggml_backend_buffer_get_size(buffer));
    }
    return hash;
}

static uint64_t active_allocation_bytes(llama_context * ctx) {
    auto * hybrid = require_hybrid(ctx);
    std::set<ggml_backend_buffer_t> buffers;
    auto * attention = hybrid->get_mem_attn();
    for (uint32_t layer : attention->get_layer_ids()) {
        for (ggml_tensor * tensor : {
                attention->get_k_storage(static_cast<int32_t>(layer)),
                attention->get_v_storage(static_cast<int32_t>(layer))}) {
            if (tensor && tensor->buffer) {
                buffers.insert(tensor->buffer);
            }
        }
    }
    auto * recurrent = hybrid->get_mem_recr();
    for (ggml_tensor * tensor : recurrent->r_l) {
        if (tensor && tensor->buffer) {
            buffers.insert(tensor->buffer);
        }
    }
    for (ggml_tensor * tensor : recurrent->s_l) {
        if (tensor && tensor->buffer) {
            buffers.insert(tensor->buffer);
        }
    }
    uint64_t bytes = 0;
    for (ggml_backend_buffer_t buffer : buffers) {
        bytes += ggml_backend_buffer_get_size(buffer);
    }
    return bytes;
}

static uint64_t attention_logical_bytes_per_row(llama_context * ctx) {
    auto * attention = require_hybrid(ctx)->get_mem_attn();
    uint64_t bytes = 0;
    for (uint32_t layer : attention->get_layer_ids()) {
        for (ggml_tensor * tensor : {
                attention->get_k_storage(static_cast<int32_t>(layer)),
                attention->get_v_storage(static_cast<int32_t>(layer))}) {
            if (tensor) {
                if (tensor->ne[1] <= 0 || ggml_nbytes(tensor) % tensor->ne[1] != 0) {
                    throw std::runtime_error("attention tensor is not row-divisible");
                }
                bytes += ggml_nbytes(tensor) / static_cast<uint64_t>(tensor->ne[1]);
            }
        }
    }
    return bytes;
}

static std::vector<llama_token> tokenize(
        const llama_vocab * vocab,
        const std::string & text,
        bool add_special) {
    auto tokens = common_tokenize(vocab, text, add_special, true);
    if (tokens.empty() && !text.empty()) {
        throw std::runtime_error("nonempty text tokenized to zero tokens");
    }
    return tokens;
}

static std::vector<llama_token> candidate_tokens(
        const llama_vocab * vocab,
        const std::vector<std::string> & labels) {
    if (labels.size() != 4) {
        throw std::runtime_error("rolling probe requires four labels");
    }
    std::vector<llama_token> result;
    for (const auto & label : labels) {
        auto tokens = common_tokenize(vocab, label, false, false);
        if (tokens.size() != 1) {
            throw std::runtime_error("candidate label is not exactly one token: " + label);
        }
        result.push_back(tokens[0]);
    }
    return result;
}

static size_t attention_row_count(
        llama_kv_cache * attention,
        llama_seq_id seq_id) {
    const llama_pos minimum = attention->seq_pos_min(seq_id);
    const llama_pos maximum = attention->seq_pos_max(seq_id);
    if (minimum < 0 || maximum < minimum) {
        return 0;
    }
    size_t count = 0;
    for (llama_pos position = minimum; position <= maximum; ++position) {
        uint32_t cell = 0;
        count += attention->seq_attention_cell_identity(seq_id, position, &cell);
    }
    return count;
}

static void cap_attention_before_decode(
        llama_kv_cache * attention,
        llama_seq_id seq_id,
        size_t incoming_tokens,
        size_t maximum_rows,
        route_accounting & accounting) {
    if (incoming_tokens > maximum_rows) {
        throw std::runtime_error("one decode batch exceeds fixed attention capacity");
    }
    size_t count = attention_row_count(attention, seq_id);
    while (count + incoming_tokens > maximum_rows) {
        const llama_pos minimum = attention->seq_pos_min(seq_id);
        if (minimum < 0 || !attention->seq_rm(seq_id, minimum, minimum + 1)) {
            throw std::runtime_error("failed to evict oldest attention row");
        }
        ++accounting.attention_rows_evicted;
        count = attention_row_count(attention, seq_id);
    }
}

static double decode_tokens(
        llama_context * ctx,
        const std::vector<llama_token> & tokens,
        llama_pos start_position,
        llama_seq_id seq_id,
        bool terminal,
        bool fixed_attention,
        size_t maximum_attention_rows,
        size_t attention_layers,
        route_accounting & accounting) {
    if (tokens.empty()) {
        return 0.0;
    }
    auto * attention = require_hybrid(ctx)->get_mem_attn();
    if (fixed_attention) {
        cap_attention_before_decode(
            attention, seq_id, tokens.size(), maximum_attention_rows, accounting);
    }
    const size_t prior_rows = attention_row_count(attention, seq_id);
    const uint64_t n = tokens.size();
    const uint64_t pairs = prior_rows * n + n * (n + 1) / 2;
    accounting.logical_attention_score_pairs += pairs;
    accounting.logical_attention_score_pairs_all_layers += pairs * attention_layers;

    auto batch = llama_batch_init(static_cast<int32_t>(tokens.size()), 0, 1);
    for (size_t i = 0; i < tokens.size(); ++i) {
        common_batch_add(
            batch,
            tokens[i],
            start_position + static_cast<llama_pos>(i),
            {seq_id},
            terminal && i + 1 == tokens.size());
    }
    const auto started = std::chrono::steady_clock::now();
    const int status = llama_decode(ctx, batch);
    llama_batch_free(batch);
    if (status != 0) {
        throw std::runtime_error("llama_decode failed with status " + std::to_string(status));
    }
    llama_synchronize(ctx);
    const auto finished = std::chrono::steady_clock::now();
    const double wall_ms =
        std::chrono::duration<double, std::milli>(finished - started).count();
    accounting.decode_wall_ms += wall_ms;
    accounting.input_tokens += tokens.size();
    const size_t rows = attention_row_count(attention, seq_id);
    accounting.maximum_attention_rows = std::max<uint64_t>(
        accounting.maximum_attention_rows, rows);
    if (fixed_attention && rows > maximum_attention_rows) {
        throw std::runtime_error("fixed attention residency exceeded after decode");
    }
    return wall_ms;
}

static recurrent_receipt hash_recurrent_row(
        llama_context * ctx,
        llama_seq_id seq_id) {
    llama_synchronize(ctx);
    auto * recurrent = require_hybrid(ctx)->get_mem_recr();
    if (seq_id < 0 || static_cast<size_t>(seq_id) >= recurrent->cells.size()) {
        throw std::runtime_error("recurrent receipt sequence is invalid");
    }
    const int32_t tail = recurrent->cells.at(seq_id).tail;
    if (tail < 0 ||
        static_cast<size_t>(tail) >= recurrent->cells.size() ||
        !recurrent->cells.at(tail).has_seq_id(seq_id)) {
        throw std::runtime_error("recurrent receipt has no live tail");
    }
    const auto & cell = recurrent->cells.at(tail);
    const int32_t row = cell.src >= 0 ? cell.src : tail;
    const uint32_t row_count = recurrent->size * (1 + recurrent->n_rs_seq);
    if (row < 0 || static_cast<uint32_t>(row) >= row_count) {
        throw std::runtime_error("recurrent receipt physical row is invalid");
    }

    recurrent_receipt result;
    result.physical_row = row;
    result.position = cell.pos;
    const size_t chunk_capacity = 1024 * 1024;
    for (size_t layer = 0; layer < recurrent->r_l.size(); ++layer) {
        for (size_t kind = 0; kind < 2; ++kind) {
            ggml_tensor * tensor = kind == 0 ? recurrent->r_l[layer] : recurrent->s_l[layer];
            if (!tensor) {
                continue;
            }
            if (row_count == 0 || ggml_nbytes(tensor) % row_count != 0) {
                throw std::runtime_error("recurrent tensor is not row-divisible");
            }
            const size_t row_bytes = ggml_nbytes(tensor) / row_count;
            std::vector<uint8_t> work(std::min(chunk_capacity, row_bytes));
            fnv_mix_u64(result.fnv1a64, layer);
            fnv_mix_u64(result.fnv1a64, kind);
            fnv_mix_u64(result.fnv1a64, row_bytes);
            for (size_t offset = 0; offset < row_bytes; offset += work.size()) {
                const size_t size = std::min(work.size(), row_bytes - offset);
                ggml_backend_tensor_get(
                    tensor,
                    work.data(),
                    static_cast<size_t>(row) * row_bytes + offset,
                    size);
                fnv_update(result.fnv1a64, work.data(), size);
                result.nonzero_bytes += std::count_if(
                    work.begin(), work.begin() + size,
                    [](uint8_t byte) { return byte != 0; });
                result.transferred_bytes += size;
            }
            result.peak_host_work_bytes = std::max<uint64_t>(
                result.peak_host_work_bytes, work.size());
        }
    }
    return result;
}

static recurrent_zero_metrics zero_recurrent_row(
        llama_context * ctx,
        llama_seq_id seq_id) {
    auto * recurrent = require_hybrid(ctx)->get_mem_recr();
    if (seq_id < 0 || static_cast<size_t>(seq_id) >= recurrent->cells.size()) {
        throw std::runtime_error("recurrent-zero sequence is invalid");
    }
    const int32_t tail = recurrent->cells.at(seq_id).tail;
    if (tail < 0 ||
        static_cast<size_t>(tail) >= recurrent->cells.size() ||
        !recurrent->cells.at(tail).has_seq_id(seq_id)) {
        throw std::runtime_error("recurrent-zero control has no live tail");
    }
    const auto & cell = recurrent->cells.at(tail);
    const int32_t row = cell.src >= 0 ? cell.src : tail;
    const uint32_t row_count = recurrent->size * (1 + recurrent->n_rs_seq);
    if (row < 0 || static_cast<uint32_t>(row) >= row_count) {
        throw std::runtime_error("recurrent-zero physical row is invalid");
    }

    recurrent_zero_metrics result;
    result.physical_row = row;
    const auto zero = [&](ggml_tensor * tensor) {
        if (!tensor) {
            return;
        }
        if (!tensor->buffer || row_count == 0 ||
            ggml_nbytes(tensor) % row_count != 0) {
            throw std::runtime_error("recurrent-zero tensor is not row-divisible");
        }
        const size_t row_bytes = ggml_nbytes(tensor) / row_count;
        ggml_backend_tensor_memset(
            tensor, 0, static_cast<size_t>(row) * row_bytes, row_bytes);
        result.logical_row_bytes += row_bytes;
        result.backend_write_bytes += row_bytes;
        ++result.tensor_visits;
    };
    for (size_t layer = 0; layer < recurrent->r_l.size(); ++layer) {
        zero(recurrent->r_l[layer]);
        zero(recurrent->s_l[layer]);
    }
    if (result.tensor_visits == 0) {
        throw std::runtime_error("recurrent-zero control visited no tensors");
    }
    llama_synchronize(ctx);
    return result;
}

static json receipt_json(const recurrent_receipt & receipt) {
    return {
        {"fnv1a64", hex64(receipt.fnv1a64)},
        {"physical_row", receipt.physical_row},
        {"position", receipt.position},
        {"d2h_bytes", receipt.transferred_bytes},
        {"peak_host_work_bytes", receipt.peak_host_work_bytes},
        {"nonzero_bytes", receipt.nonzero_bytes},
    };
}

static json terminal_boundary(
        llama_context * ctx,
        const llama_vocab * vocab,
        const std::vector<llama_token> & candidates,
        const std::vector<std::string> & labels,
        const std::string & route,
        const json & phase,
        llama_pos position,
        size_t query_tokens,
        size_t attention_rows) {
    const float * logits = llama_get_logits_ith(ctx, -1);
    if (!logits) {
        throw std::runtime_error("terminal query produced no logits");
    }
    const size_t n_vocab = static_cast<size_t>(llama_vocab_n_tokens(vocab));
    const auto numeric = neo3000::evidence::analyze_terminal_logits(
        logits, n_vocab, candidates);
    if (!numeric.valid()) {
        json safe_logits = json::array();
        for (float value : numeric.candidate_logits) {
            safe_logits.push_back(std::isfinite(value) ? json(value) : json(nullptr));
        }
        throw terminal_numeric_error({
            {"record_type", "terminal_numeric_failure"},
            {"route", route},
            {"phase", phase.at("id")},
            {"terminal_numeric_state", numeric.state},
            {"nonfinite_count", numeric.nonfinite_count},
            {"first_nonfinite_position",
                numeric.first_nonfinite_position.has_value()
                    ? json(*numeric.first_nonfinite_position)
                    : json(nullptr)},
            {"candidate_nonfinite_count", numeric.candidate_nonfinite_count},
            {"candidate_logits", safe_logits},
            {"candidate_argmax", nullptr},
            {"candidate_softmax", nullptr},
            {"full_logits_fnv1a64", nullptr},
            {"route_valid", false},
        });
    }
    uint64_t full_hash = UINT64_C(1469598103934665603);
    fnv_update(full_hash, logits, n_vocab * sizeof(float));
    json candidate_logits = json::array();
    json candidate_softmax = json::array();
    for (float value : numeric.candidate_logits) {
        candidate_logits.push_back(value);
    }
    for (double value : numeric.candidate_softmax) {
        candidate_softmax.push_back(value);
    }
    return {
        {"phase", phase.at("id")},
        {"route", route},
        {"expected", phase.at("expected")},
        {"position", position},
        {"query_tokens", query_tokens},
        {"attention_rows", attention_rows},
        {"terminal_numeric_state", numeric.state},
        {"nonfinite_count", 0},
        {"candidate_nonfinite_count", 0},
        {"candidate_logits", candidate_logits},
        {"candidate_softmax", candidate_softmax},
        {"candidate_argmax", labels.at(*numeric.argmax_index)},
        {"candidate_argmax_index", *numeric.argmax_index},
        {"full_logits_fnv1a64", hex64(full_hash)},
        {"route_valid", true},
    };
}

static void require_exact_keys(
        const json & object,
        const std::set<std::string> & allowed,
        const std::string & scope) {
    if (!object.is_object()) {
        throw std::runtime_error(scope + " must be an object");
    }
    for (const auto & [key, _] : object.items()) {
        if (!allowed.count(key)) {
            throw std::runtime_error("unknown " + scope + " field: " + key);
        }
    }
    for (const auto & key : allowed) {
        if (!object.contains(key)) {
            throw std::runtime_error("missing " + scope + " field: " + key);
        }
    }
}

static void validate_spec(const json & spec) {
    const std::set<std::string> allowed = {
        "schema_version", "id", "experiment_id", "description",
        "mechanism", "predecessor_evidence", "expected_model_arch",
        "expected_model_sha256", "expected_model_bytes", "candidate_labels", "maximum_attention_rows",
        "initial_attention_rows_after_source", "prefix", "f_primary",
        "f_presentation_reordered", "f_relation_mutated", "source_closure",
        "phases", "unrelated", "routes", "compact_classical_baseline",
        "acceptance_law", "restoration_class", "claim_ceiling"
    };
    for (const auto & [key, _] : spec.items()) {
        if (!allowed.count(key)) {
            throw std::runtime_error("unknown rolling scientific field: " + key);
        }
    }
    const json frozen_routes = {
        "full_history_primary",
        "rolling_primary",
        "rolling_recurrent_zero",
        "rolling_relation_mutated",
        "rolling_presentation_reordered",
        "rolling_feedback_mutated",
    };
    if (spec.at("schema_version").get<int>() != 1 ||
        spec.at("mechanism").get<std::string>() !=
            "ROLLING_RECURRENT_FIXED_ATTENTION" ||
        spec.at("expected_model_arch").get<std::string>() != "qwen35moe" ||
        spec.at("candidate_labels").size() != 4 ||
        spec.at("phases").size() != 4 ||
        spec.at("routes") != frozen_routes) {
        throw std::runtime_error("rolling mechanism identity or geometry changed");
    }
    const size_t maximum = spec.at("maximum_attention_rows").get<size_t>();
    const size_t initial =
        spec.at("initial_attention_rows_after_source").get<size_t>();
    if (maximum == 0 || initial > maximum) {
        throw std::runtime_error("rolling attention bounds are invalid");
    }
    require_exact_keys(spec.at("predecessor_evidence"),
        {"path", "bytes", "sha256", "classification"}, "predecessor evidence");
    require_exact_keys(spec.at("unrelated"),
        {"source", "prompt", "expected"}, "unrelated control");
    require_exact_keys(spec.at("compact_classical_baseline"),
        {"description", "maximum_logical_relation_pairs",
         "fresh_relation_updates_per_phase", "representation_advantage_over_candidate",
         "candidate_advantage_claimed"}, "compact classical baseline");
    require_exact_keys(spec.at("acceptance_law"),
        {"full_history_correct", "rolling_correct", "relation_mutated_correct",
         "presentation_reordered_matches", "recurrent_zero_matches_maximum",
         "feedback_mutation_matches_maximum", "feedback_state_changes",
         "physical_recurrent_row_stable", "all_source_attention_rows_evicted",
         "maximum_attention_rows", "unrelated_post_close_useful"}, "acceptance law");
    for (const auto & phase : spec.at("phases")) {
        require_exact_keys(phase,
            {"id", "prompt", "feedback_suffix", "expected", "expected_mutated"},
            "phase");
    }
}

static json run_route(
        llama_context * ctx,
        const llama_vocab * vocab,
        const json & spec,
        const std::vector<llama_token> & candidates,
        const std::vector<std::string> & labels,
        const route_config & config,
        uint64_t expected_recurrent_backing,
        uint64_t expected_attention_backing) {
    auto * hybrid = require_hybrid(ctx);
    auto * attention = hybrid->get_mem_attn();
    auto * recurrent = hybrid->get_mem_recr();
    llama_memory_clear(llama_get_memory(ctx), true);
    llama_synchronize(ctx);

    const size_t maximum_rows = spec.at("maximum_attention_rows").get<size_t>();
    const size_t initial_rows =
        spec.at("initial_attention_rows_after_source").get<size_t>();
    const size_t attention_layers = attention->get_layer_ids().size();
    route_accounting accounting;
    llama_pos position = 0;
    bool first = true;
    const auto decode_text = [&](const std::string & text, bool terminal) {
        auto tokens = tokenize(vocab, text, first);
        first = false;
        const double wall_ms = decode_tokens(
            ctx,
            tokens,
            position,
            0,
            terminal,
            config.fixed_attention,
            maximum_rows,
            attention_layers,
            accounting);
        position += static_cast<llama_pos>(tokens.size());
        return std::pair<std::vector<llama_token>, double>(std::move(tokens), wall_ms);
    };

    decode_text(spec.at("prefix").get<std::string>(), false);
    decode_text(config.f_source, false);
    decode_text(spec.at("source_closure").get<std::string>(), false);
    if (config.fixed_attention) {
        cap_attention_before_decode(attention, 0, 0, initial_rows, accounting);
    }
    const size_t source_attention_rows = attention_row_count(attention, 0);
    accounting.maximum_attention_rows = std::max<uint64_t>(
        accounting.maximum_attention_rows, source_attention_rows);
    const auto source_before_ablation = hash_recurrent_row(ctx, 0);

    json zero_receipt = nullptr;
    if (config.zero_recurrent_after_source) {
        const auto metrics = zero_recurrent_row(ctx, 0);
        const auto zero_hash = hash_recurrent_row(ctx, 0);
        if (zero_hash.nonzero_bytes != 0 ||
            zero_hash.physical_row != metrics.physical_row) {
            throw std::runtime_error("recurrent-zero readback did not prove zero payload");
        }
        zero_receipt = {
            {"logical_row_bytes", metrics.logical_row_bytes},
            {"backend_write_bytes", metrics.backend_write_bytes},
            {"tensor_visits", metrics.tensor_visits},
            {"physical_row", metrics.physical_row},
            {"hash_after", receipt_json(zero_hash)},
        };
    }

    json records = json::array();
    json recurrent_receipts = json::array();
    std::vector<std::string> outputs;
    size_t correct = 0;
    size_t feedback_state_changes = 0;
    int32_t physical_row = -1;
    bool physical_row_stable = true;
    for (const auto & phase : spec.at("phases")) {
        auto [query_tokens, query_wall_ms] =
            decode_text(phase.at("prompt").get<std::string>(), true);
        const auto before_feedback = hash_recurrent_row(ctx, 0);
        if (physical_row < 0) {
            physical_row = before_feedback.physical_row;
        }
        physical_row_stable =
            physical_row_stable && before_feedback.physical_row == physical_row;
        json boundary = terminal_boundary(
            ctx,
            vocab,
            candidates,
            labels,
            config.name,
            phase,
            position - 1,
            query_tokens.size(),
            attention_row_count(attention, 0));
        const std::string scored_expected = phase.at(
            config.name == "rolling_relation_mutated"
                ? "expected_mutated"
                : "expected").get<std::string>();
        boundary["expected"] = scored_expected;
        const size_t actual_index = boundary.at("candidate_argmax_index").get<size_t>();
        const std::string actual = labels.at(actual_index);
        outputs.push_back(actual);
        correct += actual == scored_expected;
        ++accounting.projected_outputs;

        size_t feedback_index = actual_index;
        if (config.mutate_feedback) {
            feedback_index = (feedback_index + 1) % labels.size();
        }
        std::vector<llama_token> feedback = {candidates.at(feedback_index)};
        auto suffix = tokenize(
            vocab, phase.at("feedback_suffix").get<std::string>(), false);
        feedback.insert(feedback.end(), suffix.begin(), suffix.end());
        decode_tokens(
            ctx,
            feedback,
            position,
            0,
            false,
            config.fixed_attention,
            maximum_rows,
            attention_layers,
            accounting);
        position += static_cast<llama_pos>(feedback.size());
        accounting.feedback_tokens += feedback.size();
        const auto after_feedback = hash_recurrent_row(ctx, 0);
        physical_row_stable =
            physical_row_stable && after_feedback.physical_row == physical_row;
        feedback_state_changes +=
            before_feedback.fnv1a64 != after_feedback.fnv1a64;
        boundary["feedback_token"] = labels.at(feedback_index);
        boundary["feedback_mutated"] = config.mutate_feedback;
        boundary["query_wall_ms"] = query_wall_ms;
        boundary["recurrent_before_feedback"] = receipt_json(before_feedback);
        boundary["recurrent_after_feedback"] = receipt_json(after_feedback);
        records.push_back(boundary);
        recurrent_receipts.push_back({
            {"phase", phase.at("id")},
            {"before_feedback", receipt_json(before_feedback)},
            {"after_feedback", receipt_json(after_feedback)},
        });
    }

    const size_t final_attention_rows = attention_row_count(attention, 0);
    const auto final_recurrent = hash_recurrent_row(ctx, 0);
    const llama_pos final_attention_min = attention->seq_pos_min(0);
    const llama_pos final_attention_max = attention->seq_pos_max(0);
    const llama_pos final_recurrent_position = recurrent->seq_pos_max(0);
    llama_memory_clear(llama_get_memory(ctx), true);
    llama_synchronize(ctx);
    const bool closed =
        attention->seq_pos_max(0) == -1 && recurrent->seq_pos_max(0) == -1;
    const bool backing_stable =
        backing_id(ctx, true) == expected_recurrent_backing &&
        backing_id(ctx, false) == expected_attention_backing;
    if (!closed || !backing_stable) {
        throw std::runtime_error("route closure or active backing invariant failed");
    }

    return {
        {"route", config.name},
        {"fixed_attention", config.fixed_attention},
        {"recurrent_zero_after_source", config.zero_recurrent_after_source},
        {"feedback_mutated", config.mutate_feedback},
        {"outputs", outputs},
        {"correct", correct},
        {"comparisons", spec.at("phases").size()},
        {"source_attention_rows_after_close", source_attention_rows},
        {"maximum_attention_rows", accounting.maximum_attention_rows},
        {"final_attention_rows", final_attention_rows},
        {"final_attention_min_position", final_attention_min},
        {"final_attention_max_position", final_attention_max},
        {"final_recurrent_position", final_recurrent_position},
        {"physical_recurrent_row", physical_row},
        {"physical_recurrent_row_stable", physical_row_stable},
        {"source_recurrent_before_ablation", receipt_json(source_before_ablation)},
        {"recurrent_zero_receipt", zero_receipt},
        {"final_recurrent", receipt_json(final_recurrent)},
        {"feedback_state_changes", feedback_state_changes},
        {"records", records},
        {"recurrent_receipts", recurrent_receipts},
        {"resource_accounting", {
            {"input_tokens", accounting.input_tokens},
            {"projected_outputs", accounting.projected_outputs},
            {"feedback_tokens", accounting.feedback_tokens},
            {"attention_rows_evicted", accounting.attention_rows_evicted},
            {"logical_attention_score_pairs", accounting.logical_attention_score_pairs},
            {"logical_attention_score_pairs_all_layers",
                accounting.logical_attention_score_pairs_all_layers},
            {"decode_wall_ms", accounting.decode_wall_ms},
        }},
        {"all_state_closed", closed},
        {"active_backings_stable", backing_stable},
    };
}

static std::vector<std::string> outputs(const json & route) {
    return route.at("outputs").get<std::vector<std::string>>();
}

} // namespace

int main(int argc, char ** argv) {
    common_params params;
    params.escape = false;
    params.warmup = false;
    common_init();
    if (!common_params_parse(argc, argv, params, LLAMA_EXAMPLE_RESULTS, print_usage)) {
        return 1;
    }
    if (params.prompt_file.empty() || params.out_file.empty()) {
        print_usage(argc, argv);
        return 1;
    }

    json spec;
    try {
        std::ifstream stream(params.prompt_file);
        if (!stream) {
            throw std::runtime_error("failed to open rolling spec");
        }
        stream >> spec;
        if (std::filesystem::exists(params.out_file)) {
            throw std::runtime_error("terminal result already exists; model contact refused");
        }
        validate_spec(spec);
        if (!std::filesystem::exists(params.model.path) ||
            std::filesystem::file_size(params.model.path) !=
                spec.at("expected_model_bytes").get<uint64_t>()) {
            throw std::runtime_error("model byte identity differs from the frozen spec");
        }
        neo3000::evidence::verify_declared_predecessor(
            spec,
            std::filesystem::path(params.prompt_file).parent_path() /
                "predecessor-evidence-locks.json");
    } catch (const std::exception & error) {
        LOG_ERR("rolling precontact admission failed: %s\n", error.what());
        return 1;
    }
    if (const char * preflight = std::getenv("NEO3000_ROLLING_PREFLIGHT_ONLY")) {
        if (std::string(preflight) != "1") {
            LOG_ERR("NEO3000_ROLLING_PREFLIGHT_ONLY must be exactly 1 when set\n");
            return 1;
        }
        LOG_INF("rolling precontact admission passed; model initialization skipped\n");
        return 0;
    }

    params.kv_unified = true;
    llama_backend_init();
    llama_numa_init(params.numa);
    bool scientific_contact_started = false;
    std::string contact_stage = "model_initialization";
    int exit_code = 1;
    try {
        auto initialized = common_init_from_params(params);
        llama_model * model = initialized->model();
        llama_context * ctx = initialized->context();
        if (!model || !ctx || model->arch != LLM_ARCH_QWEN35MOE) {
            throw std::runtime_error("rolling probe requires Agents-A1 qwen35moe");
        }
        auto * hybrid = require_hybrid(ctx);
        if (hybrid->get_mem_recr()->n_rs_seq != 0 ||
            hybrid->get_mem_attn()->get_n_stream() != 1) {
            throw std::runtime_error("rolling probe requires one attention stream and n_rs_seq=0");
        }
        const llama_vocab * vocab = llama_model_get_vocab(model);
        const auto labels =
            spec.at("candidate_labels").get<std::vector<std::string>>();
        const auto candidates = candidate_tokens(vocab, labels);
        if (const char * geometry = std::getenv("NEO3000_ROLLING_TOKEN_GEOMETRY_ONLY")) {
            if (std::string(geometry) != "1") {
                throw std::runtime_error(
                    "NEO3000_ROLLING_TOKEN_GEOMETRY_ONLY must be exactly 1 when set");
            }
            const size_t maximum_rows =
                spec.at("maximum_attention_rows").get<size_t>();
            json counts = {
                {"prefix", tokenize(vocab, spec.at("prefix").get<std::string>(), true).size()},
                {"f_primary", tokenize(vocab, spec.at("f_primary").get<std::string>(), false).size()},
                {"f_presentation_reordered",
                    tokenize(vocab, spec.at("f_presentation_reordered").get<std::string>(), false).size()},
                {"f_relation_mutated",
                    tokenize(vocab, spec.at("f_relation_mutated").get<std::string>(), false).size()},
                {"source_closure",
                    tokenize(vocab, spec.at("source_closure").get<std::string>(), false).size()},
                {"unrelated_source",
                    tokenize(vocab, spec.at("unrelated").at("source").get<std::string>(), true).size()},
                {"unrelated_prompt",
                    tokenize(vocab, spec.at("unrelated").at("prompt").get<std::string>(), false).size()},
            };
            for (const auto & phase : spec.at("phases")) {
                counts[phase.at("id").get<std::string>() + ":prompt"] =
                    tokenize(vocab, phase.at("prompt").get<std::string>(), false).size();
                counts[phase.at("id").get<std::string>() + ":feedback_suffix"] =
                    1 + tokenize(vocab, phase.at("feedback_suffix").get<std::string>(), false).size();
            }
            for (const auto & [field, count] : counts.items()) {
                if (count.get<size_t>() > maximum_rows) {
                    throw std::runtime_error(
                        "token geometry exceeds the fixed attention bound: " + field);
                }
            }
            LOG_INF("rolling token geometry passed without decode: %s\n",
                counts.dump().c_str());
            initialized.reset();
            llama_backend_free();
            return 0;
        }
        const uint64_t recurrent_backing = backing_id(ctx, true);
        const uint64_t attention_backing = backing_id(ctx, false);
        if (recurrent_backing == 0 || attention_backing == 0) {
            throw std::runtime_error("active backing identity is zero");
        }

        const std::vector<route_config> configs = {
            {"full_history_primary", spec.at("f_primary").get<std::string>(), false, false, false},
            {"rolling_primary", spec.at("f_primary").get<std::string>(), true, false, false},
            {"rolling_recurrent_zero", spec.at("f_primary").get<std::string>(), true, true, false},
            {"rolling_relation_mutated", spec.at("f_relation_mutated").get<std::string>(), true, false, false},
            {"rolling_presentation_reordered", spec.at("f_presentation_reordered").get<std::string>(), true, false, false},
            {"rolling_feedback_mutated", spec.at("f_primary").get<std::string>(), true, false, true},
        };
        json routes = json::object();
        for (const auto & config : configs) {
            contact_stage = config.name;
            scientific_contact_started = true;
            routes[config.name] = run_route(
                ctx,
                vocab,
                spec,
                candidates,
                labels,
                config,
                recurrent_backing,
                attention_backing);
        }

        contact_stage = "post_close_unrelated_reuse";
        llama_memory_clear(llama_get_memory(ctx), true);
        llama_synchronize(ctx);
        route_accounting unrelated_accounting;
        llama_pos unrelated_position = 0;
        const auto unrelated_source = tokenize(
            vocab, spec.at("unrelated").at("source"), true);
        decode_tokens(
            ctx, unrelated_source, unrelated_position, 0, false, true,
            spec.at("maximum_attention_rows").get<size_t>(),
            hybrid->get_mem_attn()->get_layer_ids().size(), unrelated_accounting);
        unrelated_position += unrelated_source.size();
        const auto unrelated_query = tokenize(
            vocab, spec.at("unrelated").at("prompt"), false);
        decode_tokens(
            ctx, unrelated_query, unrelated_position, 0, true, true,
            spec.at("maximum_attention_rows").get<size_t>(),
            hybrid->get_mem_attn()->get_layer_ids().size(), unrelated_accounting);
        json unrelated_phase = {
            {"id", "unrelated-arithmetic"},
            {"expected", spec.at("unrelated").at("expected")},
        };
        json unrelated = terminal_boundary(
            ctx, vocab, candidates, labels, "post_close_unrelated",
            unrelated_phase, unrelated_position + unrelated_query.size() - 1,
            unrelated_query.size(), attention_row_count(hybrid->get_mem_attn(), 0));
        const bool unrelated_useful =
            unrelated.at("candidate_argmax") == spec.at("unrelated").at("expected");
        llama_memory_clear(llama_get_memory(ctx), true);
        llama_synchronize(ctx);

        const auto full = outputs(routes.at("full_history_primary"));
        const auto rolling = outputs(routes.at("rolling_primary"));
        const auto zero = outputs(routes.at("rolling_recurrent_zero"));
        const auto mutated = outputs(routes.at("rolling_relation_mutated"));
        const auto reordered = outputs(routes.at("rolling_presentation_reordered"));
        const auto feedback_mutated = outputs(routes.at("rolling_feedback_mutated"));
        std::vector<std::string> expected;
        std::vector<std::string> expected_mutated;
        for (const auto & phase : spec.at("phases")) {
            expected.push_back(phase.at("expected"));
            expected_mutated.push_back(phase.at("expected_mutated"));
        }
        size_t zero_matches = 0;
        size_t feedback_matches = 0;
        for (size_t i = 0; i < rolling.size(); ++i) {
            zero_matches += zero[i] == rolling[i];
            feedback_matches += feedback_mutated[i] == rolling[i];
        }
        bool all_routes_closed = true;
        bool all_backings_stable = true;
        bool all_rows_stable = true;
        bool all_rolling_source_attention_evicted = true;
        for (const auto & [_, route] : routes.items()) {
            all_routes_closed =
                all_routes_closed && route.at("all_state_closed").get<bool>();
            all_backings_stable =
                all_backings_stable && route.at("active_backings_stable").get<bool>();
            all_rows_stable =
                all_rows_stable && route.at("physical_recurrent_row_stable").get<bool>();
            if (route.at("fixed_attention").get<bool>()) {
                all_rolling_source_attention_evicted =
                    all_rolling_source_attention_evicted &&
                    route.at("source_attention_rows_after_close").get<size_t>() == 0;
            }
        }
        const auto & law = spec.at("acceptance_law");
        const bool accepted =
            full == expected &&
            rolling == expected &&
            mutated == expected_mutated &&
            reordered == rolling &&
            zero_matches <= law.at("recurrent_zero_matches_maximum").get<size_t>() &&
            feedback_matches <= law.at("feedback_mutation_matches_maximum").get<size_t>() &&
            routes.at("rolling_primary").at("maximum_attention_rows").get<size_t>() <=
                spec.at("maximum_attention_rows").get<size_t>() &&
            routes.at("rolling_primary").at("feedback_state_changes").get<size_t>() ==
                spec.at("phases").size() &&
            all_routes_closed &&
            all_backings_stable &&
            all_rows_stable &&
            all_rolling_source_attention_evicted &&
            unrelated_useful;

        const uint64_t attention_row_bytes = attention_logical_bytes_per_row(ctx);
        json result = {
            {"schema_version", 1},
            {"experiment_id", spec.at("experiment_id")},
            {"spec_id", spec.at("id")},
            {"mechanism", spec.at("mechanism")},
            {"model", {
                {"architecture", "qwen35moe"},
                {"expected_sha256", spec.at("expected_model_sha256")},
                {"expected_bytes", spec.at("expected_model_bytes")},
                {"context_size", llama_n_ctx(ctx)},
            }},
            {"runtime_binding", {
                {"executable_path", std::filesystem::absolute(argv[0]).string()},
                {"executable_bytes", std::filesystem::file_size(argv[0])},
                {"executable_sha256", neo3000::evidence::sha256_file(argv[0])},
            }},
            {"summary", {
                {"full_history_outputs", full},
                {"rolling_outputs", rolling},
                {"recurrent_zero_outputs", zero},
                {"relation_mutated_outputs", mutated},
                {"presentation_reordered_outputs", reordered},
                {"feedback_mutated_outputs", feedback_mutated},
                {"recurrent_zero_matches", zero_matches},
                {"feedback_mutation_matches", feedback_matches},
                {"all_routes_closed", all_routes_closed},
                {"all_active_backings_stable", all_backings_stable},
                {"all_physical_recurrent_rows_stable", all_rows_stable},
                {"all_rolling_source_attention_evicted",
                    all_rolling_source_attention_evicted},
                {"unrelated_useful_after_close", unrelated_useful},
                {"accepted", accepted},
            }},
            {"carrier", {
                {"recurrent_backing_id", hex64(recurrent_backing)},
                {"attention_backing_id", hex64(attention_backing)},
                {"active_hybrid_backend_allocation_bytes", active_allocation_bytes(ctx)},
                {"attention_logical_bytes_per_row", attention_row_bytes},
                {"maximum_attention_rows", spec.at("maximum_attention_rows")},
                {"maximum_attention_logical_payload_bytes",
                    attention_row_bytes * spec.at("maximum_attention_rows").get<uint64_t>()},
                {"same_active_backings_all_routes", true},
                {"restoration_class", spec.at("restoration_class")},
                {"closure", "ZERO_AND_METADATA_CLEAR_AFTER_EACH_ROUTE"},
            }},
            {"compact_classical_baseline", spec.at("compact_classical_baseline")},
            {"routes", routes},
            {"unrelated", unrelated},
            {"verdict", accepted ? "accept" : "reject"},
            {"claim_ceiling", spec.at("claim_ceiling")},
        };
        const auto receipt = neo3000::evidence::atomic_write_text(
            params.out_file, result.dump(2) + '\n');
        LOG_INF("atomically wrote %s (%zu bytes, sha256=%s)\n",
            receipt.path.c_str(), receipt.bytes, receipt.sha256.c_str());
        exit_code = accepted ? 0 : 2;
    } catch (const terminal_numeric_error & error) {
        json invalid = {
            {"schema_version", 1},
            {"experiment_id", spec.value("experiment_id", "unknown")},
            {"spec_id", spec.value("id", "unknown")},
            {"verdict", "invalid"},
            {"classification", "TERMINAL_NUMERIC_INVALIDATION"},
            {"diagnostic", error.diagnostic},
        };
        try {
            neo3000::evidence::atomic_write_text(
                params.out_file, invalid.dump(2) + '\n');
        } catch (...) {
        }
        exit_code = 1;
    } catch (const std::exception & error) {
        LOG_ERR("rolling recurrent probe failed: %s\n", error.what());
        if (scientific_contact_started) {
            json invalid = {
                {"schema_version", 1},
                {"experiment_id", spec.value("experiment_id", "unknown")},
                {"spec_id", spec.value("id", "unknown")},
                {"verdict", "invalid"},
                {"classification", "POST_CONTACT_EXECUTION_FAILURE"},
                {"failure_stage", contact_stage},
                {"error", error.what()},
            };
            try {
                const auto failure_receipt = neo3000::evidence::atomic_write_text(
                    params.out_file, invalid.dump(2) + '\n');
                LOG_ERR("committed failure evidence %s (%zu bytes, sha256=%s)\n",
                    failure_receipt.path.c_str(),
                    failure_receipt.bytes,
                    failure_receipt.sha256.c_str());
            } catch (const std::exception & persistence_error) {
                LOG_ERR("failed to persist post-contact failure: %s\n",
                    persistence_error.what());
            }
        }
        exit_code = 1;
    }
    llama_backend_free();
    return exit_code;
}
