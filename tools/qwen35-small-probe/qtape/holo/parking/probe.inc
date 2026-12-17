// Inserted after pinned CPU context setup and the pre-vocabulary graph cut.
    require(!packed && argc==2 && !strcmp(argv[1],"dense"),"mode");
    constexpr size_t owners=16, n=8, trials=3;
    using Bytes = unsigned char;
    using Row = std::array<float,width>;
    std::array<Row,owners*n+n+1+2> input{};
    require(fread(input.data(),sizeof(Row),input.size(),stdin)==input.size(),"input");
    for (auto & row : input) require(finite(row.data()),"nonfinite");
    auto hash=[](const void * addr,size_t len){
        unsigned char h[32];
        require(SHA256((const Bytes*)addr,len,h)!=nullptr,"sha");
        std::string str;
        const char *hex="0123456789abcdef";
        for(auto x:h){str+=hex[x>>4];str+=hex[x&15];}
        return str;
    };
    auto * c=ctx.get();
    auto mem=llama_get_memory(c);
    size_t calls=0;
    auto step=[&](size_t at,size_t len,int pos){
        if (!pos) llama_memory_clear(mem,true);
        llama_batch b{};
        b.n_tokens=len;
        b.embd=input.at(at).data();
        std::array<int8_t,n> emit{};
        emit[len-1]=1;
        b.logits=emit.data();
        require(!llama_decode(c,b),"decode");
        llama_synchronize(c);
        const float * h=c->get_embeddings_nextn_ith(-1);
        require(cuts && h && finite(h) && llama_memory_seq_pos_max(mem,0)==pos+int(len)-1,"boundary");
        ++calls;
        return hash(h,sizeof(Row));
    };
    size_t size=0, capacity=0;
    auto save=[&](Bytes * dst){
        require(llama_state_seq_get_size(c,0)==size &&
                llama_state_seq_get_data(c,dst,size,0)==size,"state save");
    };
    auto load=[&](const Bytes * src){
        llama_memory_clear(mem,true);
        require(llama_state_seq_set_data(c,src,size,0)==size &&
                llama_memory_seq_pos_max(mem,0)==int(n)-1,"state load");
    };
    static Parking codec;
    std::unique_ptr<Bytes[]> bank;
    std::string original, a_state, first, interruption, later, last, unrelated;
    constexpr size_t a=owners*n, b=a+n;
    auto fill=[&](bool compact){
        for(size_t i=0;i<owners;++i){
            step(i*n,n,0);
            if (!size) {
                size=llama_state_seq_get_size(c,0);
                require(size>16000000 && size<30000000,"checkpoint budget");
                capacity=owners*size;
                bank.reset(new Bytes[capacity]);
            }
            size_t target=compact ? codec.end : i*size;
            require(target<=capacity-size,"owner admission");
            save(bank.get()+target);
            if (compact) codec.append(bank.get(),target,size);
        }
    };
    fill(false);
    original=hash(bank.get(),capacity);
    printf("bank %zu %zu %zu %s\n",size,capacity,sizeof(codec),original.c_str());
    fflush(stdout);
    for (size_t t=0;t<trials;++t){
        // Replay on a full native bank, temporary loan, compact on admission.
        if (t==2) {
            bank.reset();
            bank.reset(new Bytes[capacity]);
            fill(true);
        }
        const auto began=std::chrono::steady_clock::now();
        auto start=calls;
        auto pre=step(a,n,0);
        if(!t) first=pre;
        require(first==pre,"A parity");
        if (t==1) for(size_t i=0;i<owners;++i) codec.append(bank.get(),i*size,size);
        size_t occupied=t?codec.end:capacity;
        bool admitted=occupied<=capacity-size;
        if(admitted){
            save(bank.get()+occupied);
            auto h=hash(bank.get()+occupied,size);
            if(a_state.empty()) a_state=h;
            require(a_state==h,"A save parity");
        }
        auto other=step(b,1,0);
        if(!t) interruption=other;
        require(interruption==other && other!=pre,"B parity");
        if (admitted) {
            load(bank.get()+occupied);
            save(bank.get()+occupied);
            require(hash(bank.get()+occupied,size)==a_state,"roundtrip");
        } else require(step(a,n,0)==first,"replay");
        if (t) codec.restore(bank.get(),size,owners);
        require(hash(bank.get(),capacity)==original,"owner return");
        auto p=step(b+1,1,n), q=step(b+2,1,n+1);
        if(!t){later=p;last=q;}
        require(later==p && last==q,"continuation");
        auto count=calls-start;
        auto elapsed=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
        load(bank.get());
        auto u=step(b+1,1,n);
        if(!t) unrelated=u;
        require(unrelated==u && u!=p,"owner reuse");
        printf("arm %zu %zu %d %zu %lld %s %s %s %s %s\n",t,occupied,int(admitted),count,(long long)elapsed,
               pre.c_str(),other.c_str(),p.c_str(),q.c_str(),u.c_str());
        fflush(stdout);
    }
    printf("close %zu %zu %s\n",calls,codec.peak,a_state.empty()?"none":a_state.c_str());
    llama_detach_threadpool(c);
    return 0;
} catch (const std::exception &e) {
    fprintf(stderr,"parking: %s\n",e.what());
    return 3;
}
