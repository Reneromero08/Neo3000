// Link the actual modules, without the bare-metal services. Use exactly
// the same binary test vectors and integer oracle as the V10 head harness.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "admission.h"
#include "../../head.h"

extern const neo_module *const __start_neo_modules[], *const __stop_neo_modules[];
static void require(int ok) { if (!ok) exit(2); }
static int marks;
static void witness(void) { ++marks; }

static void contracts(void) {
    const unsigned count = __stop_neo_modules - __start_neo_modules;
    neo_plan plan = {NEO_ABI, 1, 0, 100, 200, {0}};
    neo_pair pair;
    require(count == 3 && !admit(&plan, __start_neo_modules, count, 4000, &pair));
    neo_module test = *pair.head;
    const neo_module *list[] = {pair.lex, &test};
    neo_spec valid = test.spec;
    require(admit(&plan, list, 1, 4000, &pair) == UNAVAILABLE && !pair.lex && !pair.head);
#define REJECT(field, value, code) do { \
        test.spec = valid; test.spec.field = value; \
        require(admit(&plan, list, 2, 4000, &pair) == code && !pair.lex && !pair.head); \
    } while (0)
    REJECT(id, 100, BAD_REGISTRY);
    REJECT(abi, 10, BAD_CONTRACT);
    REJECT(loan.count, 0, BAD_SPAN);
    REJECT(loan.first, UINT32_MAX, BAD_SPAN);
    REJECT(loan.count, UINT32_MAX, BAD_SPAN);
    REJECT(loan.first, 4000, BAD_SPAN);
    REJECT(loan.first, 1, BAD_SPAN);
    REJECT(owner.count, 200, BAD_CONTRACT);
    REJECT(scratch_words, NEO_MAX_SCRATCH+1, BAD_CONTRACT);
    REJECT(return_policy, 0, BAD_CONTRACT);
    REJECT(input_kind, NEO_ASCII, BAD_CONTRACT);
    REJECT(output_kind, NEO_TOKEN_IDS, BAD_CONTRACT);
    test.spec = valid;
    test.apply = NULL;
    require(admit(&plan, list, 2, 4000, &pair) == BAD_REGISTRY);
    plan.generation = 0;
    require(admit(&plan, list, 2, 4000, &pair) == BAD_PLAN);
}

int main(void) {
    contracts();
    uint32_t h[WIDTH], start[WORK], words[WORK], weights[NEO_WEIGHTS];
    for (;;) {
        int layout = getchar();
        if (layout == EOF) return 0;
        require(layout == 0 || layout == 1);
        require(fread(h, sizeof h, 1, stdin) == 1);
        require(fread(weights, sizeof weights, 1, stdin) == 1);
        require(fread(start, sizeof start, 1, stdin) == 1);
        for (int i = 0; i < WIDTH; ++i) require(valid_bits(h[i]));
        for (int i = 0; i < NEO_WEIGHTS; ++i)
            require(valid_bits(weights[i] << 16) && valid_bits(weights[i] & 0xffff0000U));
        memcpy(words, start, sizeof words);
        uint32_t result[2][NEO_SCORES] = {{0}};
        for (unsigned k = 0; k < 2; ++k) {
            neo_plan plan = {NEO_ABI, 1, layout, 100, 200+k, {0}};
            neo_pair pair;
            require(!admit(&plan, __start_neo_modules, 3, 4000, &pair));
            neo_call c = {.owner = weights, .loan = words, .input = h,
                          .output = result[k], .length = WIDTH, .layout = layout, .mark = witness};
            marks = 0;
            require(pair.head->apply(&c) == NEO_SCORES && marks == 0);
            for (int j = 0; j < NEO_SCORES; ++j) require(!c.output[j]);
            require(!memcmp(words, start, sizeof words));
            c.write_enabled = 1;
            require(pair.head->apply(&c) == NEO_SCORES && marks == 1);
            require(!memcmp(words, start, sizeof words));
        }
        require(!memcmp(result[0], result[1], sizeof result[0]));
        require(fwrite(result[0], sizeof result[0], 1, stdout) == 1);
        require(putchar((int)winner((const score_t *)result[0])) != EOF);
    }
}
