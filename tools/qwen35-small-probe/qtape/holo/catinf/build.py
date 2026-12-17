"""Build the V16 CATINF guest (opcode 195) with the loop build machinery."""
import ast
import ctypes
from pathlib import Path
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'natural'))
from build16 import build, check, hashfile, BASE, RELEASE


def replace_once(text, old, new, why):
    check(text.count(old) == 1, why)
    return text.replace(old, new)


def headers(d):
    word = HERE.parent/'guarded/word.h'
    check(hashfile(word)=='27ae2c4b16def5bd61e0ab2fce91098d9d4f606c9345812d34d0366a69441c61','word')
    (d/'word_n.h').write_text(word.read_text().replace('project32(', 'project_n(')
        .replace('const uint16_t *w)', 'const uint16_t *w,unsigned width)').replace('i<1024','i<width'))
    # Two fixed positions. M-RoPE sections 11,11,10,0 all use the same axis value.
    lib = ctypes.CDLL('libm.so.6')
    F = ctypes.c_float
    for name in ('cosf','sinf','powf'):
        f = getattr(lib,name)
        f.argtypes = [F]*(2 if name=='powf' else 1)
        f.restype = F
    angle = F(1)
    table = []
    for j in range(32):
        for v in (lib.cosf(angle),lib.sinf(angle)):
            table.append(hex(ctypes.c_uint32.from_buffer_copy(F(v)).value))
        angle = F(angle.value*lib.powf(1e7,-2/64))
    (d/'rotary.h').write_text('static const F phase[64]={'+','.join(table)+'};\n')

    # Reuse loop/attention.h and loop/loop.h unchanged in substance, while
    # pointing attention.h at catinf/model.h and recording the layer/position
    # needed by the one-shot catalytic fault latch.
    loop = HERE.parent/'loop'
    attention = (loop/'attention.h').read_text()
    model_include = '#include "'+str(HERE/'model.h')+'"'
    attention = replace_once(attention, '#include "model.h"', model_include, 'attention include')
    (d/'attention.h').write_text(attention)
    lp = (loop/'loop.h').read_text()
    faults = """            if(fault==1) for(unsigned j=0;j<BANK;j++) gdn_write_cell(j,0);
            if(fault==2) for(unsigned j=KEY;j<FEED;j++) gdn_write_cell(j,0);
            if(fault==3) for(unsigned j=FEED;j<USED;j++) loan[j]^=SIGN;"""
    lp = replace_once(lp, faults, '            (void)fault;', 'fault block')
    call = """            const void *p=model+offsets[il];
            if((il&3)==3) attention(p,il/4,pos);"""
    call2 = """            const void *p=model+offsets[il];
            cat_layer=il; cat_pos=pos;
            if((il&3)==3) attention(p,il/4,pos);"""
    lp = replace_once(lp, call, call2, 'layer call')
    (d/'loop.h').write_text(lp)


def main(root, out):
    build(root, out, True)
    import v16_build as v
    import v16_verify as verify
    d = out/'v16'
    headers(d)
    registry = v.sources("standard","snapshot")["v11_core_registry"]
    seam = '    v16_register_62();'
    mod = '    const uint8_t *pkt = (const uint8_t *)mod->mod_start;'
    check(registry.count(seam)==registry.count(mod)==1,'registry')
    registry = registry.replace(seam,seam+'\n    catinf_register();').replace(mod,
        '    if (mbi->mods_count==2) catinf_image(mod[1].mod_start,mod[1].mod_end);\n'+mod)
    v.build.compile_unit('void catinf_register(void); void catinf_image(unsigned,unsigned);\n'+registry,d/'reg.o')
    tree = ast.parse((root/'unite_4pillars_grand_v15_1.py').read_bytes())
    fn, = [f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='compile_vm_v151']
    files, = [ast.literal_eval(x.value) for x in fn.body if isinstance(x,ast.Assign)
              and isinstance(x.targets[0],ast.Name) and x.targets[0].id=='c_files']
    subprocess.run(['gcc',*v.h.CFLAGS_V151,'-I',root/'v11_modular_core','-I',d,
                    '-fstack-usage','-c', HERE/'guest.c','-o',d/'guest.o'],check=True)
    subprocess.run(['ld','-m','elf_i386','-r','-o',d/'leaf.o',d/'reg.o',d/'guest.o'],check=True)
    elf = v.live.link(out,files,d/'leaf.o',d/'catinf.elf',overrides=d)
    check(v.wide.live.bounds(elf)['to_tape']>32<<20,'tape separation')
    verify.verify()
    print(json.dumps(dict(guest=hashfile(elf),standard=BASE,release=RELEASE,phase=hashfile(d/'rotary.h'))))


if __name__=='__main__':
    if sys.argv[1]=='headers':
        headers(Path(sys.argv[2]))
    else:
        main(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
