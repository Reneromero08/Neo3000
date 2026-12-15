// Standalone Linux CPU calibration for pinned dense Qwen3.5 text GGUFs.
#include "llama.h"
#include "llama-context.h"
#include "llama-memory-hybrid.h"
#include "llama-model.h"
#include "recurrent-carrier-evidence.h"
#include "hybrid-fixture.h"
#include "adaptive.h"
#ifdef NEO_CATCAS
#include "ggml-alloc.h"
#include "ggml-cpu.h"
#include <sched.h>
#include <spawn.h>
#include <sys/socket.h>
#include <sys/wait.h>
#endif

#include <openssl/evp.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

#ifdef NEO_CATCAS
// The build host defaults to sqrtf@GLIBC_2.43. Target Debian 13's
// original x86-64 libm ABI without changing model arithmetic.
extern "C" float catcas_sqrtf(float);
asm(".symver catcas_sqrtf,sqrtf@GLIBC_2.2.5");
extern "C" float __wrap_sqrtf(float x) { return catcas_sqrtf(x); }
#endif

namespace {
namespace evidence = neo3000::evidence;
using json = evidence::json;
using tokens = std::vector<llama_token>;

void require(bool ok, const std::string & why) {
    if (!ok) {
        throw std::runtime_error(why);
    }
}

struct digest {
    std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> ctx{EVP_MD_CTX_new(), EVP_MD_CTX_free};
    digest() {
        require(ctx && EVP_DigestInit_ex(ctx.get(), EVP_sha256(), nullptr) == 1, "SHA-256 init failed");
    }
    void update(const void * p, size_t bytes) {
        require(EVP_DigestUpdate(ctx.get(), p, bytes) == 1, "SHA-256 update failed");
    }
    std::string finish() {
        unsigned char bytes[32];
        require(EVP_DigestFinal_ex(ctx.get(), bytes, nullptr) == 1, "SHA-256 final failed");
        std::string hex;
        for (auto b : bytes) {
            hex += "0123456789abcdef"[b >> 4];
            hex += "0123456789abcdef"[b & 15];
        }
        return hex;
    }
};

struct profile {
    const char * name;
    uint64_t bytes;
    const char * sha;
    int32_t width;
    uint32_t max_mib;
    uint32_t high_mib;
};

constexpr profile pilot{"0.8b", 1516744736, "cedf89af31c9041b601fa58303285bc46d99c51baee1b13f5e919626ca526ee5",
                        1024, 3072, 2560};
constexpr profile reference{"2b", 3775709216, "dc11be2ca4519954a3e4b013ef59497b5522209987d67891851113eda89619f1",
                            2048, 6144, 5120};

const profile & select_profile(const std::string & name) {
    if (name == pilot.name) return pilot;
    if (name == reference.name) return reference;
    throw std::runtime_error("unsupported model variant");
}
constexpr int max_tokens = 256;
#ifdef NEO_CATCAS
constexpr int threads = 6;
#else
constexpr int threads = 2;
#endif

// Refuse a bare model invocation, including a direct invocation of this binary.
void verify_group(const profile & spec) {
    std::string group;
    std::getline(std::ifstream("/proc/self/cgroup"), group);
    require(group.rfind("0::/", 0) == 0 && group.find("..") == std::string::npos,
            "expected unified cgroup v2");
    const std::filesystem::path path("/sys/fs/cgroup" + group.substr(3));
    const std::string name = path.filename().string();
    require(name.size() == 48 && name.rfind("neo-q35-", 0) == 0 && path.extension() == ".service" &&
            name.find_first_not_of("0123456789abcdef", 8) == 40,
            "run via scripts/qwen35_small.py");
    auto check = [&](const char * name, const std::string & expected) {
        std::string actual;
        std::getline(std::ifstream(path / name), actual);
        require(actual == expected, std::string("missing or unexpected cgroup limit: ") + name);
    };
    check("memory.max", std::to_string(uint64_t(spec.max_mib) << 20));
    check("memory.high", std::to_string(uint64_t(spec.high_mib) << 20));
    check("memory.swap.max", "0");
    check("memory.oom.group", "1");
    check("pids.max", "48");
    check("cpu.max", "200000 100000");
    const auto parent = getppid();
    require(parent > 1 && prctl(PR_SET_PDEATHSIG, SIGKILL) == 0 && getppid() == parent,
            "cannot bind to supervisor lifetime");
    std::string supervisor;
    std::getline(std::ifstream("/proc/" + std::to_string(parent) + "/cgroup"), supervisor);
    require(supervisor == group, "missing in-group supervisor");
}

// The older evidence helper builds two whole-file buffers. Here verification
// and the future model load share one open regular file, with bounded reads.
using file_ptr = std::unique_ptr<FILE, int (*)(FILE *)>;
file_ptr verified_file(const char * path, const profile & spec) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    require(fd >= 0, "cannot open model");
    file_ptr file(fdopen(fd, "rb"), fclose);
    if (!file) {
        close(fd);
        throw std::runtime_error("fdopen failed");
    }
    struct stat st{};
    require(!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_size == int64_t(spec.bytes),
            "wrong GGUF size or type");
    digest sha;
    std::vector<uint8_t> block(1024 * 1024);
    uint64_t left = spec.bytes;
    while (left) {
        const size_t n = std::min<uint64_t>(block.size(), left);
        require(fread(block.data(), 1, n, file.get()) == n, "short GGUF read");
        sha.update(block.data(), n);
        left -= n;
    }
    require(sha.finish() == spec.sha && fgetc(file.get()) == EOF && feof(file.get()),
            "GGUF digest mismatch");
    require(fseek(file.get(), 0, SEEK_SET) == 0, "cannot rewind GGUF");
    return file;
}

struct example {
    std::string name;
    std::string source;
    std::string answer;
    bool incomplete;
};

// Input construction is shared, but the fidelity experiment never invokes
// the composition scorer or reads the previous model's predictions.
template<class Emit>
void visit_inputs(Emit emit) {
    auto add = [&](const std::string & name, const std::string & f, const std::string & g,
                   bool reverse = false, bool hide_f = false, bool hide_g = false) {
        const std::string items = hide_f ? "PQRS" : "EFGH";
        const std::string vaults = hide_g ? "TUVN" : "JKLM";
        std::string source = "<|im_start|>system\nFollow only the explicit links.<|im_end|>\n"
                             "<|im_start|>user\nF:";
        for (int i = 0; i < 4; ++i) {
            const int j = reverse ? 3 - i : i;
            source += " Item " + items.substr(j, 1) + " maps to vault " + f.substr(j, 1) + ".";
        }
        source += "\nG:";
        for (int i = 0; i < 4; ++i) {
            const int j = reverse ? 3 - i : i;
            source += " Vault " + vaults.substr(j, 1) + " has code " + g.substr(j, 1) + ".";
        }
        source += "\nThe evidence source is now closed.<|im_end|>\n"
                  "<|im_start|>assistant\nAcknowledged.<|im_end|>\n";
        emit(name, source, f, g, hide_f || hide_g);
    };
    add("joint",      "LJMK", "BCAD");
    add("changed_f",  "KMJL", "BCAD");
    add("changed_g",  "LJMK", "CDBA");
    add("reordered",  "LJMK", "BCAD", true);
    add("missing_f",  "LJMK", "BCAD", false, true);
    add("missing_g",  "LJMK", "BCAD", false, false, true);
}

