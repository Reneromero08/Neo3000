// Included only in the dedicated CatCAS executable, inside probe.cpp's namespace.
void check_catcas() {
    char host[256]{};
    require(!gethostname(host, sizeof host) && std::string(host) == "catcas" &&
            getuid() == 1000 && geteuid() == getuid(), "wrong CatCAS host or uid");
    std::string group;
    std::getline(std::ifstream("/proc/self/cgroup"), group);
    require(group.rfind("0::/system.slice/neo-catcas-", 0) == 0 &&
            group.find("..") == std::string::npos && std::filesystem::path(group).extension() == ".service",
            "expected dedicated CatCAS unit");
    const std::filesystem::path parent("/sys/fs/cgroup/system.slice");
    for (const auto & dir : {parent, std::filesystem::path("/sys/fs/cgroup" + group.substr(3))}) {
        for (auto file : {"memory.max", "memory.high", "memory.swap.max"}) {
            std::string value;
            std::getline(std::ifstream(dir / file), value);
            require(value == "max", "unexpected service limit");
        }
    }
    cpu_set_t cpus;
    require(!sched_getaffinity(0, sizeof cpus, &cpus) && CPU_COUNT(&cpus) == 6, "expected six CPUs");
    auto pid = getppid();
    require(pid > 1 && !prctl(PR_SET_PDEATHSIG, SIGKILL) && getppid() == pid, "missing supervisor");
    std::string supervisor;
    std::getline(std::ifstream("/proc/" + std::to_string(pid) + "/cgroup"), supervisor);
    require(group == supervisor, "supervisor outside unit");
}

std::vector<double> load_factors(const char * path) {
    std::ifstream stream(path, std::ios::binary);
    uint64_t size = 0;
    require(stream.read(reinterpret_cast<char *>(&size), 8) && size && size <= 4096 && size % 8 == 0,
            "bad .holo header");
    std::string header(size, ' ');
    require(bool(stream.read(header.data(), size)), "short .holo header");
    const json h = json::parse(header);
    const json expected = {
        {"__metadata__", {{"labels", "JKLMABCD"}, {"model", pilot.sha}}},
        {"port.U", {{"dtype", "F64"}, {"shape", {1024, 8}}, {"data_offsets", {0, 65536}}}},
        {"port.SVh", {{"dtype", "F64"}, {"shape", {8, 8}}, {"data_offsets", {65536, 66048}}}},
    };
    require(h == expected, "unexpected .holo schema");
    std::vector<double> data(8256);
    require(stream.read(reinterpret_cast<char *>(data.data()), 66048) &&
            stream.peek() == EOF && stream.eof() &&
            std::all_of(data.begin(), data.end(), [](double x) { return std::isfinite(x); }),
            "invalid .holo data");
    return data;
}

