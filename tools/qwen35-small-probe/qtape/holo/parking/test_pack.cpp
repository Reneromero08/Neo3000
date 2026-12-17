#include "pack.h"
#include <cassert>
#include <random>
#include <vector>
#include <iostream>

int main(){
    static Parking codec;
    std::mt19937 rng(712);
    for (int kind : {0,1,2}) for(size_t k : {1,65535,65536,65537,300001}) {
        std::vector<uint8_t> data(3*k);
        for (size_t j=0;j<data.size();++j) data[j]=(kind==0 || (kind==1 && j%4))?rng():0;
        auto copy=data;
        for(size_t i=0;i<3;++i) codec.append(data.data(),i*k,k);
        assert(codec.end<=data.size());
        if(!kind) assert(codec.end==data.size());
        std::fill(data.begin()+codec.end,data.end(),0x5a);
        codec.restore(data.data(),k,3);
        assert(data==copy);
        for(size_t i=0;i<3;++i) {
            memcpy(data.data()+codec.end,copy.data()+i*k,k);
            codec.append(data.data(),codec.end,k);
        }
        codec.restore(data.data(),k,3);
        assert(data==copy);
    }
    std::cout<<"30 pack/restore cases passed. Scratch "<<sizeof(codec)<<" bytes.\n";
}
