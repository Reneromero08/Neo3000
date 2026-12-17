#include "pack.h"
#include <cassert>
#include <vector>
#include <random>
#include <iostream>

int main() {
    static Parking codec;
    std::mt19937 random(91);
    for (size_t n : {2*Parking::page+71,5*Parking::page}) {
        for (size_t kind=0;kind<3;kind++) {
            size_t count=16;
            std::vector<uint8_t> bank(n*count);
            for(size_t j=0;j<bank.size();j++)
                bank[j]=(kind==0 || (kind==1 && j%4)) ? random() : 0;
            auto original=bank;
            size_t touched=0;
            while (touched<count && n*touched-codec.end<n) {
                codec.append(bank.data(),n*touched,n);
                ++touched;
            }
            bool fits=n*touched-codec.end>=n;
            assert(fits==(kind!=0));
            if (fits) memset(bank.data()+codec.end,0x55,n);
            assert(!memcmp(bank.data()+touched*n,original.data()+touched*n,(count-touched)*n));
            codec.restore(bank.data(),n,touched);
            assert(bank==original);
        }
    }
    std::cout<<"6 partial-loan tests passed, including two no-space bypasses\n";
}
