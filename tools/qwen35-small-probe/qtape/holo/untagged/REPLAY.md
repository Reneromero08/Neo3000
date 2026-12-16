# Replaying the tag-free result

Use the Neo3000 root at or after the published study with its Git history.
Run offline, without QEMU or model weights, for evidence verification. The
scripts read only the committed records and the same digits.csv.gz used
by earlier retrieval studies. The original draw used NumPy 2.3.5. The
historical exclusions reconstruct earlier keyed draws, so a compatible
NumPy random generator and linear algebra stack are necessary.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
U=tools/qwen35-small-probe/qtape/holo/untagged
DIGITS="../agent-governance-system/.venv-linux/lib/python3.14/site-packages/sklearn/datasets/data/digits.csv.gz"
python3 -B "$U/adjudicate.py" "$DIGITS"
~~~

The script first checks the Git prediction seal, file hashes, module
lineage, prior fit and array hashes, before/after safety receipts, draw
commitments and anonymous row order. It evaluates the actual stored
integer words against an offline control and the closed form for
each dirty origin, then checks all published statistics. A separate
scalar vote path uses digit indices and compensated sums.

The prediction seal precedes the key opening. The scores concern
two-vector identity. The deployed model, frozen weights, calibration
matrices and fit archive stay on CatCAS. No offline verifier
can attest the hardware, recover unrecorded device behavior or prove
someone privileged never opened a key. For a fresh replication, register
new IDs and new source material. The current one-use receipts are closed.

## Synthetic cross-check without hardware

With GCC and OpenSSL development headers, set TMPDIR to a new managed
disk-backed scratch payload and KB to the AGS knowability_bridge source
root containing the verified V15.1 ABI. Use a fresh output name.

~~~sh
gcc -std=c11 -Wall -Wextra -Werror -O1 -g -no-pie \
  -fno-omit-frame-pointer -fsanitize=address,undefined \
  -fno-sanitize-recover=all -I "$KB/v11_modular_core" \
  "$U/host_test.c" -o "$TMPDIR/host-test" -lcrypto
python3 -B "$U/test_stream.py" "$TMPDIR/host-test" "$DIGITS" -v
python3 -B "$U/pairs.py" "$TMPDIR/host-test"
~~~

The test driver includes the exact guest C leaf with a local stdio
substitute for the guest UART. OpenSSL supplies a second SHA-256
implementation. The host-only test oracle maintains a complete clean
memory copy for byte comparisons and two sentinel words outside the
tape. The live guest does not have this additional copy. Tests include
invalid keys, invalid values, invalid query pairs, corrupted input
digests, live bit corruption, altered evidence and 8,192-write sequences.

The second test, pairs.py, was added after opening. With Python's
standard library it streams 8,192 distinct synthetic integer vectors.
It independently checks all 12 ordered pairs against a four-slot table
and the integer Gram matrix. A stays cold after write 1. The other
addresses change. All six committed states must match across runs,
including the final digest
76a38793f368f720e1ac9fdd2e2c62526e591294adde82b974804e9e66c8fd08.
Only the synthetic host process uses this input. It adds no blind frames.

## Build reproducibility

The link step checks the existing V15.1 guarded sources and integration
receipts before attaching OP163. The build does not boot a machine. The
second command uses the pinned prebuilt CatCAS CPU libraries in this
checkout. Use separate fresh output names, still under the same payload.

~~~sh
python3 -IB "$U/guest_build.py" "$KB" "$TMPDIR/tagless-guest" > "$TMPDIR/guest-build.txt"
cmp "$TMPDIR/tagless-guest/pins.json" "$U/guest.json"
python3 -IB "$U/native_build.py" "$TMPDIR/tagless-native" > "$TMPDIR/native-build.json"
cmp "$TMPDIR/native-build.json" "$U/native.json"
~~~

The first script builds a stand-alone NEO extension, leaving AGS unchanged.
The second uses the previously archived four-block graph and only extends
the instrumented sequence budget. Neither touches the deployed inference
engine. Build digests can depend on the compiler and pinned object versions.

## Audit boundaries

* The one-use encoder receives numeric camera inputs, has the schedule
  and fitted receiver blocked, and checks old public references twice.
  A second integer implementation verifies each projection.
* The tape process reads the sealed J values and operand schedule. It
  cannot open the model, fitted receiver, hidden vectors or source images.
  The kernel receives numerical operands over the existing V11 UART.
  A history has a fixed 20-byte config for its batch, plus a 64-byte
  initrd header. Tags in the transport are cryptographic checks over
  a block of bytes. There is no numerical write-time tag in a value.
* The native probe sees the same J bank and independently generates
  the write corrections from its current head state. It never consumes
  a guest read. Its 576-position context is additional CPU machinery.
* The mixer can see sealed outputs and unlabelled J inputs but cannot
  open the fit. The receiver receives one anonymous matrix of 32-vectors
  with the order, raw banks, source and schedule blocked. It checks the
  same predictions after reversing row order and via a second set of
  forward equations.
* The local oracle runs after the prediction seal. It has access to inputs
  and answers and allocates arrays for verification. Neither its memory
  nor the growth of evidence on disk counts as streaming state.
