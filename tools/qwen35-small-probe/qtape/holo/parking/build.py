"""Specialize the existing isolated worker, using its normal pinned libraries."""
from pathlib import Path
import hashlib, json, os, subprocess, sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sha=lambda data: hashlib.sha256(data).hexdigest()

def build(out):
    def source(p,h):
        data=p.read_bytes()
        if sha(data)!=h: raise ValueError(p)
        return data.decode()
    graph=source(ROOT/'src/models/qwen35.cpp','78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02')
    head='    cur = build_lora_mm(model.output, cur, model.output_s);'
    assert graph.count(head)==1
    graph='extern "C" bool neo_end_at_hidden();\n'+graph.replace(head,'''    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
'''+head)
    base=source(HERE.parent/'latent.cpp','00e8691b0aa1f9a6f92591a0e4570fd6621953aa5d2003b4fe24d7cf5ca3db2e')
    worker='#include "pack.h"\n#include <openssl/sha.h>\n#include <chrono>\n'+base.split('    uint32_t ready[2]')[0]+(HERE/'probe.inc').read_text()
    flags=['g++','-std=c++17','-O2','-DNDEBUG','-DGGML_USE_CPU','-march=amdfam10',
           '-Isrc','-Isrc/models','-Iinclude','-Iggml/include','-Ivendor','-I'+str(HERE)]
    objects=[]
    for name,body in [('graph',graph),('worker',worker)]:
        o=out/(name+'-position.o')
        subprocess.run(flags+['-x','c++','-c','-','-o',o],input=body.encode(),cwd=ROOT,check=True)
        objects.append(o)
    lib=ROOT/'build/catcas-cpu/neo'
    libs=[lib/'src/libllama.a',*(lib/'ggml/src'/('lib'+k+'.a') for k in ('ggml','ggml-cpu','ggml-base'))]
    target=out/'parking-position'
    subprocess.run(flags+['-static-libstdc++','-static-libgcc','-Wl,--wrap=sqrtf',*objects,*libs,
                          '-ldl','-pthread','-lm','-lcrypto','-lz','-o',target],cwd=ROOT,check=True)
    print(json.dumps({p.name:sha(p.read_bytes()) for p in [target,*libs,HERE/'pack.h',HERE/'probe.inc',HERE/'build.py']},sort_keys=True))
if __name__=='__main__':
    build(Path(os.environ['AGS_LAB_SCRATCH']))
