"""Offline white-box arithmetic tests. No model inputs or machine emulation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

import check_words
import pipeline

HERE = Path(__file__).resolve().parent

SOURCE = r"""
#include <stdio.h>
#include <string.h>
#include <openssl/sha.h>
#include "chain.c"
static int commits;
void v11_leaf_complete(void) { ++commits; }
void v11_sha256_bytes(const uint8_t *data,uint32_t n,uint8_t out[32]) { SHA256(data,n,out); }
int v11_sha_eq(const uint8_t a[32],const uint8_t b[32]) { return !memcmp(a,b,32); }
void v11_serial_putc(char c) { putchar(c); }
void v11_serial_puts(const char *s) { fputs(s,stdout); }
void v11_serial_put_u32(uint32_t x) { printf("%u",x); }
void v11_emit_json_begin(void) {}
void v11_emit_json_end(void) { puts(""); }
void ne15_register(void) {}
int v11_register_payload_module(const HoloModuleDesc *d,uint32_t n) { return d->opcode==n; }

int main(void) {
    uint32_t saved[4096],tape[4096],h[3];
    static uint32_t payload[4000000];
    uint8_t tag[32],first[32];
    if(fread(tape,sizeof tape,1,stdin)!=1) return 1;
    memcpy(saved,tape,sizeof tape);
    digest(tape,sizeof tape,first);
    while(fread(h,sizeof h,1,stdin)==1) {
        if(h[0]>sizeof payload || fread(payload,1,h[0],stdin)!=h[0]) return 2;
        commits=0;
        digest(payload,h[0],tag);
        tag[0]^=h[1];
        chain(tape,NULL,(uint8_t*)payload,h[0],first,tag,tag,h[0]+64,NULL);
        if(memcmp(saved,tape,sizeof tape) || (unsigned)commits!=h[2]) return 3;
    }
    return ferror(stdin)?4:0;
}
"""


def main(core):
    tmp = Path(os.environ["TMPDIR"]).resolve(strict=True)
    fs = subprocess.check_output(["findmnt","-n","-o","FSTYPE","-T",tmp],text=True).strip()
    if tmp.name!="payload" or "Scratch" not in tmp.parts or fs in ("tmpfs","ramfs",""):
        raise ValueError("managed disk allocation required")
    abi = core/"holo_v11_abi.h"
    manifest = json.loads((HERE/"manifest.json").read_bytes())
    if hashlib.sha256(abi.read_bytes()).hexdigest() != manifest["sources"][abi.name]:
        raise ValueError("header identity")
    binary = tmp/("check-chain-"+os.urandom(5).hex())
    subprocess.run(["gcc","-I",HERE,"-I",core,"-O2","-Wall","-Wextra","-Werror",
                    "-fsanitize=undefined","-fno-sanitize-recover=undefined","-x","c","-",
                    "-lcrypto","-o",binary],input=SOURCE.encode(),check=True)
    rng = np.random.default_rng(174006)
    raw = bytearray(rng.bytes(16384))
    initial = hashlib.sha256(raw).hexdigest()
    expected = []
    def add(data, status=0, bad_tag=0, oracle=None, repaired=0):
        raw.extend(np.array([len(data),bad_tag,int(not status)],"<u4").tobytes()+data)
        expected.append((status,oracle,repaired))

    def bits(x):
        return (np.asarray(x,"<f4").view("<u4")>>16).astype("<u2")
    for length in (1,4,6,8):
        x = bits(rng.normal(0,.25,(length,1024)))
        w = bits(rng.normal(0,.12,(128,1024)))
        k = rng.normal(0,.4,(128,4)).astype("<f4")
        w[34] = 4<<7
        w[53,1::2] = 0x8001
        k[53,2] = np.float32(1.1754944e-37)
        k[35,3] = np.nextafter(np.float32(0),np.float32(1))
        for mode in pipeline.MODES:
            packet = pipeline.packet(x,w,k,mode,117)
            if mode=="refuse":
                add(packet, 2)
            else:
                result = pipeline.emulate(x,w,k,mode,117,check_words.activation)
                add(packet,oracle=result,repaired=int(mode=="guarded"))
        add(packet,5,bad_tag=1)
        add(packet[:-4],5)
        add(packet[:16],5)
        w[-1,-1] = 0x7fc0
        add(pipeline.packet(x,w,k,"live",7),1)
    output = subprocess.run([binary],input=bytes(raw),stdout=subprocess.PIPE,check=True).stdout
    for line, (error, oracle, repaired) in zip(output.splitlines(), expected, strict=True):
        row = json.loads(line)
        if not (row["sha_tape_before"]==row["sha_tape_after"]==initial and
                row["tape_restored_exact"] and row["error"]==error and row["repaired"]==repaired):
            raise AssertionError((error,row["error"],row["repaired"]))
        if error:
            if "activation" in row or "stages" in row:
                raise AssertionError("output on failure")
        else:
            if not all(pipeline.compare_stages(row,oracle)) or bytes.fromhex(row["activation"])!=oracle[-1].tobytes():
                raise AssertionError("tensor mismatch")
    print(len(expected),"success and refusal cases on one 4096-word host array, exact restores")


if __name__=="__main__":
    main(Path(sys.argv[1]))