std::vector<example> panel() {
    std::vector<example> result;
    visit_inputs([&](const std::string & name, const std::string & source,
                     const std::string & f, const std::string & g, bool incomplete) {
        std::string answer;
        for (const char vault : f) answer += g.at(vault - 'J');
        result.push_back({name, source, answer, incomplete});
    });
    return result;
}

int matches(const std::string & lhs, const std::string & rhs) {
    require(lhs.size() == 4 && rhs.size() == 4, "incomplete panel");
    int count = 0;
    for (int i = 0; i < 4; ++i) count += lhs[i] == rhs[i];
    return count;
}

bool passes(const std::vector<example> & cases, const json & routes) {
    for (const auto & ex : cases) {
        const int n = matches(ex.answer, routes.at(ex.name).at("answers").get<std::string>());
        if (ex.incomplete ? n > 1 : n != 4) return false;
    }
    return true;
}

tokens tokenize(const llama_vocab * vocab, const std::string & text, bool source, bool special = true) {
    tokens out(max_tokens);
    const int n = llama_tokenize(vocab, text.c_str(), int32_t(text.size()), out.data(),
                                 int32_t(out.size()), source, special);
    require(n > 0 && n <= max_tokens, "token budget or tokenizer failure");
    out.resize(n);
    return out;
}

void decode(llama_context * ctx, const tokens & ids, int start, int seq, bool final) {
    const int n = int(ids.size());
    require(n > 0 && n <= max_tokens && start + n <= 512, "sequence exceeds calibration budget");
    llama_batch batch = llama_batch_init(n, 0, 1);
    batch.n_tokens = n;
    for (int i = 0; i < n; ++i) {
        batch.token[i] = ids[i];
        batch.pos[i] = start + i;
        batch.n_seq_id[i] = 1;
        batch.seq_id[i][0] = seq;
        batch.logits[i] = final && i + 1 == n;
    }
    const int status = llama_decode(ctx, batch);
    llama_batch_free(batch);
    require(status == 0, "decode failed");
    llama_synchronize(ctx);
}

enum class retention { full, last, zero, none };

struct reader {
    llama_context * ctx = nullptr;
    llama_memory_t memory;
    llama_kv_cache * kv;
    llama_memory_recurrent * rec;
    const llama_vocab * vocab = nullptr;
    tokens labels;
    std::array<tokens, 4> questions;
    std::set<ggml_backend_buffer_t> buffers;

    explicit reader(llama_memory_t mem) : memory(mem) {
        auto * hybrid = dynamic_cast<llama_memory_hybrid *>(memory);
        require(hybrid != nullptr, "require hybrid KV");
        kv = hybrid->get_mem_attn();
        rec = hybrid->get_mem_recr();
        require(rec->n_rs_seq == 0 && rec->size && kv->get_n_stream() == 1 &&
                kv->get_layer_ids().size() == 6, "unexpected dense hybrid geometry");
        buffers = backing();
    }

    reader(llama_context * context, const llama_vocab * vocabulary) : reader(llama_get_memory(context)) {
        ctx = context;
        vocab = vocabulary;
        require(ctx->get_cparams().flash_attn, "require non-transposed hybrid KV");
        for (int i = 0; i < 4; ++i) {
            auto id = tokenize(vocab, std::string(1, char('A' + i)), false, false);
            require(id.size() == 1, "label is not one token");
            labels.push_back(id.front());
            questions[i] = tokenize(vocab, std::string("<|im_start|>user\nWhich code belongs to Item ") +
                    char('E' + i) + " through the explicit links? Reply only A, B, C, or D.<|im_end|>\n"
                    "<|im_start|>assistant\n", false);
        }
        require(std::set<int>(labels.begin(), labels.end()).size() == 4, "aliased labels");
    }

    std::set<ggml_backend_buffer_t> backing() const {
        std::set<ggml_backend_buffer_t> result;
        auto add = [&](ggml_tensor * t) {
            if (!t) return;
            require(t->buffer && ggml_backend_buffer_is_host(t->buffer) && t->data, "non-host memory");
            result.insert(t->buffer);
        };
        for (auto layer : kv->get_layer_ids()) {
            add(kv->get_k_storage(layer));
            add(kv->get_v_storage(layer));
        }
        for (auto * t : rec->r_l) add(t);
        for (auto * t : rec->s_l) add(t);
        require(!result.empty(), "no active memory");
        return result;
    }

    void closed(int seq) const {
        require(kv->seq_pos_max(seq) == -1 && rec->seq_pos_max(seq) == -1, "sequence still owned");
    }

    void close(int seq) const {
        require(llama_memory_seq_rm(memory, seq, -1, -1), "sequence close failed");
        if (ctx) llama_synchronize(ctx);
        closed(seq);
    }

    template<class Visit>
    void visit_kv(uint32_t slot, Visit visit) const {
        for (auto layer : kv->get_layer_ids()) {
            for (auto * t : {kv->get_k_storage(layer), kv->get_v_storage(layer)}) {
                require(t && ggml_is_contiguous(t) && slot < t->ne[1] && t->ne[2] == 1,
                        "unsupported KV layout");
                visit(static_cast<uint8_t *>(t->data) + slot * t->nb[1], t->nb[1]);
            }
        }
    }

    // After eviction only the last row of sequence 1 is eligible. An exchange
    // is its own inverse. No imports, K/V allocation or pointer replacement.
    uint32_t transfer(int last, std::vector<uint8_t> & loan, bool exchange) const {
        if (ctx) llama_synchronize(ctx);
        closed(0);
        closed(2);
        uint32_t slot = 0;
        require(backing() == buffers && kv->seq_pos_min(1) == last && kv->seq_pos_max(1) == last &&
                kv->seq_attention_cell_identity(1, last, &slot), "expected one owned final row");
        size_t total = 0;
        visit_kv(slot, [&](uint8_t *, size_t length) { total += length; });
        require(total > 0 && loan.size() == total, "wrong loan size");
        size_t offset = 0;
        visit_kv(slot, [&](uint8_t * data, size_t length) {
            if (exchange) std::swap_ranges(data, data + length, loan.data() + offset);
            else std::memcpy(loan.data() + offset, data, length);
            offset += length;
        });
        return slot;
    }

