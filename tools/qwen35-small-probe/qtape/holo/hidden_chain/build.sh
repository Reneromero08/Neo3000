#!/bin/sh
# Run from this directory with the managed disk payload as argument.
set -eu
out=${1:?managed build path}
test "$out" = "${TMPDIR:?}" && test -d "$out" || exit 2
flags=''
case "${CHECK_UNDEFINED:-0}" in
    0) ;;
    1) flags='-fsanitize=undefined -fno-sanitize-recover=undefined' ;;
    *) exit 2 ;;
esac
build() {
    c++ $flags -std=c++17 -O3 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror \
        -fPIC -shared -Wl,-z,defs "$@"
}
build compact.cpp -o "$out/compact.so"
python3 -B -W error qualify.py "$out/compact.so"
build reader.cpp -o "$out/reader.so"
build -DDIAGNOSTIC reader.cpp -o "$out/diagnostic.so"
