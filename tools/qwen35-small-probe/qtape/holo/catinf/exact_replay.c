#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _FILE_OFFSET_BITS
#define _FILE_OFFSET_BITS 64
#endif

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <unistd.h>
#if defined(__x86_64__) || defined(__i386__)
#include <cpuid.h>
#endif

#include "loop.h"

enum { TAPE_WORDS = 4096 };
#define GGUF_WEIGHT_OFFSET 519521056ULL
#define ROW_BYTES (WIDTH * sizeof(F))

_Static_assert(sizeof(F) == 4, "exact_replay expects 32-bit F");
_Static_assert(ROW_BYTES == 4096, "exact_replay witness row must be 4096 bytes");

static F seed[WIDTH];
static F tape[TAPE_WORDS];
static F backup_used[USED];
static F backup_reserved[TAPE_WORDS - USED];
static uint8_t capture[STEPS][ROW_BYTES];
static unsigned trace_count;
static unsigned seal_count;
static int harness_error;
static uint64_t owner_state;

static uint32_t owner_next(void) {
    owner_state += 0x9e3779b97f4a7c15ULL;
    uint64_t z = owner_state;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    z ^= z >> 31;
    return (uint32_t)z;
}

static int has_catcas(const char *s) {
    static const char key[] = "catcas";
    if (!s) return 0;
    for (; *s; s++) {
        int match = 1;
        for (unsigned j = 0; j < 6; j++) {
            char c = s[j];
            if (!c) {
                match = 0;
                break;
            }
            if (c >= 'A' && c <= 'Z') c = (char)(c - 'A' + 'a');
            if (c != key[j]) {
                match = 0;
                break;
            }
        }
        if (match) return 1;
    }
    return 0;
}

static int catcas_host(void) {
#if defined(__CATCAS__) || defined(__catcas__) || defined(CATCAS) || \
    defined(CATCAS_HOST) || defined(__CATCAS_HOST__) || defined(CAT_CAS) || \
    defined(__CAT_CAS__) || defined(CATCAS_CPU) || defined(__CATCAS_CPU__)
    return 1;
#else
    struct utsname u;
    if (uname(&u) == 0) {
        if (has_catcas(u.sysname) || has_catcas(u.nodename) ||
            has_catcas(u.release) || has_catcas(u.version) ||
            has_catcas(u.machine))
            return 1;
    }
#if defined(__x86_64__) || defined(__i386__)
    unsigned int eax = 0, ebx = 0, ecx = 0, edx = 0;
    if (__get_cpuid(0, &eax, &ebx, &ecx, &edx)) {
        char vendor[13];
        memcpy(vendor, &ebx, 4);
        memcpy(vendor + 4, &edx, 4);
        memcpy(vendor + 8, &ecx, 4);
        vendor[12] = '\0';
        if (has_catcas(vendor)) return 1;
    }
#endif
    return 0;
#endif
}

static void die(const char *message) {
    fprintf(stderr, "exact_replay: %s\n", message);
    exit(EXIT_FAILURE);
}

static void read_stdin_exact(uint8_t *buf, size_t n) {
    size_t got = 0;
    while (got < n) {
        ssize_t r = read(STDIN_FILENO, buf + got, n - got);
        if (r < 0) {
            if (errno == EINTR) continue;
            die("failed to read stdin");
        }
        if (r == 0) die("stdin ended before 4096 bytes");
        got += (size_t)r;
    }
    for (;;) {
        uint8_t extra;
        ssize_t r = read(STDIN_FILENO, &extra, 1);
        if (r < 0) {
            if (errno == EINTR) continue;
            die("failed to read stdin");
        }
        if (r != 0) die("stdin must contain exactly 4096 bytes");
        break;
    }
}

static void install_loan(void) {
    if (sizeof(loan) == sizeof(void *)) {
        volatile F *ptr = tape;
        memcpy((void *)&loan, &ptr, sizeof ptr);
    } else {
        size_t n = sizeof(loan) / sizeof(F);
        if (n > (size_t)TAPE_WORDS) n = (size_t)TAPE_WORDS;
        for (size_t i = 0; i < n; i++) loan[i] = tape[i];
    }
}

static void witness(unsigned step) {
    if (step != trace_count || trace_count >= (unsigned)STEPS)
        harness_error = 1;
    if (trace_count < (unsigned)STEPS)
        memcpy(capture[trace_count], (const void *)x, ROW_BYTES);
    trace_count++;
}

static void bank_seal(unsigned index) {
    if (index != seal_count || index >= 3u)
        harness_error = 1;
    seal_count++;
    for (unsigned i = 0; i < (unsigned)(TAPE_WORDS - USED); i++) {
        if (tape[USED + i] != backup_reserved[i])
            harness_error = 1;
    }
}

static void report_metrics(unsigned mode, uint64_t owner_seed, int infer_rc,
                           int owner_ok, int reserved_ok, int count_ok,
                           int fire_ok, int ok) {
    fprintf(stderr,
            "exact_replay: mode=%u owner_seed=%llu cat_count=%llu cat_fired=%u "
            "cat_error=%u numeric_error=%d infer_rc=%d witnesses=%u seals=%u "
            "owner_ok=%d reserved_ok=%d harness_ok=%d count_ok=%d fire_ok=%d ok=%d\n",
            mode, (unsigned long long)owner_seed,
            (unsigned long long)cat_count, (unsigned)cat_fired,
            (unsigned)cat_error, (int)numeric_error, infer_rc, trace_count,
            seal_count, owner_ok, reserved_ok, harness_error == 0, count_ok,
            fire_ok, ok);
}

