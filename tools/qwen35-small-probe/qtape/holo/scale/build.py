"""Compile just the isolated worker and an instrumented Qwen graph in managed scratch."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sha = lambda data: hashlib.sha256(data).hexdigest()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def graph():
    raw = (ROOT/'src/models/qwen35.cpp').read_bytes()
    if sha(raw) != '78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02':
        raise ValueError('graph version')
    s = raw.decode()
    anchor = '        ggml_tensor * ffn_residual = cur;'
    s = once(s, anchor, anchor+'\n        if (!scale_skip(il+1)) {')
    anchor = '        cb(cur, "post_ffn", il);'
    s = once(s, anchor, anchor+'\n        }')
    anchor = '        cb(cur, "l_out", il);'
    s = once(s, anchor, anchor+'\n        scale_tap(il+1,cur);')
    anchor = '    cur = build_lora_mm(model.output, cur, model.output_s);'
    s = once(s, anchor, """    if (scale_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
"""+anchor)
    return """bool scale_skip(int);
void scale_tap(int, struct ggml_tensor *);
bool scale_hidden();
"""+s


def build():
    out = Path(os.environ['AGS_LAB_SCRATCH'])
    if not out.is_absolute() or subprocess.check_output(['stat','-f','-c','%T',out]).strip() in (b'tmpfs',b'ramfs'):
        raise ValueError('disk')
    old = json.loads((HERE.parent/'parking/build.json').read_bytes())
    base = ROOT/'build/catcas-cpu/neo'
    libs = [base/'src/libllama.a',*(base/'ggml/src'/('lib'+k+'.a') for k in ('ggml','ggml-cpu','ggml-base'))]
    if any(sha(p.read_bytes()) != old[p.name] for p in libs):
        raise ValueError('library drift')
    flags = ['g++','-std=c++17','-O2','-DNDEBUG','-DGGML_USE_CPU','-march=amdfam10',
             '-Isrc','-Isrc/models','-Iinclude','-Iggml/include','-Ivendor']
    objects = []
    for name, body in [('graph',graph()),('study',(HERE/'worker.cpp').read_text())]:
        o = out/(name+'-scale.o')
        subprocess.run(flags+['-x','c++','-c','-','-o',o],input=body.encode(),cwd=ROOT,check=True)
        objects.append(o)
    target = out/'neo-scale'
    subprocess.run(flags+['-static-libstdc++','-static-libgcc','-Wl,--wrap=sqrtf',*objects,*libs,
                          '-ldl','-pthread','-lm','-o',target],cwd=ROOT,check=True)
    print(json.dumps({p.name:sha(p.read_bytes()) for p in
                      [target,*libs,HERE/'worker.cpp',HERE/'build.py']},sort_keys=True,indent=2))


if __name__=='__main__':
    build()
