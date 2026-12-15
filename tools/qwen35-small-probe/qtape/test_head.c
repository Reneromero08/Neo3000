// Native harness for independent arithmetic checks on arbitrary dirty words.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "head.h"

static void need(int condition) {
    if (!condition) exit(2);
}

int main(void) {
    uint32_t h[WIDTH], start[WORK], words[WORK];
    uint16_t rows[WIDTH*OPTIONS];
    for (;;) {
        int layout = getchar();
        if (layout == EOF) return 0;
        need(layout == 0 || layout == 1);
        unsigned flip = layout * WIDTH/2;
        need(fread(h, sizeof h, 1, stdin) == 1);
        need(fread(rows, sizeof rows, 1, stdin) == 1);
        need(fread(start, sizeof start, 1, stdin) == 1);
        memcpy(words, start, sizeof words);
        score_t scores[OPTIONS] = {0};
        for (int i = 0; i < WIDTH; ++i) need(valid_bits(h[i]));
        for (int i = 0; i < WIDTH*OPTIONS; ++i) need(valid_bits((uint32_t)rows[i] << 16));
        fold(words, scores, 1);
        scatter(words, h, rows, flip, 0, 1);
        fold(words, scores, 0);
        scatter(words, h, rows, flip, 1, 1);
        need(memcmp(words, start, sizeof words) == 0);
        need(fwrite(scores, sizeof scores, 1, stdout) == 1);
        need(putchar((int)winner(scores)) != EOF);
    }
}