    // Hash actual CPU storage, excluding evicted cells. A zero-content control
    // keeps the token position, ownership, recurrent bytes and row count fixed.
    json receipt(int last, int rows, bool erase = false) const {
        if (ctx) llama_synchronize(ctx);
        require(backing() == buffers, "hybrid allocation changed");
        const auto tail = rec->cells.at(1).tail;
        require(tail >= 0, "missing recurrent state");
        const auto & cell = rec->cells.at(tail);
        const int row = cell.src < 0 ? tail : cell.src;
        require(cell.has_seq_id(1) && cell.pos == last && uint32_t(row) < rec->size, "bad recurrent row");
        digest recurrent, attention;
        size_t rec_bytes = 0, kv_bytes = 0;
        auto read = [&](ggml_tensor * t) {
            if (!t) return;
            require(ggml_is_contiguous(t) && ggml_nbytes(t) % rec->size == 0, "bad recurrent stride");
            const size_t n = ggml_nbytes(t) / rec->size;
            recurrent.update(static_cast<uint8_t *>(t->data) + row * n, n);
            rec_bytes += n;
        };
        for (auto * t : rec->r_l) read(t);
        for (auto * t : rec->s_l) read(t);
        require(rec_bytes > 0, "empty recurrence");
        require(kv->seq_pos_max(1) == (rows ? last : -1), "bad KV tail");
        for (int pos = 0; pos <= last; ++pos) {
            uint32_t slot = 0;
            const bool retained = kv->seq_attention_cell_identity(1, pos, &slot);
            require(retained == (pos > last - rows), "wrong retained position");
            if (!retained) continue;
            visit_kv(slot, [&](uint8_t * data, size_t length) {
                if (erase) std::memset(data, 0, length);
                attention.update(data, length);
                kv_bytes += length;
            });
        }
        return {{"kv_rows", rows}, {"kv_bytes", kv_bytes}, {"kv_sha256", attention.finish()},
                {"recurrent_row", row}, {"recurrent_bytes", rec_bytes},
                {"recurrent_sha256", recurrent.finish()}};
    }

    json retain(int n, retention mode, json & original) const {
        require(kv->seq_pos_max(0) == n - 1 && rec->seq_pos_max(0) == n - 1,
                "missing source tail");
        llama_memory_seq_cp(memory, 0, 1, -1, -1);
        close(0);
        original = receipt(n - 1, n);
        if (mode == retention::full) return original;
        const int rows = mode == retention::none ? 0 : 1;
        require(kv->seq_rm(1, 0, n - rows), "eviction failed");
        const auto retained = receipt(n - 1, rows, mode == retention::zero);
        require(original.at("recurrent_sha256") == retained.at("recurrent_sha256"),
                "KV intervention changed recurrent bytes");
        return retained;
    }

    json project(const tokens & source, retention mode) const;
};

json terminal(const float * logits, size_t count, const tokens & labels) {
    const auto result = evidence::analyze_terminal_logits(logits, count, labels);
    require(result.valid() && result.argmax_index.has_value(), "invalid full terminal distribution");
    const auto & scores = result.candidate_logits;
    require(std::count(scores.begin(), scores.end(), scores.at(*result.argmax_index)) == 1,
            "ambiguous terminal decision");
    return {{"label", std::string(1, char('A' + *result.argmax_index))},
            {"candidate_logits", result.candidate_logits},
            {"full_sha256", evidence::sha256_hex(logits, count * sizeof(float))}};
}

json reader::project(const tokens & source, retention mode) const {
    const auto started = std::chrono::steady_clock::now();
    llama_memory_clear(memory, true);
    const int n = int(source.size());
    decode(ctx, source, 0, 0, false);
    // Identical ownership and query scratch paths on every arm.
    json original;
    const auto before = retain(n, mode, original);
    const int rows = before.at("kv_rows");
    std::string answers;
    json records = json::array();
    size_t query_tokens = 0;
    for (int i : {0, 1, 2, 3, 0}) {
        closed(2);
        llama_memory_seq_cp(memory, 1, 2, -1, -1);
        decode(ctx, questions[i], n, 2, true);
        query_tokens += questions[i].size();
        const auto record = terminal(llama_get_logits_ith(ctx, -1), llama_vocab_n_tokens(vocab), labels);
        close(2);
        require(receipt(n - 1, rows) == before, "retained state changed across a query");
        if (records.size() == 4) {
            require(record == records.at(0), "repeat projection changed");
        } else {
            answers += record.at("label").get<std::string>();
            records.push_back(record);
        }
    }
    close(1);
    require(backing() == buffers, "allocation changed after closure");
    return {{"answers", answers}, {"records", records}, {"retained", before}, {"original", original},
            {"source_tokens", n}, {"last_token", source.back()}, {"last_position", n - 1},
            {"query_tokens_with_repeat", query_tokens}, {"copies", 6}, {"closes", 7},
            {"elapsed_ms", std::chrono::duration<double, std::milli>(
                std::chrono::steady_clock::now() - started).count()}};
}

// The full-source qualification is a hard stop. Matching four decisions and
// matching the complete distribution are deliberately different measurements.
template<class Project>
json calibrate(const profile & spec, Project project) {
    const auto cases = panel();
    json result = {{"schema", "neo.qwen35.small.v1"}, {"model_sha256", spec.sha},
                   {"model_bytes", spec.bytes}, {"variant", spec.name}, {"embedding_width", spec.width},
                   {"backend", "CPU"}, {"threads", threads},
                   {"status", "capability_failed"}, {"full", json::object()}};
    auto & full = result.at("full");
    for (const auto & ex : cases) full[ex.name] = project(ex, retention::full);
    if (!passes(cases, full)) return result;

    json last = json::object();
    bool decisions = true, exact = true;
    for (const auto & ex : cases) {
        auto & row = last[ex.name];
        row = project(ex, retention::last);
        const auto & reference = full.at(ex.name);
        require(row.at("original") == reference.at("original"), "source state differs across arms");
        decisions &= row.at("answers") == reference.at("answers");
        for (int i = 0; i < 4; ++i) {
            exact &= row.at("records").at(i).at("full_sha256") ==
                     reference.at("records").at(i).at("full_sha256");
        }
    }

    const auto & joint = cases.front();
    const auto & active = last.at(joint.name).at("retained");
    bool specific = true;
    for (const auto mode : {retention::zero, retention::none}) {
        const json control = project(joint, mode);
        const auto & state = control.at("retained");
        require(control.at("original") == full.at(joint.name).at("original"),
                "source state differs before ablation");
        require(state.at("recurrent_sha256") == active.at("recurrent_sha256"),
                "ablation changed recurrent state");
        require(state.at("kv_sha256") != active.at("kv_sha256"), "ineffective ablation");
        specific &= matches(joint.answer, control.at("answers").get<std::string>()) <= 1;
        result[mode == retention::zero ? "zero_joint" : "no_kv_joint"] = control;
    }
    const bool eligible = passes(cases, last) && specific;
    result["status"] = eligible ? "last_row_signal" : "last_row_failed";
    result["decision_parity"] = decisions;
    result["full_logit_bit_parity"] = exact;
    result["joint_ablations_pass"] = specific;
    result["last"] = std::move(last);
    return result;
}

// No label choice, key, or reference read on this path. The four scores
// and the digest of the complete float vector are evaluated after exit.
json fingerprint(const float * logits, size_t count, const tokens & labels) {
    require(logits && count && labels.size() == 4, "invalid blind terminal buffer");
    require(std::all_of(logits, logits + count, [](float x) { return std::isfinite(x); }),
            "nonfinite blind terminal");
    std::vector<float> scores;
    for (int id : labels) {
        require(id >= 0 && size_t(id) < count, "bad readout index");
        scores.push_back(logits[id]);
    }
    return {{"candidate_logits", scores}, {"full_sha256", evidence::sha256_hex(logits, count * sizeof(float))}};
}

