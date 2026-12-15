"""Make singleton IMRoPE coordinates explicit in the historical J capture only."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"jspace"))
import build_taps
PARENT = "cde238a1e545744428cb2463238d6379af6a1759af59649ac5a7695db9ef945b"


def build(dest):
    tmp = Path(os.environ["TMPDIR"]).resolve(strict=True)
    if dest.parent!=tmp or tmp.name!="payload" or "Scratch" not in tmp.parts:
        raise ValueError("use managed disk scratch")
    digest=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    if digest(build_taps.__file__)!=PARENT:
        raise ValueError("parent")
    read = build_taps.read
    def explicit(file,h):
        source = read(file,h)
        if file.name=="latent.cpp":
            source = build_taps.once(source,"        batch.embd=x.data();",
                """        batch.embd=x.data();
        require(llama_model_rope_type(model.get())==LLAMA_ROPE_TYPE_IMROPE,"IMRoPE");
        llama_pos coordinates[4]={0,0,0,0};
        batch.pos=coordinates;""")
        return source
    libs=json.loads((HERE/"worker_build.json").read_bytes())["artifacts"]
    with patch.object(build_taps,"read",side_effect=explicit):
        out=build_taps.build(dest)
    if any(out[k]!=v for k,v in libs.items() if k.endswith(".a")):
        raise ValueError("base libraries")
    return dict(artifacts=out,builder=digest(__file__),parent=PARENT)


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
