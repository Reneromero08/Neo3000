# CatCAS vector input experiment

## Frozen question

`neo-qwen35-08b-catcas-port-2026-12-14` tests whether one ten-bit
transcript can drive two Qwen lookups through individually projected
embeddings while preserving the direct route's entire output distribution.
The predecessor is `7029e64838310ddc20d483be8edfbde808b764bc`. Verify
`lab/qwen35-08b-adaptive.json` against SHA-256
`80a6e1cd2cbc128a6e3256c45a940d372fa1ad415f442eab54c5436e141993f7`
before contact. The old result is closed. This study is separate from
Agents-A1 and the closure-summary experiment.

The worker borrows an occupied attention K byte only while synchronized,
asks the existing five adaptive questions and restores the byte before
every forward. The first three replies select two further questions by
their equality pattern. This is a fixed policy. Compare its exact recovery
count with every fixed pair of distinct follow-ups on the fourth input,
keeping the same first three questions. This comparison is specific to
these two permutations of four elements.

Pass the five two-bit replies to one static Linux-user QEMU process once.
That process sees the eight public vector factors, the word and fixed slot
or edit commands. It receives no text, model outputs or answer key. It
unranks one address at a time from equality constraints, infers a missing
fourth symbol by bijectivity and returns only a 1,024-float input vector.
It neither calls the table decoder nor retains a reconstructed F/G pair.
The ten-bit word, a scalar rank during reads, the equality tests and the
tap selectors are classical information. The host keeps an initial word
for verification, the source fixture for acquisition and later controls,
and four actual predicted intermediate symbols. This is no claim of
hidden intermediate custody.

Use Eigen Buddy's centered projection on eight fixed BF16 embedding rows,
keeping seven directions plus the mean. Check the canonical HoloLinear
orientation with all eight one-hot inputs. `port.holo` holds two flat
F64 factors in a data-only safetensors container. This narrow reader
does not load arbitrary .holo dialects. The stored factors cost 66,048
bytes plus their header, more than the 16,384 raw BF16 bytes. There is
no claim of compression. A projection emits an ordinary F32 vector and
the same text RoPE coordinates as native token lookup.

## Experiment and stopping rule

The model is the [pinned 0.8B BF16 pilot](README.md), with F16 K/V and
six CPU threads. Offload 24 transformer layers to the GTX 1050 through
Vulkan. Keep the input embeddings, output head and hybrid cache on CPU.
Preserve identical model, device, prefix, scaffold, singleton value batch
boundaries, query order and decision rule across both arms. The comparator
uses ordinary input IDs from the supplied tables. Both routes still
process four full rows for each stage. A compact classical encoding of
the two permutation ranks costs ten bits and suffices for the same task.

Run the following once, in order.

1. Use the original two tables from the predecessor. Ask all four
   questions. Give G the actual choice from F. Separately rotate those
   four choices by one and ask G again.
2. Reverse the F inputs and measure. Undo the reversal, cycle the G
   inputs by `[1,3,0,2]` and measure. Apply its inverse. All updates
   inside the emulated process act on the encoded state.
3. Reverse the presentation, measure, and then return to the original
   presentation. Check the three completed generations of the common
   Phase-QEMU software return contract. Its digest is the exact word.
   The comparison releases the receipt after each return. Interim vectors
   are provisional until closure. Run the disabled relay check.
4. Run four fresh native controls last, with no repeated return or wrong
   feedback. Verify all source K/V and recurrence digests and physical
   slots after each fork group. Close all three sequences and the process.
   Check stable backing. Allocator metadata and live GPU state are closed
   or discarded. No host, PCI device or physical tape restoration claim.

Reject a claim of exact equivalence unless each arm obtains 16/16
intermediate and 16/16 final decisions both constrained and unrestricted,
each true edit changes four answers, row order changes none, wrong
feedback changes four, same-key G records are invariant, all 32 paired
records and all eight post-return records agree bit for bit, and all 76
complete logit buffers are finite. Require the kernel, receipt, closure,
resource and disabled-read checks. No retry of a consumed identity.
No learned decompression, speed, memory, general reasoning, physical
phase effect or unbounded scaling claim follows.

## Offline reproduction

Use the assigned Neo checkout. Set `LAB` to the existing AGS
`THOUGHT/LAB`, `MODEL` to the pinned GGUF and `QEMU` to an x86-64
Linux-user emulator. No system VM or model server is involved.
The three Lab input blobs at the time of the experiment are

| Lab source | Git blob |
| --- | --- |
| `CAT_CAS/_lib/qemu/phase_tape_common.h` | `9ded1bf7d64597149c5e3861fa0f4e6aebaf90a6` |
| `EIGEN_HOLO/eigen_buddy/_lib/alignment/eigen_compress.py` | `d2c555bbd1124ba4c9fe3c8f5d0650ce5b6b702d` |
| `EIGEN_HOLO/holo/weights/lib/holo_linear_spec.py` | `c4e995d7d94ade3896072168b595ceb72f993d29` |

