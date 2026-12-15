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


def compile_worker(cpu, dest):
    root = HERE.parents[4]
    raw = (root/"src/models/qwen35.cpp").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN or raw.count(TARGET.encode()) != 1:
        raise ValueError("review upstream graph before specialization")
    src = 'extern "C" bool neo_end_at_hidden();\n' + raw.decode().replace(TARGET, CUT+TARGET)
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
    cc(["-Wall", "-Wextra", "-static-libstdc++", "-static-libgcc", "-Wl,--wrap=sqrtf",
        HERE/"worker.cpp", obj, *libs, "-ldl", "-pthread", "-lm", "-o", exe])
    pins = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [obj, *libs, exe]}
    (out/"worker.json").write_text(json.dumps(pins,indent=2)+"\n")
    print(pins["worker"])


if __name__ == "__main__":
    compile_worker(Path(sys.argv[1]),Path(sys.argv[2]))
