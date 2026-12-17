"""Inspect direct x86 control flow reachable from OP189 in the linked guest."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def inspect(elf):
    text=subprocess.check_output(['objdump','-d','--no-show-raw-insn',elf],text=True)
    fn=None
    functions=defaultdict(list)
    for line in text.splitlines():
        m=re.fullmatch(r'[0-9a-f]+ <(.+)>:',line)
        if m:
            fn=m[1]
        elif fn and (m:=re.fullmatch(r'\s*([0-9a-f]+):\s+([a-z0-9]+)\s*(.*)',line)):
            functions[fn].append((int(m[1],16),m[2],m[3]))
    todo=['execute']
    visited=set()
    ports=[]
    while todo:
        f=todo.pop()
        if f in visited:
            continue
        visited.add(f)
        if not functions[f]:
            raise ValueError('unknown symbol '+f)
        for i,(addr,ins,arg) in enumerate(functions[f]):
            if ins.startswith(('call','j')):
                label=re.search(r'<([^>+]+)',arg)
                if not label:
                    raise ValueError(f'indirect transfer {f} {addr:x} {arg}')
                todo.append(label[1])
            if ins.startswith('rep') and arg.startswith(('ins','outs')):
                ins=arg.split()[0]
            if re.fullmatch(r'(?:in|out)s?[bwl]?',ins):
                # Only the reviewed transmitter patterns in the pinned ELF.
                window=[row[1:] for row in functions[f][i-2:i]]
                register='0x3fd' if ins=='in' else '0x3f8'
                valid=window[-1]==('mov','$'+register+',%edx')
                if f=='v11_serial_putc':
                    valid=window[0]==('mov','$'+register+',%edx') and window[1] in (
                        ('lea','0x0(%esi),%esi'),('mov','%ecx,%eax'))
                if f=='v16_write' and ins in ('out','outsb'):
                    valid=(('mov','%ebp,%edx') in window and
                           [r[1:] for r in functions[f] if r[2].endswith(',%ebp')]==
                           [('mov','$0x3f8,%ebp')]*2)
                if not valid or ins not in ('in','out','outsb'):
                    raise ValueError(f'unexpected port {f} {addr:x} {window}')
                if ins=='in' and functions[f][i+1][1:]!=('test','$0x20,%al'):
                    raise ValueError('unexpected UART status use')
                ports.append((f,hex(addr),ins,register))
    if len(ports)!=10 or 'v11_inb' in visited:
        raise ValueError('unexpected I/O surface')
    return dict(elf=hashlib.sha256(elf.read_bytes()).hexdigest(),
                direct_closure=sorted(visited),io=sorted(ports))


if __name__=='__main__':
    print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=2))
