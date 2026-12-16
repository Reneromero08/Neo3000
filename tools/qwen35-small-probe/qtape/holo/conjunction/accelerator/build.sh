#!/usr/bin/env bash
set -euo pipefail
: "${TMPDIR:?managed disk build path}" "${SDK:?SDK usr directory}"
export LD_LIBRARY_PATH="$SDK/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
"$SDK/bin/glslc" --target-env=vulkan1.1 -O signs.comp -o "$TMPDIR/signs.spv"
gcc -O3 -std=gnu11 -fno-fast-math -fno-strict-aliasing -Wall -Wextra -Werror \
    -I"$SDK/include" -pthread audit.c -Wl,-l:libvulkan.so.1 -lm -o "$TMPDIR/signs"