// Linux-user QEMU runs a separate, static program. Spawn before the model
// opens. There is no system emulator, machine, guest OS, viewer or device.
struct phase_port {
    pid_t pid = -1;
    int fd = -1;
    int vectors = 0;
    phase_port(char * emulator, char * program, const char * factors) {
        const auto data = load_factors(factors);
        int sockets[2];
        require(!socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, sockets), "socketpair");
        posix_spawn_file_actions_t a;
        require(!posix_spawn_file_actions_init(&a) &&
                !posix_spawn_file_actions_adddup2(&a, sockets[1], STDIN_FILENO) &&
                !posix_spawn_file_actions_adddup2(&a, sockets[1], STDOUT_FILENO), "redirect");
        char * args[] = {emulator, program, nullptr};
        char * env[] = {nullptr};
        int status = posix_spawn(&pid, emulator, &a, nullptr, args, env);
        posix_spawn_file_actions_destroy(&a);
        close(sockets[1]);
        fd = sockets[0];
        require(!status && pid > 0, "spawn failed");
        write_all(data.data(), data.size() * sizeof(double));
    }
    phase_port(const phase_port &) = delete;
    ~phase_port() {
        if (fd >= 0) close(fd);
        if (pid > 0) waitpid(pid, nullptr, 0);
    }
    void write_all(const void * p, size_t n) {
        auto * buf = static_cast<const char *>(p);
        while (n) {
            auto sent = send(fd, buf, n, MSG_NOSIGNAL);
            if (sent < 0 && errno == EINTR) continue;
            require(sent > 0, "port send failed");
            buf += sent;
            n -= sent;
        }
    }
    void command(char c) { write_all(&c, 1); }
    void receive(void * p, size_t n) {
        require(recv(fd, p, n, MSG_WAITALL) == ssize_t(n), "short port reply");
    }
    void start(uint16_t code) { write_all(&code, sizeof code); }
    void read(int slot, float * row) {
        require(slot >= 0 && slot < 8, "invalid input slot");
        command(char('0' + slot));
        receive(row, 1024 * sizeof(float));
        require(std::all_of(row, row + 1024, [](float v) { return std::isfinite(v); }), "bad vector");
        ++vectors;
    }
    uint16_t end(uint16_t initial) {
        command('X');
        uint16_t returned;
        uint64_t generations;
        receive(&returned, sizeof returned);
        receive(&generations, sizeof generations);
        char tail;
        require(recv(fd, &tail, 1, 0) == 0, "trailing port output");
        int status;
        require(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && !WEXITSTATUS(status),
                "port failed");
        pid = -1;
        require(initial == returned && generations == 3 && vectors == 40, "bad port closure");
        return returned;
    }
};

void test_port(phase_port & port) {
    // Identity maps give the five replies 1,1,2,0,1 in wire order.
    port.start(293);
    std::array<std::string, 8> identity;
    for (int stage = 0; stage < 5; ++stage) {
        if (stage == 1 || stage == 2) port.command('F');
        if (stage == 2) port.command('G');
        if (stage == 3) port.command('U');
        for (int i = 0; i < 8; ++i) {
            float row[1024];
            port.read(i, row);
            const auto digest = evidence::sha256_hex(row, sizeof row);
            if (!stage) identity[i] = digest;
            const int g_perm[] = {5, 7, 4, 6};
            const int expected = stage == 1 && i < 4 ? 3-i : stage == 2 && i >= 4 ? g_perm[i-4] : i;
            require(digest == identity[expected], "bad edit or stale vector");
        }
    }
    require(std::set<std::string>(identity.begin(), identity.end()).size() == 8, "collapsed inputs");
    port.end(293);
    std::cout << "QEMU transport and edit checks passed\n";
}

// Supply one input vector, at exactly the four RoPE coordinates llama.cpp
// would use for an ordinary text token. No token ID accompanies this row.
void decode_vector(llama_context * ctx, float * row, int pos) {
    llama_pos coords[] = {pos, pos, pos, 0};
    int32_t n_seq = 1;
    llama_seq_id sequence = 0;
    llama_seq_id * ids = &sequence;
    int8_t logits = 0;
    llama_batch batch{1, nullptr, row, coords, &n_seq, &ids, &logits};
    require(llama_decode(ctx, batch) == 0, "vector decode failed");
    llama_synchronize(ctx);
}

// Exactly matched batch boundaries. Every value is a singleton. The candidate
// receives one projected vector, the comparator an ordinary input token ID.
int read_stage(const reader & probe, phase_port & port, const adaptive::links * direct,
               int stage, bool reverse, const tokens & options, int n, bool practice = false) {
    int pos = n;
    for (int j = 0; j < 4; ++j) {
        const int index = reverse ? 3 - j : j;
        const char label = char((practice ? 'P' : stage == 0 ? 'E' : 'J') + index);
        auto prompt = tokenize(probe.vocab, (j ? "\n" : "") + std::string(1, label) + " ->", false, false);
        decode(probe.ctx, prompt, pos, 0, false);
        pos += int(prompt.size());
        if (direct) {
            auto id = (stage ? direct->g : direct->f)[index];
            decode(probe.ctx, {options[id]}, pos, 0, false);
        } else {
            float row[1024];
            port.read(4 * stage + index, row);
            decode_vector(probe.ctx, row, pos);
        }
        ++pos;
    }
    auto tail = tokenize(probe.vocab, "\nLookup:\n", false, false);
    decode(probe.ctx, tail, pos, 0, false);
    require(pos + int(tail.size()) == n + 19, "scaffold drift");
    return 19;
}

