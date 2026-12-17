"""Retain every layer boundary in the existing full-depth native reference."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'block'))
from build_cpu import graph_pair, cpu, once


def instrument():
    g,w=graph_pair(0)
    g=once(g,'*boundary;', '*boundaries[24];')
    g=once(g,'if (!il) { boundary=cur;', '{ boundaries[il]=cur;')
    w=once(w,'*boundary=nullptr;', '*boundaries[24]={};')
    w=once(w,'require(boundary &&','for(auto boundary:boundaries) require(boundary &&')
    return g,w


if __name__=='__main__':
    cpu.specialize=instrument
    print(json.dumps(cpu.build(Path(sys.argv[1]).resolve()),sort_keys=True))
