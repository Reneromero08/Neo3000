#!/bin/sh
# Run from this directory with the managed disk payload as argument.
set -eu
out=${1:?managed build path}
test "$out" = "${TMPDIR:?}" && test -d "$out" || exit 2
build() {
    c++ -std=c++17 -O3 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror \
        -fPIC -shared -Wl,-z,defs "$@"
}
build compact.cpp -o "$out/compact.so"
python3 -B -W error qualify.py "$out/compact.so"
