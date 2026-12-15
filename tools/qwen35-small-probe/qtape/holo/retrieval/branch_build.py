"""Fork a synchronized seven-position prefix inside the existing Q38 worker."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"inertia"))
import build

INIT="""
    struct Prefix {
        std::vector<uint8_t> cache;
        float window[3][6144];
        std::vector<float> first;
    };
    Prefix slots[2];
    auto snapshot=[&](){
        const size_t n=llama_state_seq_get_size(ctx.get(),0);
        require(n>0 && n<=64*1024*1024,"prefix budget");
        std::vector<uint8_t> bytes(n);
        require(llama_state_seq_get_data(ctx.get(),bytes.data(),n,0)==n,"save");
        return bytes;
    };
"""
LOAD="""
        // A command with no flags is the historical trajectory.
        const unsigned flags=command>>24;
        command &= 0xffffff;
        const unsigned step=command>>16;
        require(!flags || (step==6 && (flags==1 || flags==2)) ||
                (step==7 && flags>=4 && flags<=9),"branch operation");
        if(step==7 && flags){
            auto &s=slots[(flags-4)/3];
            unsigned donor=(flags-4)%3;
            require(!s.cache.empty() && q38_state && q38_state->data &&
                    ggml_nelements(q38_state)==262144,"saved state");
            llama_memory_clear(llama_get_memory(ctx.get()),true);
            require(llama_state_seq_set_data(ctx.get(),s.cache.data(),s.cache.size(),0)==s.cache.size()
                    && snapshot()==s.cache,"restore prefix");
            memcpy(prior,s.window,sizeof prior);
            float *dest=static_cast<float *>(q38_state->data);
            require(s.first.size()==262144 && !memcmp(dest,s.first.data(),1048576),"GDN restore");
            if(donor){
                auto &u=slots[donor-1];
                require(u.first.size()==262144 && !memcmp(s.window,u.window,sizeof prior),"matched window");
                memcpy(dest,u.first.data(),1048576);
                require(!memcmp(dest,u.first.data(),1048576),"GDN patch");
            }
        }
"""
SAVE="""
        if(step==6 && flags){
            require(cells==262144,"GDN cells");
            auto &slot=slots[flags-1];
            slot.cache=snapshot();
            memcpy(slot.window,prior,sizeof prior);
            auto *state=static_cast<float *>(s->data);
            slot.first.assign(state,state+cells);
        }
"""


def specialize():
    g,w=build.sources()
    base=json.loads((HERE.parent/"inertia/build.json").read_bytes())
    if build.sha(g.encode())!=base["graph"] or build.sha(w.encode())!=base["input"]:
        raise ValueError("Q38 baseline")
    loop="    for (unsigned i=0; i<=16384; ++i) {"
    w=build.once(w,loop,INIT+loop)
    w=build.once(w,"        const unsigned step=command>>16;",LOAD)
    out="        uint32_t cells=ggml_nelements(s);"
    w=build.once(w,out,out+SAVE)
    return g,w


def compile_probe(out):
    code=specialize()
    with patch.object(build,"sources",return_value=code):
        r=build.build(out)
    return dict(r,branch_builder=build.sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(compile_probe(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
