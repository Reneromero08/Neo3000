"""Read exact V15 Git objects, overlay NEO's versioned vector protocol in memory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"v11"))
import build

REV = "46d75a34f2552c53f7ed4d8327ac8edf92df995a"
ABI = "holo_v11_abi.h"
LEGACY = "../holo_qemu_unified_4pillar_vm_v10.c"
MODES = {
    "flinch_boundary_guard": (55,160,1024),
    "factored_neural_patch": (57,96,2112),
    "taskholo_commonsense": (58,80,80),
}
DECL = """extern void neo_vector(uint32_t,volatile uint32_t *,const uint8_t *,uint32_t,
                       const uint8_t *,const uint8_t *,const uint8_t *);
"""


def digest(x):
    return hashlib.sha256(x).hexdigest()


def once(src,anchor,insert):
    if src.count(anchor)!=1:
        raise ValueError(anchor)
    return src.replace(anchor,insert)


def overlay(name,raw):
    if name=="v11_core_registry.c":
        # Isolated build. No pipeline entry, unknown flags or loose payload bounds.
        return once(raw,"64U + hdr.payload_bytes > pkt_len",
                    """hdr.payload_bytes != pkt_len-64U || hdr.flags || hdr.reserved ||
        !(hdr.opcode==42U || hdr.opcode==55U || hdr.opcode==57U || hdr.opcode==58U)""")
    for stem,(op,prior,bound) in MODES.items():
        if name!="plugin_"+stem+".c":
            continue
        decl = "static void run_op_"+stem+"("
        raw = once(raw,decl,DECL+decl)
        idx = raw.index("{",raw.index(decl))+1
        raw = raw[:idx]+f"""
    if (pay_len>=4U && pay[0]=='N' && pay[1]=='E' && pay[2]=='1' && pay[3]=='5') {{
        neo_vector({op}U,tape,pay,pay_len,sha_before,initrd_sha,holo_sha);
        return;
    }}
""" + raw[idx:]
        if op==57:
            raw = raw.replace("if (pay_len>=4U &&", "if (pay_len!=1160U || (pay_len>=4U &&",1)
            raw = once(raw,"pay[3]=='5') {","pay[3]=='5')) {")
        raw = once(raw,f"0U, 255U, {prior}U,",f"0U, {max(255,bound-1)}U, {bound}U,")
        if op==58:
            raw += "\n"+(HERE/"vector.c").read_text()
    return raw


def main(registry,out):
    dest = build.disk_directory(out)
    env = dict(os.environ,TMPDIR=str(dest),TMP=str(dest),TEMP=str(dest))
    pins,objects = {},[]

    def read(name):
        data = subprocess.check_output(["git","show",REV+":./"+name],cwd=registry)
        pins[name] = digest(data)
        return data

    def cc(name,src,lang="c"):
        path = dest/(name+".o")
        subprocess.run(build.CC+["-x",lang,"-c","-","-o",path],input=src,check=True,env=env)
        objects.append(path)

    units = json.loads(read("../unite_4pillars_grand_v15_results.json"))["modular_build"]["v15_source_sha256"]
    if len(units)!=20:
        raise ValueError("source inventory")
    asm = (build.BASE/"entry.S").read_bytes().replace(b"call neo_main",b"call kmain")
    cc("entry",asm.replace(b".skip 32768",b".skip 262144"),"assembler-with-cpp")
    abi,v10 = read(ABI),read(LEGACY)
    for name in units:
        if name==ABI:
            continue
        data = overlay(name,read(name).decode()).encode()
        data = data.replace(f'#include "{LEGACY}"'.encode(),v10)
        cc(name,data.replace(f'#include "{ABI}"'.encode(),abi))
    if not all(pins[n].startswith(h) for n,h in units.items()):
        raise ValueError("source drift")
    exe = dest/"neo.elf"
    subprocess.run(["gcc","-m32","-no-pie","-nostdlib","-Wl,--build-id=none,--gc-sections",
                    "-T",build.BASE/"guest.ld",*objects,"-o",exe],check=True,env=env)
    sizes = subprocess.check_output(["size","-A",exe],text=True)
    if max(int(r[1])+int(r[2]) for line in sizes.splitlines() if (r:=line.split()) and r[0]==".bss")>=0x04000000:
        raise ValueError("guest overlaps tape")
    print(json.dumps(dict(ags=REV,sources=pins,adapter=digest((HERE/"vector.c").read_bytes()),
                          builder=digest(Path(__file__).read_bytes()),guest=digest(exe.read_bytes())),
                     sort_keys=True,indent=2))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