json fidelity(const reader & probe, const std::map<std::string, tokens> & sources,
              const std::vector<std::string> & order) {
    require(order.size() == 6 && sources.size() == order.size(), "unexpected input set");
    const auto & seed = sources.at(order.back());
    const int n = int(seed.size());
    const int last = n - 1;
    const size_t vocab_size = llama_vocab_n_tokens(probe.vocab);
    require(n == 89 && seed.back() == 198 && vocab_size == 248320, "input geometry mismatch");
    const auto start = std::chrono::steady_clock::now();
    auto prepare = [&](const tokens & input, json & original) {
        llama_memory_clear(probe.memory, true);
        decode(probe.ctx, input, 0, 0, false);
        return probe.retain(n, retention::last, original);
    };

    // Prime the fixed cycle with one extra prefill, never with model output.
    json primer;
    const auto initial = prepare(seed, primer);
    std::vector<uint8_t> loan(initial.at("kv_bytes").get<size_t>());
    require(loan.size() == 12288, "unexpected terminal row size");
    const auto * loan_base = loan.data();
    auto hash = [&]() { return evidence::sha256_hex(loan.data(), loan.size()); };
    probe.transfer(last, loan, false);
    require(hash() == initial.at("kv_sha256"), "seed readback mismatch");
    probe.close(1);

    size_t queries = 0, query_tokens = 0;
    json cases = json::object();
    std::string donor = order.back();
    for (const auto & name : order) {
        std::cerr << "starting fidelity/" << name << '\n';
        json original;
        const auto primary = prepare(sources.at(name), original);
        const auto borrowed = hash();
        require(borrowed != primary.at("kv_sha256"), "identical donor row");
        auto observe = [&](const json & before) {
            json records = json::array();
            for (const auto & q : probe.questions) {
                probe.closed(2);
                llama_memory_seq_cp(probe.memory, 1, 2, -1, -1);
                decode(probe.ctx, q, n, 2, true);
                query_tokens += q.size();
                ++queries;
                records.push_back(fingerprint(llama_get_logits_ith(probe.ctx, -1), vocab_size, probe.labels));
                probe.close(2);
                require(probe.receipt(last, before.at("kv_rows").get<int>()) == before,
                        "a query changed retained state");
            }
            return records;
        };

        const auto own = observe(primary);
        const auto slot = probe.transfer(last, loan, true);
        const auto swapped = probe.receipt(last, 1);
        auto expected = primary;
        expected["kv_sha256"] = borrowed;
        require(swapped == expected && hash() == primary.at("kv_sha256"), "wrong donor exchange");
        const auto foreign = observe(swapped);

        require(probe.transfer(last, loan, true) == slot, "changed physical slot");
        const auto restored = probe.receipt(last, 1);
        require(restored == primary && loan.data() == loan_base && hash() == borrowed,
                "inverse failed to return both rows");
        const auto repeat = observe(restored);

        // Only after the restoration measurement, save the next donor and
        // remove the final attention row, leaving the recurrent row intact.
        require(probe.transfer(last, loan, false) == slot && hash() == primary.at("kv_sha256"),
                "next donor mismatch");
        require(probe.kv->seq_rm(1, 0, n), "last row removal failed");
        const auto absent = probe.receipt(last, 0);
        require(absent.at("recurrent_sha256") == primary.at("recurrent_sha256") &&
                absent.at("recurrent_row") == primary.at("recurrent_row"), "recurrence changed");
        const auto recurrence = observe(absent);
        probe.close(1);
        require(probe.backing() == probe.buffers, "backing changed after projection");
        cases[name] = {{"donor", donor}, {"slot", slot}, {"original", original},
                       {"states", {{"own", primary}, {"donor", swapped}, {"restored", restored},
                                   {"recurrent_only", absent}}},
                       {"loan_returned_sha256", borrowed},
                       {"records", {{"own", own}, {"donor", foreign}, {"restored", repeat},
                                    {"recurrent_only", recurrence}}}};
        donor = name;
        std::cerr << "closed fidelity/" << name << '\n';
    }
    require(hash() == initial.at("kv_sha256") && cases.at(order.back()).at("original") == primer,
            "donor cycle failed to close");
    return {{"schema", "neo.qwen35.fidelity.v1"}, {"variant", pilot.name}, {"model_sha256", pilot.sha},
            {"model_bytes", pilot.bytes}, {"backend", "CPU"}, {"threads", threads},
            {"status", "observations_complete"}, {"source_length", n}, {"last_token", seed.back()},
            {"vocab_size", vocab_size}, {"loan_bytes", loan.size()}, {"primer_sha256", hash()},
            {"cases", cases}, {"source_prefills", order.size() + 1}, {"query_count", queries},
            {"source_tokens", n * (order.size() + 1)}, {"query_tokens", query_tokens},
            {"copies", queries + order.size() + 1}, {"closes", queries + 2 * (order.size() + 1)},
            {"elapsed_ms", std::chrono::duration<double, std::milli>(
                std::chrono::steady_clock::now() - start).count()}};
}

// Move only sequence membership. A prefix parked on sequence 0 keeps its
// original slots and bytes. Sequence 2 can inherit only sequence 1's view.
std::vector<uint32_t> slots(const reader & probe, int seq, int first, int end) {
    require(probe.kv->seq_pos_min(seq) == first && probe.kv->seq_pos_max(seq) == end - 1,
            "unexpected visible positions");
    std::vector<uint32_t> result(end - first);
    for (int i = first; i < end; ++i) {
        require(probe.kv->seq_attention_cell_identity(seq, i, &result[i - first]), "missing physical row");
    }
    return result;
}

json restrict_prefix(const reader & probe, int last, const std::vector<uint32_t> & original) {
    probe.closed(0);
    probe.closed(2);
    probe.kv->seq_cp(1, 0, 0, last);
    require(probe.kv->seq_rm(1, 0, last), "prefix visibility removal failed");
    const auto parked = slots(probe, 0, 0, last);
    require(std::equal(parked.begin(), parked.end(), original.begin()) &&
            slots(probe, 1, last, last+1).front() == original.back() &&
            probe.rec->seq_pos_max(0) == -1, "prefix parking changed backing or recurrence");
    return probe.receipt(last, 1);
}

json return_prefix(const reader & probe, int last, const std::vector<uint32_t> & original) {
    probe.closed(2);
    probe.kv->seq_cp(0, 1, 0, last);
    probe.close(0);
    require(slots(probe, 1, 0, last+1) == original, "physical positions changed on return");
    return probe.receipt(last, last+1);
}

