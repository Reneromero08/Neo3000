"""Rebuild the exact V16 standard, then link OP188. Never boots QEMU."""
import ast
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "natural"))
from build16 import build, check, hashfile, BASE, RELEASE


def main(root, out):
    build(root, out, True)
    import v16_build as v
    import v16_verify as verify
    d = out / 'v16'
    word = HERE.parent / 'guarded' / 'word.h'
    check(hashfile(word) == '27ae2c4b16def5bd61e0ab2fce91098d9d4f606c9345812d34d0366a69441c61', 'math')
    (d/'word_n.h').write_text(word.read_text().replace('project32(', 'project_n(')
        .replace('const uint16_t *w)', 'const uint16_t *w,unsigned width)').replace('i<1024','i<width'))
    registry = v.sources("standard", "snapshot")["v11_core_registry"]
    seam = '    v16_register_62();'
    check(registry.count(seam) == 1, 'registry')
    v.build.compile_unit('void block_register(void);\n' +
                         registry.replace(seam, seam+'\n    block_register();'), d/'reg.o')
    tree = ast.parse((root/'unite_4pillars_grand_v15_1.py').read_bytes())
    fn, = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name=='compile_vm_v151']
    files, = [ast.literal_eval(x.value) for x in fn.body if isinstance(x,ast.Assign)
              and isinstance(x.targets[0],ast.Name) and x.targets[0].id=='c_files']
    subprocess.run(['gcc', *v.h.CFLAGS_V151, '-I', root/'v11_modular_core',
                    '-I', d, '-fstack-usage','-c', HERE/'guest.c','-o',d/'guest.o'], check=True)
    subprocess.run(['ld','-m','elf_i386','-r','-o',d/'leaf.o',d/'reg.o',d/'guest.o'],check=True)
    elf = v.live.link(out,files,d/'leaf.o',d/'block.elf',overrides=d)
    check(v.wide.live.bounds(elf)['to_tape'] > 45<<20,'tape separation')
    verify.verify()
    pins = {p.name:hashfile(p) for p in (HERE/'guest.c', Path(__file__),elf,d/'guest.o')}
    print(json.dumps(dict(pins, standard=BASE, release=RELEASE), sort_keys=True))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