Keep compiler temporary data on disk. The model-free C++ check needs
only the common contract. The optional full vector check reads the GGUF
and extracts eight embedding rows, with no inference.

```sh
cmake -S tools/qwen35-small-probe -B build/catcas-vk -G Ninja \
  -DNEO_CATCAS=ON -DNEO_CATCAS_VULKAN=ON -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG -march=amdfam10" \
  -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG -march=amdfam10" \
  -DCMAKE_EXE_LINKER_FLAGS="-static-libstdc++ -static-libgcc" \
  -DGGML_NATIVE=OFF -DGGML_SSE42=OFF -DGGML_AVX=OFF -DGGML_AVX2=OFF \
  -DGGML_AVX512=OFF -DGGML_FMA=OFF -DGGML_F16C=OFF -DGGML_BMI2=OFF \
  -DGGML_LLAMAFILE=OFF
cmake --build build/catcas-vk --target neo-catcas -j 1
g++ -std=c++17 -Wall -Wextra -Werror -march=amdfam10 -O2 -static \
  -I"$LAB/CAT_CAS/_lib/qemu" tools/qwen35-small-probe/phase-port.cpp \
  -o build/catcas-vk/phase-port
"$QEMU" build/catcas-vk/phase-port --self-test
OPENBLAS_NUM_THREADS=1 python3 -IB scripts/catcas_factors.py \
  "$LAB" "$MODEL" build/catcas-vk/port.holo
python3 -IB scripts/test_catcas.py
OPENBLAS_NUM_THREADS=1 python3 -IB scripts/test_catcas.py --guest \
  "$QEMU" build/catcas-vk/phase-port build/catcas-vk/port.holo "$MODEL" "$LAB"
```

The dedicated executable targets x86-64 Linux with glibc and a Vulkan
SDK including glslc and SPIR-V headers. Keep the ordinary guarded build
in its own build directory. The live job uses the CatCAS service entry
point in `scripts/catcas_job.py`. It accepts an explicit commit, backend
and SHA-256 manifest for the installed components. Run as the non-root
lab user in the dedicated deployment directory, with the render group
and a process-local NVK driver. The service checks unlimited memory,
swap and address space, all six CPU affinities, available RAM and disk,
model hash, the emulated port, native cache and BF16 matrix products
before claiming a unique result. The supervisor stops only its own
worker on system memory distress. No system configuration is needed.

After the service exits, copy the sealed packet byte for byte into
`lab/qwen35-08b-catcas-port.json` and verify `python3 -IB scripts/check_catcas.py`.
The scoring keys remain on the analysis side.

## Frozen startup intervention

The port result at `3260718` failed on the first projected fork. The only
different second-stage query followed its first incorrect prediction.
The original protocol above misdescribed a placement detail. The fixed
`n_gpu_layers=24` setting assigns blocks 1 through 23 and the output head
to the GTX 1050, with block 0, input embeddings and K/V on the host.
This split stays fixed.

`neo-qwen35-08b-catcas-startup-2026-12-14` asks whether first-fork
disagreement tracks ordering under a controlled intervention. Use a
fresh pair `MJKL` and `DABC` with the original edits, inverses and
matched controls. Hold the 65-token prefix fixed. Start four independent
processes sequentially, each with a new QEMU port and model context.
The service and kernel file cache are shared. Cold means a fresh model
process without a practice fork. No process consumes earlier predictions.

| Order | First scored route | Practice |
| --- | --- | --- |
| 1 | Native | None |
| 2 | Projected | Yes |
| 3 | Projected | None |
| 4 | Native | Yes |

Practice adds a native P–S lookup using V, W, T and U on a private fork,
costing 19 table positions plus two question positions. Record the
finite terminal fingerprint, discard the fork, then verify the prefix
and acquire the actual word. There is no score-dependent selection.
The first scored route is followed by the remaining panel, 76 scored
observations in each process. The native-first arms move only the native
joint case to the front. Include all four arms even on a quality miss.
Stop on a worker, resource or transport failure. No retries.

Support the specific first-fork hypothesis only if both cold arms differ
from return on at least one of their first four F fingerprints while the
other joint route agrees 8/8 with return, both practice panels pass every
original gate, and their scored records match each other exactly. The
prespecified signature concerns ordering on this device. It cannot
identify a GPU driver bug or generalize to other weights or hardware.
If all arms agree, the initial discrepancy was not reproduced. Run
`python3 -IB scripts/check_catcas.py --startup` after the job exits.
