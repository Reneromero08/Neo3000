/* Offline records contain no true labels. */
#include <stdio.h>
#include "guard.h"
int main(void) {
    int16_t k[32][16],q[16];
    unsigned char slot;
    while (fread(&slot,1,1,stdin)==1) {
        if (fread(k,sizeof(k),1,stdin)!=1 || fread(q,sizeof(q),1,stdin)!=1) return 2;
        if (putchar((int)neo165_check(k,q,slot))==EOF) return 3;
    }
    return ferror(stdin) ? 4 : 0;
}
