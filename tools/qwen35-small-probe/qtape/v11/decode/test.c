#include <stdio.h>
#include <string.h>
#include "bins.h"

int main(void) {
    prepare();
    int op;
    while ((op=getchar()) != EOF) {
        uint32_t n[LIMBS], initial[WIDTH], working[WIDTH];
        uint16_t x[WIDTH], y[WIDTH];
        if (op == 'r') {
            if (!fread(n, sizeof n, 1, stdin)) return 2;
        } else if (op == 'x') {
            if (!fread(x,sizeof x,1,stdin) || !fread(y,sizeof y,1,stdin) ||
                !fread(initial,sizeof initial,1,stdin) || !load_hidden(x)) return 3;
            memcpy(working,initial,sizeof working);
            baseline(working,base[0]);
            extract(working,base[0],n);
            if (rounded(n)) return 4;
            scatter(working,y,0);
            extract(working,base[0],n);
            scatter(working,y,1);
            if (memcmp(working,initial,sizeof working)) return 5;
            if (fwrite(n,sizeof n,1,stdout)!=1) return 6;
        } else return 7;
        uint32_t result = rounded(n);
        if (!order_key(result) || fwrite(&result,4,1,stdout)!=1) return 8;
    }
    return 0;
}