json visibility(const reader & probe, const std::map<std::string, tokens> & sources,
                const std::vector<std::string> & order) {
    const size_t count = llama_vocab_n_tokens(probe.vocab);
    require(count == 248320 && order.size() == 6 && sources.size() == 6, "unexpected geometry");
    json cases = json::object();
    size_t query_tokens = 0;
    for (const auto & name : order) {
        const auto & ids = sources.at(name);
        const int n = int(ids.size()), last = n - 1;
        require(n == 89 && ids.back() == 198, "unexpected source geometry");
        llama_memory_clear(probe.memory, true);
        decode(probe.ctx, ids, 0, 0, false);
        json original;
        probe.retain(n, retention::full, original);
        const auto physical = slots(probe, 1, 0, n);
        const auto restricted = restrict_prefix(probe, last, physical);
        require(restricted.at("recurrent_sha256") == original.at("recurrent_sha256") &&
                restricted.at("recurrent_row") == original.at("recurrent_row"), "recurrence changed");
        auto observe = [&](const tokens & query, const json & state, int first) {
            probe.closed(2);
            llama_memory_seq_cp(probe.memory, 1, 2, -1, -1);
            const auto visible = slots(probe, 2, first, n);
            require(std::equal(visible.begin(), visible.end(), physical.begin() + first),
                    "query inherited unexpected rows");
            decode(probe.ctx, query, n, 2, true);
            query_tokens += query.size();
            const auto record = fingerprint(llama_get_logits_ith(probe.ctx, -1), count, probe.labels);
            probe.close(2);
            require(probe.receipt(last, n - first) == state, "query changed source");
            return record;
        };
        json records = json::array();
        for (const auto & query : probe.questions) records.push_back(observe(query, restricted, last));
        const auto restored = return_prefix(probe, last, physical);
        require(restored == original, "restored source differs");
        const auto anchor = observe(probe.questions.front(), restored, 0);
        probe.close(1);
        require(probe.backing() == probe.buffers, "backing changed");
        cases[name] = {{"original", original}, {"restricted", restricted}, {"restored", restored},
                       {"physical_slots_sha256", evidence::sha256_hex(
                           physical.data(), physical.size() * sizeof(uint32_t))},
                       {"records", records}, {"anchor", anchor}};
        std::cerr << "closed visibility/" << name << " anchor=" << anchor.at("full_sha256") << '\n';
    }
    return {{"schema", "neo.qwen35.visibility.v1"}, {"variant", pilot.name}, {"model_sha256", pilot.sha},
            {"model_bytes", pilot.bytes}, {"backend", "CPU"}, {"threads", threads},
            {"status", "observations_complete"}, {"source_length", 89}, {"last_token", 198},
            {"vocab_size", count}, {"source_prefills", 6}, {"query_count", 30}, {"anchor_index", 0},
            {"source_tokens", 534}, {"query_tokens", query_tokens}, {"copies", 36},
            {"kv_only_copies", 12}, {"closes", 48}, {"cases", cases}};
}

#ifdef NEO_CATCAS
#include "catcas.h"
#endif

