"""Offline build of the combined OP195 exact V16 guest."""
import importlib.util
import inspect
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(ok, why):
    if not ok:
        raise ValueError(why)


def replace_once(text, old, new, why):
    require(text.count(old) == 1, why)
    return text.replace(old, new)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, 'module ' + name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def exact_cli(d):
    d = Path(d)
    require(d.is_dir() and not any(d.iterdir()), 'exact out')
    subprocess.run([sys.executable, '-IB', str(HERE / 'exact.py'),
                    str(d.resolve())], cwd=str(HERE), check=True)


def prepare_exact(d):
    exact_headers = Path(d).parent / 'exact_headers'
    if exact_headers.exists():
        require(exact_headers.is_dir() and not any(exact_headers.iterdir()),
                'exact headers')
    else:
        exact_headers.mkdir(parents=True)
    return exact_headers


def install_exact_headers(exact_headers, d):
    exact_headers = Path(exact_headers)
    d = Path(d)
    for name in ('rotary.h', 'word_n.h'):
        (d / name).write_bytes((exact_headers / name).read_bytes())


def combined_source(exact_headers=None):
    natural = HERE.parent / 'natural' / 'natural.c'
    guest = (HERE.parent / 'loop' / 'guest.c').read_text()
    guest = replace_once(guest, '#include "../natural/natural.c"',
                         '#include "' + str(natural) + '"', 'natural include')
    guest = replace_once(guest, 'r->magic==189', 'r->magic==195',
                         'request magic')
    guest = replace_once(guest, 'void loop_image(unsigned start,unsigned end)',
                         'void catinf_image(unsigned start,unsigned end)', 'image name')
    guest = replace_once(guest, 'void loop_register(void)',
                         'void catinf_register(void)', 'register name')
    guest = replace_once(guest, 'static const HoloModuleDesc desc={189,"NEO_LOOP",',
                         'static const HoloModuleDesc desc={195,"NEO_CATINF",',
                         'descriptor')
    guest = replace_once(guest, 'v11_register_payload_module(&desc,189);',
                         'v11_register_payload_module(&desc,195);', 'register opcode')
    guest = replace_once(guest,
                         'v11_serial_puts("{\\"opcode\\":189,\\"before\\":\\"");',
                         'v11_serial_puts("{\\"opcode\\":195,\\"before\\":\\"");',
                         'json opcode')
    guest = replace_once(
        guest,
        '            err=infer(weights,r->input,r->fault);',
        '            cat_mode=r->fault;\n'
        '            cat_fired=0; cat_error=0; cat_count=0;\n'
        '            err=infer(weights,r->input,0);',
        'cat infer',
    )
    guest = replace_once(
        guest,
        '            erase(backing,sizeof(backing));',
        '            erase(backing,sizeof(backing));\n'
        '            if(r->fault==0 || r->fault==3) {\n'
        '                if(cat_error || cat_count!=48ULL*3584*1024 ||\n'
        '                   (r->fault==3 && !cat_fired)) err=104;\n'
        '            } else if(r->fault==1) {\n'
        '                if(cat_error || cat_count!=0) err=105;\n'
        '            } else if(r->fault==2) {\n'
        '                if(!err || !cat_error) err=106;\n'
        '            }',
        'cat assertions',
    )
    guest = replace_once(
        guest,
        '_Static_assert(USED<=HOLO_V11_BUS_BASE && sizeof(Request)==18472,"loan and wire");',
        '_Static_assert(USED<=HOLO_V11_BUS_BASE && sizeof(Request)==18472,"loan and wire");\n'
        '_Static_assert(USED==3584 && 48ULL*3584*1024==176160768ULL,"exact count");',
        'static assertions',
    )
    if exact_headers is not None:
        loop_header = (Path(exact_headers) / 'loop.h').resolve()
        guest = replace_once(guest, '#include "loop.h"',
                             '#include "' + str(loop_header) + '"',
                             'loop include')
    return guest


def write_combined(d):
    d = Path(d)
    exact_headers = d.parent / 'exact_headers'
    (d / 'combined.c').write_text(combined_source(exact_headers))


def main(root, out):
    b = load_module('catinf_build', HERE / 'build.py')
    old_path = sys.path[:]
    sys.path.insert(0, str(HERE))
    try:
        exact = load_module('catinf_exact', HERE / 'exact.py')
    finally:
        sys.path[:] = old_path
    require(Path(exact.__file__).resolve() == (HERE / 'exact.py').resolve(),
            'exact import')
    src = inspect.getsource(b.main)
    src = replace_once(
        src,
        '    headers(d)',
        '    exact_headers = prepare_exact(d)\n'
        '    exact_cli(exact_headers)\n'
        '    install_exact_headers(exact_headers, d)\n'
        '    write_combined(d)',
        'headers',
    )
    src = replace_once(src, "HERE/'guest.c'", "d/'combined.c'", 'guest')
    require('headers(d)' not in src and "HERE/'guest.c'" not in src, 'template')
    ns = dict(vars(b))
    ns['exact_cli'] = exact_cli
    ns['prepare_exact'] = prepare_exact
    ns['install_exact_headers'] = install_exact_headers
    ns['write_combined'] = write_combined
    exec(compile(src, str(HERE / 'build.py'), 'exec'), ns)
    return ns['main'](root, out)


if __name__ == '__main__':
    require(len(sys.argv) == 3, 'usage: build_exact.py ROOT OUT')
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
