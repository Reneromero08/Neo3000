#!/usr/bin/env bash
# From the NEO root, pass an existing catcas-cpu CMake build and disk-backed
# managed scratch directory. No deployed binaries or science records changed.
set -euo pipefail
b="${1:?catcas-cpu build}/neo"
out="${2:?managed disk build output}"
q=tools/qwen35-small-probe/qtape
test -d "$out" && test -d "$b"
case "$(stat -f -c %T "$out")" in tmpfs|ramfs) exit 2;; esac
export TMPDIR="$out" TMP="$out" TEMP="$out"
gcc -m32 -std=c11 -O2 -ffreestanding -fno-builtin -fno-strict-aliasing \
    -fno-pie -no-pie -fno-stack-protector -fno-asynchronous-unwind-tables \
    -mno-mmx -mno-sse -mno-sse2 -mno-80387 -nostdlib -Wall -Wextra -Werror \
    -Wl,--build-id=none -T "$q/guest.ld" "$q/entry.S" "$q/guest.c" -o "$out/neo10.elf"
g="$b/ggml/src"
g++ -O2 -std=c++17 -Wall -Wextra -march=amdfam10 -DNDEBUG -DGGML_USE_CPU \
    -Isrc -Ivendor -Iinclude -Iggml/include -static-libstdc++ -static-libgcc \
    -Wl,--wrap=sqrtf "$q/qwen.cpp" "$b/src/libllama.a" "$g/libggml.a" -ldl \
    "$g/libggml-cpu.a" "$g/libggml-base.a" -pthread -lm -o "$out/neo10-worker"
python3 -IB - "$q/run.py" "$out/neo10.holo" <<'PY'
from pathlib import Path
import runpy
import sys
Path(sys.argv[2]).write_bytes(runpy.run_path(sys.argv[1])["packet"]())
PY
sha256sum "$out/neo10.elf" "$out/neo10-worker" "$out/neo10.holo"