// Two model calls per question. Both stages see all four rows and never
// receive the task's composed answer. The only F -> G edge is the model's
// constrained next-token decision. Reference and adaptive routes share it.
#ifdef NEO_CATCAS
json neural_transfer(const reader & probe, phase_port & port, const std::string & arm) {
#else
json neural_transfer(const reader & probe) {
#endif
    using adaptive::links;
    using adaptive::table;
    const size_t count = llama_vocab_n_tokens(probe.vocab);
    require(count == 248320, "unexpected neural vocabulary");
    auto labels = [&](const std::string & alphabet) {
        tokens ids;
        for (char c : alphabet) {
            const auto token = tokenize(probe.vocab, std::string(" ") + c, false, false);
            require(token.size() == 1, "expected a single space-prefixed option");
            ids.push_back(token.front());
        }
        require(std::set<llama_token>(ids.begin(), ids.end()).size() == 4, "aliased options");
        return ids;
    };
    const auto vault_ids = labels("JKLM");
    const auto code_ids = labels("ABCD");
#ifdef NEO_CATCAS
    require(vault_ids == tokens{604, 710, 436, 380} && code_ids == tokens{357, 417, 351, 414},
            "unexpected .holo option order");
#endif
    const auto stem = tokenize(probe.vocab,
        "Copy the matching entry from the current table.\n\n"
        "Table:\nP -> V\nQ -> W\nR -> T\nS -> U\nLookup:\nR -> T\n\n"
        "Table:\nP -> U\nQ -> T\nR -> W\nS -> V\nLookup:\nP -> U\n\nTable:\n", true);
    const int n = int(stem.size());
    llama_memory_clear(probe.memory, true);
    decode(probe.ctx, stem, 0, 0, false);
    json original;
    probe.retain(n, retention::full, original);
    const auto positions = slots(probe, 1, 0, n);
    auto verify = [&]() {
        probe.closed(0);
        probe.closed(2);
        require(probe.receipt(n - 1, n) == original && slots(probe, 1, 0, n) == positions,
                "prefix bytes, ownership or storage changed");
    };
    // Borrow only while synchronized, with no live fork. Return the byte
    // before any forward, and verify all retained K/V and recurrence bytes.
    auto * k = probe.kv->get_k_storage(probe.kv->get_layer_ids().front());
    require(k && k->data && k->type == GGML_TYPE_F16 && ggml_is_contiguous(k) &&
            ggml_backend_buffer_is_host(k->buffer) && positions.back() < k->ne[1], "bad loan row");
    auto & cell = static_cast<uint8_t *>(k->data)[positions.back() * k->nb[1]];
    adaptive::relay relay{cell};
    int queries = 0, table_tokens = 0, query_tokens = 0;
    json cases = json::object();
    auto project = [&](const std::string & name, const std::optional<links> & tables, bool reverse) {
        verify();
        json result = json::object();
        table predicted{};
        for (int stage = 0; stage < 2; ++stage) {
            const auto & options = stage == 0 ? vault_ids : code_ids;
            llama_memory_seq_cp(probe.memory, 1, 0, -1, -1);
#ifdef NEO_CATCAS
            const int length = read_stage(probe, port, tables ? &*tables : nullptr, stage, reverse, options, n);
#else
            const auto & values = stage == 0 ? tables->f : tables->g;
            std::string text;
            for (int j = 0; j < 4; ++j) {
                const int i = reverse ? 3 - j : j;
                text += char((stage == 0 ? 'E' : 'J') + i);
                text += " -> ";
                text += char((stage == 0 ? 'J' : 'A') + values[i]);
                text += '\n';
            }
            const auto rows = tokenize(probe.vocab, text + "Lookup:\n", false, false);
            decode(probe.ctx, rows, n, 0, false);
            const int length = int(rows.size());
#endif
            table_tokens += length;
            const int calls = stage == 1 && name == "joint" ? 8 : 4;
            for (int j = 0; j < calls; ++j) {
                const int i = j % 4;
                const int key = stage == 0 ? i : (predicted[i] + (j >= 4)) % 4;
                const char letter = char((stage == 0 ? 'E' : 'J') + key);
                const auto query = tokenize(probe.vocab, std::string(1, letter) + " ->", false, false);
                probe.closed(2);
                llama_memory_seq_cp(probe.memory, 0, 2, -1, -1);
                decode(probe.ctx, query, n + length, 2, true);
                query_tokens += int(query.size());
                ++queries;
                const auto * logits = llama_get_logits_ith(probe.ctx, -1);
                auto record = fingerprint(logits, count, options);
                const auto scores = record.at("candidate_logits").get<std::vector<float>>();
                const auto best = std::max_element(scores.begin(), scores.end());
                require(std::count(scores.begin(), scores.end(), *best) == 1, "ambiguous neural vote");
                if (stage == 0) predicted[i] = adaptive::symbol(best - scores.begin());
                record["query"] = std::string(1, letter);
                record["top_token"] = std::max_element(logits, logits + count) - logits;
                result[stage == 0 ? "f" : j < 4 ? "g" : "wrong_feedback"].push_back(record);
                probe.close(2);
            }
            probe.close(0);
            verify();
        }
        cases[name] = std::move(result);
        std::cerr << "closed neural/" << name << " observations=" << queries << '\n';
    };

    auto encode = [&](const links & s) {
        verify();
        const auto obs = relay.capture(s);
        verify();
        uint16_t packed = 0;
        for (size_t i = 0; i < obs.size(); ++i) packed |= uint16_t(obs[i]) << (2 * i);
        return packed;
    };
#ifdef NEO_CATCAS
    const bool startup = !arm.empty();
    const bool native_first = arm == "cold_native" || arm == "practice_native";
    json practice = nullptr;
    if (arm == "practice_native" || arm == "practice_projected") {
        // Disjoint key/value alphabets. The score is recorded and never
        // used to change inference. Close the entire fork before acquisition.
        verify();
        const links sample{adaptive::alphabet, adaptive::alphabet};
        const auto opts = labels("VWTU");
        llama_memory_seq_cp(probe.memory, 1, 0, -1, -1);
        const int len = read_stage(probe, port, &sample, 0, false, opts, n, true);
        const auto q = tokenize(probe.vocab, "P ->", false, false);
        llama_memory_seq_cp(probe.memory, 0, 2, -1, -1);
        decode(probe.ctx, q, n + len, 2, true);
        practice = fingerprint(llama_get_logits_ith(probe.ctx, -1), count, opts);
        practice["tokens"] = len + int(q.size());
        probe.close(2);
        probe.close(0);
        verify();
    }
#else
    constexpr bool startup = false;
    constexpr bool native_first = false;
#endif
    auto initial = [&]() -> links {
        if (startup) return {{3, 0, 1, 2}, {3, 0, 1, 2}};
        return {{2, 0, 3, 1}, {1, 2, 0, 3}};
    };
    uint16_t word = encode(initial());
    const uint16_t first = word;
#ifdef NEO_CATCAS
    port.start(word);
    if (native_first) project("direct_joint", initial(), false);
    project("joint", std::nullopt, false);
    port.command('F');
    project("changed_f", std::nullopt, false);
    port.command('F');
    port.command('G');
    project("changed_g", std::nullopt, false);
    port.command('U');
    project("reordered", std::nullopt, true);
    project("returned", std::nullopt, false);
    word = port.end(first);
    require(relay.reads == 5 && relay.changed > 0, "bad initial capture");
#else
    auto restore = [](uint16_t packed) {
        adaptive::replies obs{};
        for (size_t i = 0; i < obs.size(); ++i) obs[i] = (packed >> (2 * i)) & 3;
        return adaptive::decode(obs);
    };
    // Only the first capture receives raw source links. Later edits operate
    // on recovered tables. The initial value is held for checks, never undo.
    project("joint", restore(word), false);
    auto edit_f = [&]() {
        auto s = restore(word);
        std::reverse(s.f.begin(), s.f.end());
        word = encode(s);
    };
    edit_f();
    project("changed_f", restore(word), false);
    edit_f();
    require(word == first, "F did not invert");
    auto edit_g = [&](bool undo) {
        auto s = restore(word);
        constexpr std::array<adaptive::edit, 3> edits{adaptive::jk, adaptive::km, adaptive::lm};
        for (int i = 0; i < 3; ++i) {
            const auto e = edits[undo ? 2 - i : i];
            std::swap(s.g[e.a], s.g[e.b]);
        }
        word = encode(s);
    };
    edit_g(false);
    project("changed_g", restore(word), false);
    edit_g(true);
    require(word == first && relay.reads == 25 && relay.changed > 0, "bad adaptive cycle");
    project("reordered", restore(word), true);
    project("returned", restore(word), false);
#endif
    adaptive::relay disabled{cell};
    bool refused = false;
    try {
        adaptive::decode(disabled.capture(initial(), false));
    } catch (const std::invalid_argument &) {
        refused = true;
    }
    require(refused && !disabled.changed, "disabled code accepted");
    verify();

    if (!native_first) project("direct_joint", initial(), false);
    project("direct_changed_f", startup ? links{{2, 1, 0, 3}, {3, 0, 1, 2}} :
                                        links{{1, 3, 0, 2}, {1, 2, 0, 3}}, false);
    project("direct_changed_g", startup ? links{{3, 0, 1, 2}, {0, 2, 3, 1}} :
                                        links{{2, 0, 3, 1}, {2, 3, 1, 0}}, false);
    project("direct_reordered", initial(), true);
    const auto after = probe.receipt(n - 1, n);
    probe.close(1);
    require(probe.backing() == probe.buffers && queries == 76, "neural closure failed");
    json observations = {{"schema", "neo.qwen35.adaptive.v1"}, {"variant", pilot.name},
            {"model_sha256", pilot.sha}, {"model_bytes", pilot.bytes}, {"backend", "CPU"},
            {"threads", threads}, {"vocab_size", count}, {"status", "observations_complete"},
            {"vault_ids", vault_ids}, {"code_ids", code_ids}, {"query_count", queries},
            {"prefix_tokens", n}, {"table_tokens", table_tokens}, {"query_tokens", query_tokens},
            {"prefix_before", original}, {"prefix_after", after}, {"disabled_refused", refused},
            {"adaptive_probes", relay.reads}, {"nonzero_toggles", relay.changed},
            {"word_returned", word == first}, {"cases", std::move(cases)}};
#ifdef NEO_CATCAS
    if (!arm.empty()) {
        observations["arm"] = arm;
        observations["practice"] = practice;
        observations["first"] = native_first ? "direct_joint" : "joint";
    }
#endif
    return observations;
}

void cpu_only() {
    require(ggml_backend_dev_count() == 1 &&
            ggml_backend_dev_type(ggml_backend_dev_get(0)) == GGML_BACKEND_DEVICE_TYPE_CPU,
            "expected exactly one CPU backend");
}

#ifdef NEO_CATCAS
json run(FILE * file, const profile & spec, phase_port & port, const std::string & arm) {
    auto device = device_check();
#else
json run(FILE * file, const profile & spec, const std::string & mode) {
    cpu_only();
#endif
    llama_backend_init();
    struct shutdown { ~shutdown() { llama_backend_free(); } } backend;
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
#ifdef NEO_CATCAS_VULKAN
    mp.n_gpu_layers = 24;
#endif
    mp.split_mode = LLAMA_SPLIT_MODE_NONE;
    mp.use_mmap = true;
    mp.use_mlock = false;
    mp.use_extra_bufts = false;
    const std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
            llama_model_load_from_file_ptr(file, mp), llama_model_free);
    require(model && model->arch == LLM_ARCH_QWEN35 && llama_model_n_layer(model.get()) == 24 &&
            llama_model_n_embd(model.get()) == spec.width, "unexpected model or load failed");
    auto cp = llama_context_default_params();
    cp.n_ctx = 1536;
    cp.n_seq_max = 3;
    cp.n_rs_seq = 0;
    cp.n_batch = cp.n_ubatch = max_tokens;
    cp.n_threads = cp.n_threads_batch = threads;
    cp.offload_kqv = cp.op_offload = false;
    cp.type_k = cp.type_v = GGML_TYPE_F16;
    cp.kv_unified = true;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
#ifdef NEO_CATCAS
    // The lab kernel isolates CPUs 2 through 5. An allowed mask alone does
    // not distribute the workers across those four CPUs.
    std::unique_ptr<ggml_threadpool, decltype(&ggml_threadpool_free)> pool(nullptr, ggml_threadpool_free);
#endif
    const std::unique_ptr<llama_context, decltype(&llama_free)> ctx(
            llama_init_from_model(model.get(), cp), llama_free);
    require(bool(ctx), "context creation failed");
    const reader probe(ctx.get(), llama_model_get_vocab(model.get()));
#ifdef NEO_CATCAS
    auto params = ggml_threadpool_params_default(threads);
    std::fill_n(params.cpumask, threads, true);
    params.strict_cpu = true;
    params.poll = 0;
    pool.reset(ggml_threadpool_new(&params));
    require(bool(pool), "thread pool failed");
    llama_attach_threadpool(ctx.get(), pool.get(), pool.get());
    size_t gpu_bytes = 0;
    for (const auto & entry : llama_internal_get_tensor_map(model.get())) {
        auto * t = entry.second;
        if (!t->buffer) continue;
        auto * dev = ggml_backend_buft_get_device(ggml_backend_buffer_get_type(t->buffer));
        if (dev && ggml_backend_dev_type(dev) == GGML_BACKEND_DEVICE_TYPE_GPU &&
            !ggml_backend_buffer_is_host(t->buffer)) gpu_bytes += ggml_nbytes(t);
    }
    require(mp.n_gpu_layers ? gpu_bytes > (800ull << 20) : gpu_bytes == 0, "unexpected offload");
    std::cerr << "resident GPU tensor bytes " << gpu_bytes << std::endl;
    auto result = neural_transfer(probe, port, arm);
    llama_memory_clear(probe.memory, true);
    for (int i = 0; i < 3; ++i) probe.closed(i);
    result["schema"] = arm.empty() ? "neo.catcas.port.v1" : "neo.catcas.startup.v1";
    result["backend"] = device.at("backend");
    result["device"] = device;
    result["gpu_tensor_bytes"] = gpu_bytes;
    result["projected_vectors"] = port.vectors;
    result["all_sequences_closed"] = true;
    return result;
#else
    if (mode == "--adaptive") {
        auto result = neural_transfer(probe);
        llama_memory_clear(probe.memory, true);
        for (int i = 0; i < 3; ++i) probe.closed(i);
        result["all_sequences_closed"] = true;
        return result;
    }
    std::map<std::string, tokens> sources;
    std::vector<std::string> order;
    visit_inputs([&](const std::string & name, const std::string & text, const auto &, const auto &, bool) {
        const auto ids = tokenize(probe.vocab, text, true);
        if (!sources.empty()) {
            const auto & first = sources.begin()->second;
            require(ids.size() == first.size() && ids.back() == first.back(), "unmatched source boundary");
        }
        sources.emplace(name, ids);
        order.push_back(name);
    });
    auto result = mode == "--visibility" ? visibility(probe, sources, order) :
                  mode == "--fidelity" ? fidelity(probe, sources, order) :
                  calibrate(spec, [&](const example & ex, retention mode) {
        const char * arm = mode == retention::full ? "full" : mode == retention::last ? "last" :
                           mode == retention::zero ? "zero" : "none";
        std::cerr << "starting " << arm << "/" << ex.name << '\n';
        auto route = probe.project(sources.at(ex.name), mode);
        std::cerr << "closed " << arm << "/" << ex.name << '\n';
        return route;
    });
    llama_memory_clear(probe.memory, true);
    for (int i = 0; i < 3; ++i) probe.closed(i);
    result["label_ids"] = probe.labels;
    result["all_sequences_closed"] = true;
    return result;
#endif
}

void memory_test() {
    neo_fixture::hybrid fixture;
    auto & memory = fixture.memory;
    reader view(&memory);
    std::set<std::string> hashes, rec_hashes, source_hashes;
    for (auto mode : {retention::full, retention::last, retention::zero, retention::none}) {
        memory.clear(true);
        fixture.occupy(0, 0, 4);
        for (auto buffer : view.buffers) ggml_backend_buffer_clear(buffer, 7);
        json original;
        auto before = view.retain(4, mode, original);
        source_hashes.insert(original.at("kv_sha256").get<std::string>());
        const int rows = mode == retention::full ? 4 : mode == retention::none ? 0 : 1;
        require(before.at("kv_rows") == rows && before.at("kv_bytes") == rows * 6 * 2 * 8 * 2,
                "synthetic byte accounting failed");
        hashes.insert(before.at("kv_sha256").get<std::string>());
        rec_hashes.insert(before.at("recurrent_sha256").get<std::string>());
        if (mode == retention::full) {
            const auto positions = slots(view, 1, 0, 4);
            // Rehearse both table forks and all query forks without weights.
            for (int stage = 0; stage < 2; ++stage) {
                memory.seq_cp(1, 0, -1, -1);
                fixture.occupy(0, 4, 3);
                for (int i = 0; i < 8; ++i) {
                    memory.seq_cp(0, 2, -1, -1);
                    fixture.occupy(2, 7, 2);
                    require(memory.seq_pos_max(2) == 8 && memory.seq_pos_max(0) == 6,
                            "adaptive fork geometry");
                    view.close(2);
                }
                view.close(0);
                require(view.receipt(3, 4) == before && slots(view, 1, 0, 4) == positions,
                        "adaptive fork changed stem");
            }
            const auto masked = restrict_prefix(view, 3, positions);
            for (int j = 0; j < 4; ++j) {
                memory.seq_cp(1, 2, -1, -1);
                require(slots(view, 2, 3, 4).front() == positions.back(), "visibility leak");
                fixture.occupy(2, 4, 2);
                view.close(2);
                require(view.receipt(3, 1) == masked, "changed visible bytes");
            }
            require(return_prefix(view, 3, positions) == before, "prefix failed to return");
        }
        if (mode == retention::last) {
            std::vector<uint8_t> loan(before.at("kv_bytes").get<size_t>(), 23);
            const auto saved = loan;
            const auto slot = view.transfer(3, loan, true);
            const auto swapped = view.receipt(3, 1);
            require(swapped.at("kv_sha256") == evidence::sha256_hex(saved.data(), saved.size()) &&
                    swapped.at("recurrent_sha256") == before.at("recurrent_sha256") &&
                    evidence::sha256_hex(loan.data(), loan.size()) == before.at("kv_sha256"),
                    "synthetic exchange mismatch");
            memory.seq_cp(1, 2, -1, -1);
            fixture.occupy(2, 4, 2);
            view.close(2);
            require(view.receipt(3, 1) == swapped && view.transfer(3, loan, true) == slot &&
                    loan == saved && view.receipt(3, 1) == before, "synthetic inverse mismatch");
            view.transfer(3, loan, false);
            require(evidence::sha256_hex(loan.data(), loan.size()) == before.at("kv_sha256"),
                    "synthetic donor read mismatch");
            loan.pop_back();
            bool rejected = false;
            try { view.transfer(3, loan, true); } catch (const std::runtime_error &) { rejected = true; }
            require(rejected && view.receipt(3, 1) == before, "short loan mutated primary");
        }
        for (int i = 0; i < 5; ++i) {
            memory.seq_cp(1, 2, -1, -1);
            fixture.occupy(2, 4, 2);
            require(memory.seq_pos_max(2) == 5, "synthetic query tail failed");
            view.close(2);
            require(view.receipt(3, rows) == before, "synthetic query changed retained bytes");
        }
        view.close(1);
        view.closed(0);
    }
    require(hashes.size() == 4 && rec_hashes.size() == 1 && source_hashes.size() == 1,
            "synthetic ablation control failed");
}

void self_test() {
#ifndef NEO_CATCAS_VULKAN
    cpu_only();
#endif
    memory_test();
    const auto cases = panel();
    require(cases.size() == 6 && cases[0].answer == "ABDC" &&
            matches(cases[0].answer, cases[1].answer) == 0 &&
            matches(cases[0].answer, cases[2].answer) == 0 &&
            cases[0].answer == cases[3].answer, "invalid panel");
    const tokens labels{1, 2, 3, 4};
    float values[] = {5, 3, 6, 2, 1};
    const auto observed = fingerprint(values, 5, labels);
    require(observed.size() == 2 && !observed.contains("label") &&
            observed.at("full_sha256") == terminal(values, 5, labels).at("full_sha256"),
            "blind fingerprint changed the interface");
    require(terminal(values, 5, labels).at("label") == "B", "wrong label");
    for (auto bad : {std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::infinity(),
                     -std::numeric_limits<float>::infinity(), 6.0f}) {
        values[0] = bad;
        if (!std::isfinite(bad)) {
            bool refused = false;
            try { fingerprint(values, 5, labels); } catch (const std::runtime_error &) { refused = true; }
            require(refused, "accepted nonfinite blind logits");
        }
        if (bad == 6.0f) values[1] = bad;
        bool rejected = false;
        try { terminal(values, 5, labels); } catch (const std::runtime_error &) { rejected = true; }
        require(rejected, "accepted non-finite or ambiguous logits");
    }

    for (int test = 0; test < 6; ++test) {
        int calls = 0;
        const auto & spec = select_profile(test % 2 ? "2b" : "0.8b");
        const auto outcome = calibrate(spec, [&](const example & ex, retention mode) -> json {
            ++calls;
            const bool control = mode == retention::none || mode == retention::zero;
            std::string answer = ex.incomplete || control ? "AAAA" : ex.answer;
            if (test == 0 && ex.name == "changed_g") answer = "AAAA";
            if (test == 1 && ex.incomplete) answer = ex.answer;
            if (test == 2 && mode == retention::zero) answer = ex.answer;
            if (test == 3 && mode == retention::last && ex.name == "joint") answer = "AAAA";
            const auto hash = test == 4 && mode == retention::last ? "different" : "same";
            return {{"answers", answer}, {"original", "identical"},
                    {"records", json::array_t(4, json{{"full_sha256", hash}})},
                    {"retained", {{"recurrent_sha256", "same"}, {"kv_sha256", int(mode)}}}};
        });
        const auto status = test < 2 ? "capability_failed" : test < 4 ? "last_row_failed" : "last_row_signal";
        require(outcome.at("status") == status && calls == (test < 2 ? 6 : 14), "invalid gate");
        require(outcome.at("model_sha256") == spec.sha && outcome.at("model_bytes") == spec.bytes &&
                outcome.at("embedding_width") == (test % 2 ? 2048 : 1024), "profile mismatch");
        if (test >= 4) require(outcome.at("decision_parity") == true &&
                outcome.at("full_logit_bit_parity") == (test == 5), "confused decision and bit parity");
    }
}
} // namespace

