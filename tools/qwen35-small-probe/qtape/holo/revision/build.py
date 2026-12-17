"""Specialize the frozen OP189 loop at two explicit decision points."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'loop'))
import build as loop


def headers(d):
    base_headers(d)
    source=(HERE.parent/'loop/loop.h').read_text().removeprefix('#include "attention.h"')
    start=source.index('            if(fault==1)')
    end=source.index('        }',start)
    source=source[:start]+"""            if(fault==1) for(unsigned j=FEED;j<USED;j++) gdn_write_cell(j,0);
            bank_seal(1);
            const F *late=request->probes[choices[0]];
            for(unsigned j=0;j<WIDTH;j++) x[j]=plus32(gdn_read_cell(FEED+j),late[j]);
"""+source[end:]
    seam='        witness(pos*25+24);'
    loop.check(source.count(seam)==1,'decision seam')
    source=source.replace(seam,seam+"""
        choices[pos]=choose(pos);
        if(!pos && fault==2) choices[0]^=1;
        if(pos) for(unsigned i=0;i<16;i++) consumed[i]=request->outputs[choices[1]][i];""")
    (d/'policy_loop.h').write_text(source)


if __name__=='__main__':
    base_headers=loop.headers
    loop.headers=headers
    loop.HERE=HERE
    loop.main(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]))