// No model contact. Require real backend execution for single and batched
// BF16 weight products before the selected backend may see the GGUF.
void test_math() {
#ifdef NEO_CATCAS_VULKAN
    const auto type = GGML_BACKEND_DEVICE_TYPE_GPU;
#else
    const auto type = GGML_BACKEND_DEVICE_TYPE_CPU;
#endif
    std::unique_ptr<ggml_backend, decltype(&ggml_backend_free)> backend(
            ggml_backend_init_by_type(type, nullptr), ggml_backend_free);
    require(bool(backend), "backend initialization failed");
    for (const int n : {1, 3, 65}) {
        std::unique_ptr<ggml_context, decltype(&ggml_free)> ctx(
                ggml_init({1024 * 1024, nullptr, true}), ggml_free);
        require(bool(ctx), "allocation failed");
        auto * weights = ggml_new_tensor_2d(ctx.get(), GGML_TYPE_BF16, 1024, 128);
        auto * x = ggml_new_tensor_2d(ctx.get(), GGML_TYPE_F32, 1024, n);
        auto * output = ggml_mul_mat(ctx.get(), weights, x);
        require(ggml_backend_supports_op(backend.get(), output), "unsupported matrix product");
        auto * graph = ggml_new_graph_custom(ctx.get(), 16, false);
        ggml_build_forward_expand(graph, output);
        std::unique_ptr<ggml_backend_buffer, decltype(&ggml_backend_buffer_free)> buffer(
                ggml_backend_alloc_ctx_tensors(ctx.get(), backend.get()), ggml_backend_buffer_free);
        require(bool(buffer), "allocation failed");
        std::vector<ggml_bf16_t> w(128 * 1024);
        std::vector<float> input(n * 1024), y(n * 128);
        for (int i = 0; i < int(w.size()); ++i) w[i] = ggml_fp32_to_bf16(float(i / 1024 % 7 - 3) / 8);
        for (int i = 0; i < int(input.size()); ++i) input[i] = float(i / 1024 % 5 - 2) / 4;
        ggml_backend_tensor_set(weights, w.data(), 0, ggml_nbytes(weights));
        ggml_backend_tensor_set(x, input.data(), 0, ggml_nbytes(x));
        require(ggml_backend_graph_compute(backend.get(), graph) == GGML_STATUS_SUCCESS, "backend failed");
        ggml_backend_tensor_get(output, y.data(), 0, ggml_nbytes(output));
        for (int i = 0; i < n * 128; ++i)
            require(y[i] == 32 * (i % 128 % 7 - 3) * (i / 128 % 5 - 2), "BF16 mismatch");
    }
}

json device_check() {
    require(ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU), "no CPU");
#ifdef NEO_CATCAS_VULKAN
    auto gpu = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU);
    require(gpu && ggml_backend_dev_count() == 2, "no unique discrete GPU");
    const std::string description = ggml_backend_dev_description(gpu);
    const std::string name = ggml_backend_dev_name(gpu);
    require(name.rfind("Vulkan", 0) == 0 &&
            (description.find("1050") != std::string::npos || description.find("GP107") != std::string::npos),
            "wrong Vulkan device");
    size_t free, total;
    ggml_backend_dev_memory(gpu, &free, &total);
    require(free >= 1400ull << 20, "insufficient GPU headroom");
    return {{"backend", "Vulkan+CPU"}, {"device", description}, {"free", free}, {"total", total}};
#else
    require(ggml_backend_dev_count() == 1, "unexpected GPU");
    return {{"backend", "CPU"}};
#endif
}
