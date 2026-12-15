// Synthetic CPU-only experiment. No model, tokenizer, server or solution key.
#include "adaptive.h"
#include "hybrid-fixture.h"

#include <nlohmann/json.hpp>
#include <openssl/evp.h>
#include <iostream>
#include <memory>
#include <set>
#include <string>

namespace {
using namespace adaptive;
using json = nlohmann::json;
using buffers = std::set<ggml_backend_buffer_t>;

void check(bool ok, const char * error) {
    if (!ok) throw std::runtime_error(error);
}

buffers backing(llama_memory_hybrid & memory) {
    buffers out;
    auto add = [&](ggml_tensor * t) {
        if (!t) return;
        check(t->buffer && t->data && ggml_backend_buffer_is_host(t->buffer), "expected host tensor");
        out.insert(t->buffer);
    };
    auto * kv = memory.get_mem_attn();
    for (auto layer : kv->get_layer_ids()) {
        add(kv->get_k_storage(layer));
        add(kv->get_v_storage(layer));
    }
    for (auto * t : memory.get_mem_recr()->r_l) add(t);
    for (auto * t : memory.get_mem_recr()->s_l) add(t);
    return out;
}

std::array<unsigned char, 32> digest(const buffers & data) {
    std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    check(ctx && EVP_DigestInit_ex(ctx.get(), EVP_sha256(), nullptr) == 1, "digest init");
    for (auto b : data) {
        check(EVP_DigestUpdate(ctx.get(), ggml_backend_buffer_get_base(b),
                               ggml_backend_buffer_get_size(b)) == 1, "digest input");
    }
    std::array<unsigned char, 32> out{};
    check(EVP_DigestFinal_ex(ctx.get(), out.data(), nullptr) == 1, "digest output");
    return out;
}

template<size_t N>
std::string digits(const std::array<symbol, N> & values) {
    std::string text;
    for (auto v : values) text += char('0' + v);
    return text;
}

// Two dedicated bytes in an occupied synthetic K tensor. Only ten bits are
// written. The adjacent loan belongs to the fixture and may start at any value.
struct slot {
    volatile symbol * data;

    void store(const replies & y) const {
        data[0] = y[0] | (y[1] << 2) | (y[2] << 4) | (y[3] << 6);
        data[1] = (data[1] & 0xfc) | y[4];
    }

    replies load() const {
        const unsigned low = data[0];
        return {symbol(low & 3), symbol((low >> 2) & 3), symbol((low >> 4) & 3),
                symbol(low >> 6), symbol(data[1] & 3)};
    }

    void advance(edit action, relay & reader) const {
        auto state = decode(load());
        std::swap(state.g[action.a], state.g[action.b]);
        store(reader.capture(state));
    }

