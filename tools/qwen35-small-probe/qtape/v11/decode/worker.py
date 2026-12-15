"""Build only the private graph specialization and worker against CatCAS CPU archives."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build

PIN = "78202869eadf3dc2509c4bf6db9eaaf735e6bc526727534eb75fb1425758fc02"
TARGET = "    cur = build_lora_mm(model.output, cur, model.output_s);"
CUT = """    if (neo_end_at_hidden()) {
        res->t_logits = nullptr;
        ggml_build_forward_expand(gf, cur);
        return;
    }
"""


QKV = "    ggml_tensor * qkv_mixed = build_lora_mm(model.layers[il].wqkv, input, model.layers[il].wqkv_s);"
QKV_HOOK = """    ggml_tensor * qkv_mixed = nullptr;
    if (il != 0 || !neo_external()) {
        qkv_mixed = build_lora_mm(model.layers[il].wqkv, input, model.layers[il].wqkv_s);
    }
    if (il == 0) {
        qkv_mixed = neo_projection(ctx0, input, qkv_mixed);
    }"""


def compile_worker(cpu, dest, *, inputs=False, latent=False):
    if inputs and latent:
        raise ValueError("choose one input mechanism")
    root = HERE.parents[4]
    raw = (root/"src/models/qwen35.cpp").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN or raw.count(TARGET.encode()) != 1:
        raise ValueError("review upstream graph before specialization")
    src = 'extern "C" bool neo_end_at_hidden();\n' + raw.decode().replace(TARGET, CUT+TARGET)
    if inputs:
        if src.count(QKV)!=1:
            raise ValueError("projection anchor")
        src = ('struct ggml_context; struct ggml_tensor; bool neo_external();\n'
               'ggml_tensor * neo_projection(ggml_context *,ggml_tensor *,ggml_tensor *);\n'
               +src.replace(QKV,QKV_HOOK))
    out = build.disk_directory(dest)
    env = dict(os.environ, TMPDIR=str(out), TMP=str(out), TEMP=str(out))
    flags = ["g++", "-std=c++17", "-O2", "-DNDEBUG", "-DGGML_USE_CPU", "-march=amdfam10",
             "-Isrc", "-Isrc/models", "-Iinclude", "-Iggml/include", "-Ivendor"]
    def cc(args, data=None):
        subprocess.run(flags+args, input=data, cwd=root, env=env, check=True)
    obj = out/"qwen35-optional.o"
    cc(["-x", "c++", "-c", "-", "-o", obj], src.encode())
    b = cpu.resolve()/"neo"
    libs = [b/"src/libllama.a", *(b/"ggml/src"/f"lib{n}.a" for n in ("ggml","ggml-cpu","ggml-base"))]
    exe = out/"worker"
    if inputs:
        flags.append("-DNEO_FIRST_LAYER")
    cc(["-Wall", "-Wextra", "-static-libstdc++", "-static-libgcc", "-Wl,--wrap=sqrtf",
        (HERE.parents[1]/"holo/latent.cpp" if latent else HERE/"worker.cpp"), obj, *libs, "-ldl", "-pthread", "-lm", "-o", exe])
    pins = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [obj, *libs, exe]}
    (out/"worker.json").write_text(json.dumps(pins,indent=2)+"\n")
    print(pins["worker"])


if __name__ == "__main__":
    if len(sys.argv)!=3 and not (len(sys.argv)==4 and sys.argv[3] in ("--input","--latent")):
        raise SystemExit("worker.py CPU OUT [--input | --latent]")
    compile_worker(Path(sys.argv[1]),Path(sys.argv[2]),inputs=sys.argv[3:]==["--input"],
                   latent=sys.argv[3:]==["--latent"])
