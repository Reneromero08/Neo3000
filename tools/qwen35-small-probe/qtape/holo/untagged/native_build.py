"""Extend only the position range of the sealed Qwen read tap, without changing the graph."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"address"))
import tap_build

build=tap_build.build


def compile_native(dest):
    graph,worker=tap_build.specialize()
    pin=json.loads((HERE.parent/"address/build.json").read_bytes())
    if pin["graph"]!=build.sha(graph.encode()) or pin["input"]!=build.sha(worker.encode()):
        raise ValueError("tap changed")
    worker=build.once(worker,"cp.n_ctx=cp.n_batch=cp.n_ubatch=64;",
                      "cp.n_ctx=576; cp.n_batch=cp.n_ubatch=64;")
    worker=build.once(worker,"require(step<8 &&","require(step<576 &&")
    with patch.object(build,"sources",return_value=(graph,worker)):
        meta=build.build(dest)
    return dict(meta,source=build.sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(compile_native(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