    std::string answers(relay & reader) const {
        const auto state = decode(load());
        table out{};
        for (auto x : alphabet) out[x] = reader.ask(state, x, {0, 0});
        return digits(out);
    }
};

// Each transposition is its own inverse. On a failed read, back out the
// public sequence in reverse without restoring a cached transcript.
template<size_t N, class Visit>
void walk(slot state, relay & reader, const std::array<edit, N> & actions, Visit visit) {
    const auto initial = state.load();
    size_t completed = 0;
    try {
        for (auto action : actions) {
            state.advance(action, reader);
            visit(++completed);
        }
    } catch (...) {
        while (completed) state.advance(actions[--completed], reader);
        check(state.load() == initial, "rollback failed");
        throw;
    }
    check(state.load() == initial, "walk did not close");
}

// Adjacent exchanges in plain changes order. Three blocks visit all 24
// assignments of G, including the final return to the starting state.
constexpr std::array<edit, 24> orbit{
    lm, kl, jk, lm, jk, kl, lm, jk,
    lm, kl, jk, lm, jk, kl, lm, jk,
    lm, kl, jk, lm, jk, kl, lm, jk,
};

links source(const symbol * input) {
    links s{};
    std::copy_n(input, 4, s.f.begin());
    std::copy_n(input + 4, 4, s.g.begin());
    for (const auto & t : {s.f, s.g}) {
        check(std::is_permutation(t.begin(), t.end(), alphabet.begin()), "expected two permutations");
    }
    return s;
}

json capture(const links & s, relay & reader) {
    replies code{};
    for (unsigned seed = 0; seed < 256; ++seed) {
        reader.cell = symbol(seed);
        const auto observed = reader.capture(s);
        if (seed == 0) code = observed;
        check(code == observed && reader.cell == seed, "seed dependence or unreturned byte");
    }
    relay disabled{reader.cell};
    const auto blank = disabled.capture(s, false);
    check(!disabled.changed, "disabled intervention changed loan");
    return {{"code", digits(code)}, {"disabled", digits(blank)}};
}

json project(slot state, relay & reader) {
    const auto original = state.load();
    json result{{"base", state.answers(reader)}, {"edits", json::array()}};
    for (auto action : swaps) {
        walk(state, reader, std::array<edit, 2>{action, action}, [&](size_t step) {
            if (step != 1) return;
            const auto updated = state.load();
            check(updated != original, "ineffective edit");
            result["edits"].push_back({{"code", digits(updated)}, {"answers", state.answers(reader)}});
        });
    }
    std::string trace;
    walk(state, reader, orbit, [&](size_t) {
        trace += digits(state.load());
        trace += state.answers(reader);
    });
    result["orbit"] = trace;
    return result;
}

json run(bool acquiring) {
    check(ggml_backend_dev_count() == 1 &&
          ggml_backend_dev_type(ggml_backend_dev_get(0)) == GGML_BACKEND_DEVICE_TYPE_CPU,
          "expected exactly one CPU backend");
    neo_fixture::hybrid fixture;
    auto & memory = fixture.memory;
    memory.clear(true);
    fixture.occupy(0, 0, 1);
    auto * kv = memory.get_mem_attn();
    const auto storage = backing(memory);
    size_t bytes = 0;
    for (auto b : storage) bytes += ggml_backend_buffer_get_size(b);
    const auto layers = kv->get_layer_ids();
    check(layers.size() == 6, "unexpected fixture");
    auto row = [&]() {
        uint32_t pos = 0;
        check(kv->seq_attention_cell_identity(0, 0, &pos) && memory.get_mem_recr()->seq_pos_max(0) == 0,
              "missing synthetic state");
        auto * t = kv->get_k_storage(layers.front());
        check(t && ggml_is_contiguous(t) && pos < t->ne[1] && t->nb[1] >= 3, "invalid K row");
        return static_cast<symbol *>(t->data) + pos * t->nb[1];
    };
    auto * data = row();
    slot state{data};
    data[1] = 0xac;
    data[2] = 0xff;
    relay reader{data[2]};

    // Throw after a nonzero write. A normal return or copying a saved byte
    // into place at the end of a successful call would miss this failure.
    const auto pristine = digest(storage);
    bool injected = false;
    try {
        reader.ask({alphabet, alphabet}, 0, jk, true, true);
    } catch (const std::runtime_error & e) {
        injected = std::string(e.what()) == "injected read failure";
    }
    check(injected && digest(storage) == pristine, "fault leaked loan");

    // Interrupt the fifth update after it commits, on the same physical slot.
    relay control{data[2]};
    state.store(control.capture({alphabet, alphabet}));
    const auto installed = digest(storage);
    bool rolled_back = false;
    try {
        walk(state, control, orbit, [&](size_t step) {
            if (step == 5) throw std::runtime_error("injected projection failure");
        });
    } catch (const std::runtime_error & e) {
        rolled_back = std::string(e.what()) == "injected projection failure";
    }
    check(rolled_back && digest(storage) == installed, "fault leaked edit");

    json rows = json::array();
    char line[10];
    while (std::cin.getline(line, sizeof(line))) {
        const int n = acquiring ? 8 : 5;
        check(rows.size() < 576 && std::cin.gcount() == n + (std::cin.eof() ? 0 : 1),
              "invalid input length or batch");
        symbol input[8]{};
        for (int i = 0; i < n; ++i) {
            check(line[i] >= '0' && line[i] <= '3', "invalid symbol");
            input[i] = symbol(line[i] - '0');
        }
        if (!acquiring) state.store({input[0], input[1], input[2], input[3], input[4]});
        const auto before = digest(storage);
        rows.push_back(acquiring ? capture(source(input), reader) : project(state, reader));
        check(data == row() && storage == backing(memory) && digest(storage) == before,
              "cache bytes or backing changed");
    }
    check(std::cin.eof() && !std::cin.bad() && !rows.empty(), "missing or oversized record");
    check(memory.seq_rm(0, -1, -1) && kv->seq_pos_max(0) == -1 &&
          memory.get_mem_recr()->seq_pos_max(0) == -1, "sequence closure failed");
    return {{"mode", acquiring ? "capture" : "project"}, {"buffer_bytes", bytes},
            {"probes", reader.reads}, {"nonzero_toggles", reader.changed},
            {"fault_restored", injected}, {"walk_rolled_back", rolled_back},
            {"closed", true}, {"rows", std::move(rows)}};
}
} // namespace

int main(int argc, char ** argv) try {
    llama_log_set([](ggml_log_level, const char *, void *) {}, nullptr);
    const std::string mode = argc == 2 ? argv[1] : "";
    check(mode == "capture" || mode == "project", "expected capture or project");
    std::cout << run(mode == "capture").dump() << '\n' << std::flush;
    return std::cout ? 0 : 1;
} catch (const std::exception & error) {
    std::cerr << error.what() << '\n';
    return 1;
}