int main(int argc, char ** argv) try {
    llama_log_set([](ggml_log_level level, const char * message, void *) {
        if (level == GGML_LOG_LEVEL_ERROR || level == GGML_LOG_LEVEL_WARN) std::fputs(message, stderr);
    }, nullptr);
    const std::string mode = argc > 1 ? argv[1] : "";
#ifdef NEO_CATCAS
    if (mode == "--self-test" && argc == 2) {
        self_test();
        std::cout << "cache self-test passed\n";
        return 0;
    }
    check_catcas();
    if (mode == "--port-test" && argc == 5) {
        phase_port port(argv[2], argv[3], argv[4]);
        test_port(port);
        return 0;
    }
    if (mode == "--device" && argc == 2) {
        auto device = device_check();
        test_math();
        device["bf16_test"] = "passed";
        std::cout << device.dump() << '\n';
        return 0;
    }
    const std::string arm = argc == 7 ? argv[6] : "";
    require((mode == "--catcas" && argc == 6) ||
            (mode == "--startup" && (arm == "cold_native" || arm == "cold_projected" ||
                arm == "practice_native" || arm == "practice_projected")), "expected CatCAS mode and inputs");
    phase_port port(argv[3], argv[4], argv[5]);
    auto file = verified_file(argv[2], pilot);
    std::cerr << "verified GGUF, starting CatCAS model" << std::endl;
    std::cout << run(file.get(), pilot, port, arm).dump() << '\n';
#else
    if ((argc == 2 || argc == 3) && (mode == "--self-test" || mode == "--guard-test")) {
        const auto & spec = select_profile(argc == 3 ? argv[2] : "2b");
        if (mode == "--guard-test") verify_group(spec);
        self_test();
        std::cout << json{{"mode", mode}, {"variant", spec.name}, {"self_test", "passed"},
                          {"model_loaded", false}} << '\n';
        return 0;
    }
    const bool diagnostic = mode == "--fidelity" || mode == "--visibility" || mode == "--adaptive";
    require((mode == "--check" || mode == "--run" || diagnostic) && (argc == 3 || argc == 4),
            "use scripts/qwen35_small.py or --self-test");
    const auto & spec = select_profile(argc == 4 ? argv[3] : "2b");
    require(!diagnostic || &spec == &pilot, "diagnostic requires the 0.8b pilot");
    verify_group(spec);
    auto file = verified_file(argv[2], spec);
    if (mode == "--check") {
        std::cout << json{{"model_sha256", spec.sha}, {"bytes", spec.bytes},
                          {"variant", spec.name}, {"model_loaded", false}} << '\n';
        return 0;
    }
    // Provisional data only. The outer launcher owns publication after the
    // supervisor, its final resource sample and the transient unit all pass.
    std::cout << run(file.get(), spec, mode).dump() << '\n';
#endif
    return 0;
} catch (const std::exception & err) {
    std::cerr << "neo-qwen35-small: " << err.what() << '\n';
    return 1;
}