int main(int argc, char **argv) {
    if (!catcas_host()) {
        fprintf(stderr, "exact_replay: refusing non-CatCAS host\n");
        return EXIT_FAILURE;
    }
    if (argc != 4) {
        fprintf(stderr, "usage: exact_replay GGUF_PATH mode(0/1/2/3) owner_seed\n");
        return EXIT_FAILURE;
    }
    if (argv[2][0] < '0' || argv[2][0] > '3' || argv[2][1] != '\0')
        die("mode must be 0, 1, 2 or 3");
    unsigned mode = (unsigned)(argv[2][0] - '0');

    const char *seed_text = argv[3];
    if (!seed_text[0] || seed_text[0] == '-')
        die("owner_seed must be an unsigned 64-bit integer");
    int base = 10;
    if (seed_text[0] == '0' && (seed_text[1] == 'x' || seed_text[1] == 'X'))
        base = 16;
    errno = 0;
    char *end = NULL;
    unsigned long long parsed_seed = strtoull(seed_text, &end, base);
    if (errno != 0 || end == seed_text || *end != '\0')
        die("invalid owner_seed");
    uint64_t owner_seed = (uint64_t)parsed_seed;

    read_stdin_exact((uint8_t *)seed, ROW_BYTES);

    int fd = open(argv[1], O_RDONLY);
    if (fd < 0) die("failed to open GGUF_PATH");
    struct stat st;
    if (fstat(fd, &st) != 0) {
        close(fd);
        die("failed to stat GGUF_PATH");
    }
    if (!S_ISREG(st.st_mode)) {
        close(fd);
        die("GGUF_PATH is not a regular file");
    }
    const uint64_t total = GGUF_WEIGHT_OFFSET + (uint64_t)MODEL_BYTES;
    if (st.st_size < 0 || (uint64_t)st.st_size != total) {
        close(fd);
        die("GGUF_PATH has the wrong size");
    }
    if ((uint64_t)(size_t)total != total) {
        close(fd);
        die("address space cannot map GGUF_PATH");
    }
    void *map = mmap(NULL, (size_t)total, PROT_READ, MAP_PRIVATE, fd, 0);
    if (map == MAP_FAILED) {
        close(fd);
        die("mmap failed");
    }
    close(fd);
    const uint8_t *model = (const uint8_t *)map + (size_t)GGUF_WEIGHT_OFFSET;

    owner_state = owner_seed;
    for (unsigned i = 0; i < (unsigned)TAPE_WORDS; i++)
        tape[i] = (F)owner_next();
    for (unsigned i = 0; i < (unsigned)USED; i++) {
        backup_used[i] = tape[i];
        backing[i] = tape[i];
    }
    for (unsigned i = 0; i < (unsigned)(TAPE_WORDS - USED); i++)
        backup_reserved[i] = tape[USED + i];

    install_loan();

    cat_mode = mode;
    cat_fired = 0;
    cat_error = 0;
    cat_count = 0;
    numeric_error = 0;
    trace_count = 0;
    seal_count = 0;
    harness_error = 0;

    int infer_rc = infer(model, seed, 0);
    munmap(map, (size_t)total);

    for (unsigned i = 0; i < (unsigned)USED; i++)
        gdn_write_cell(i, 0);

    int owner_ok = 1;
    for (unsigned i = 0; i < (unsigned)USED; i++) {
        if (loan[i] != backup_used[i] || gdn_read_cell(i) != 0)
            owner_ok = 0;
    }
    int reserved_ok = 1;
    for (unsigned i = 0; i < (unsigned)(TAPE_WORDS - USED); i++) {
        if (tape[USED + i] != backup_reserved[i])
            reserved_ok = 0;
    }

    int count_ok = (trace_count == (unsigned)STEPS) && (seal_count == 3u);
    if (count_ok) count_ok = (mode == 1) ? (cat_count == 0) : (cat_count == 48ULL * 3584 * 1024);

    int fire_ok = 1;
    if (cat_fired > 1u) fire_ok = 0;
    if (mode == 0 || mode == 1) {
        if (cat_fired != 0) fire_ok = 0;
    } else if (mode == 3) {
        if (cat_fired != 1) fire_ok = 0;
    }

    int ok = (infer_rc == 0) && (cat_error == 0) && (numeric_error == 0) &&
             (harness_error == 0) && owner_ok && reserved_ok && count_ok &&
             fire_ok;

    if (!ok) {
        report_metrics(mode, owner_seed, infer_rc, owner_ok, reserved_ok,
                       count_ok, fire_ok, 0);
        return EXIT_FAILURE;
    }

    if (fwrite(capture, 1, sizeof capture, stdout) != sizeof capture) {
        report_metrics(mode, owner_seed, infer_rc, owner_ok, reserved_ok, count_ok, fire_ok, 0);
        return EXIT_FAILURE;
    }
    if (fflush(stdout) != 0 || ferror(stdout)) {
        report_metrics(mode, owner_seed, infer_rc, owner_ok, reserved_ok,
                       count_ok, fire_ok, 0);
        fprintf(stderr, "exact_replay: stdout flush failed\n");
        return EXIT_FAILURE;
    }

    report_metrics(mode, owner_seed, infer_rc, owner_ok, reserved_ok,
                   count_ok, fire_ok, 1);
    return EXIT_SUCCESS;
}
