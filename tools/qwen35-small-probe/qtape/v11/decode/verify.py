"""Audit the archived CatCAS proof without a model, service or guest."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cycle as c
from cycle import need, digest

RECORD = HERE.parents[4]/"lab/qwen35-08b-v11-greedy32.json"
PIN = "5901c8a9f3436ec5719d60c60c8a66be3e2acaf1ba8b28fed982f9bbac221f81"
COMMIT = "b517057c50448f19330dac2d407ec8cb8134aead"
IMAGES = {
    "control": "b1a80f32d0a3c90ef84e3886a57505aa0116e93bbb2007085b7e79144d5813d7",
    "joint": "ff207859042cd3ccc41b807367ebb191c37d3f8950dee75af145f9ca7d839827",
    "rows": "e1dc4eea5ee07b4efabe3f15286eb2b0be8643fa60da579578459e96af39ae5c",
    "fault": "11d6f83ff565240677f9d3c650269616ad98ebe5b7f9a46916a1d8ff480e6692",
    "worker": "2aa882455730b3a611a57928e0d24554ad962d6e764a23825c7ebc80062dc24d",
    "driver": "90da256a5b9f88c549d13104327c6362a41c242c4b3589cb5dd0f9018768620e"
}


def check_binding(packet, rebuild=None):
    manifest = packet["manifest"]
    need(packet["id"]==c.ID and manifest["commit"]==COMMIT and packet["model"]==c.GGUF
         and packet["prompt"]==c.PROMPT.decode() and packet["returncode"]==0
         and packet["qemu"]=="d3c1a558ad220e77a4412048c8d96b44f8c2b41c7ad2a4ecfe522a4b122fe067",
         "deployment")
    files = manifest["files"]
    need(set(files)==set(IMAGES)|set(c.PINS), "components")
    for k,h in {**c.PINS,**IMAGES}.items():
        path, observed = files[k]
        need(h==observed and Path(path).parent==Path("bin") and path.endswith("-"+h[:14]),k)
    need(c.sha(c.__file__)==IMAGES["driver"], "changed driver")
    if rebuild:
        for name in ("joint","rows","fault","control"):
            need(c.sha(rebuild/"kernel"/(name+".elf"))==IMAGES[name], name)
        need(c.sha(rebuild/"cpu"/"worker")==IMAGES["worker"], "worker")
    g = packet["guard"]
    need(g["swap_peak_bytes"]==g["events"]["oom"]==g["events"]["oom_kill"]==0
         and g["min_available_bytes"]>2<<30 and g["initial_available_bytes"]>12<<30,
         "memory guard")
    pre = packet["controls"]
    r = pre["registry"]
    need((r["stock"],r["joint"],r["rejected"],r["stopped_on_dirty"])==(41,42,12,True)
         and r["chain"]=="782eae70117a3a075c64a0a4ac8347e4afd91b63404fd5144ff8f6a35adaed8f"
         and r["mixed"][0]==r["mixed"][1]!=r["mixed"][2], "registry")
    need(pre["guest"]==dict(exact="7da384e2c21d386c4d0ead33fe9b85ebf2676fb9a52c382696e178892b72052f",
         rejected=["omit","stale","nonfinite","bad_model"]), "synthetic controls")


def word(s):
    raw = bytes.fromhex(s)
    need(len(raw)==32 and raw!=bytes(32),"digest")
    return raw


def trajectory(arm, guest):
    ids = arm["ids"]
    need(0<len(ids)<=224 and all(type(k) is int and 0<=k<c.V for k in ids),"prompt ids")
    prior = c.MASK
    need(len(arm["records"])==c.STEPS, "early end")
    if guest:
        owner = word(arm["owner"])
        domain = digest(c.ID.encode()+c.PROMPT+struct.pack("<%dI"%len(ids),*ids))
        root = digest(c.packet(word(arm["head"]),c.V,domain))
        need(root==word(arm["root"]) and arm["address"]<=c.TAPE
             and arm["address"]+c.V*2048>=c.TAPE+16384 and arm["returned"]==16384,
             "tensor or tape binding")
        off = bytes.fromhex(arm["disabled"])
        need(off==bytes(4)+digest(bytes(4*c.V)), "disabled vector")
    tokens, pieces, scores = [], bytearray(), []
    for i,row in enumerate(arm["records"]):
        t = row["token"]
        need(row["step"]==i and row["prior"]==prior and row["pos"]==len(ids)+i-1 and
             (row["cut"]>0)==guest and type(t) is int and 0<=t<c.V and
             (i==c.STEPS-1 or not row["eog"]), "feedback path")
        need(math.isfinite(row["first"]) and math.isfinite(row["second"])
             and row["first"]>=row["second"], "top scores")
        for k in ("hidden","bf16"):
            word(row[k])
        if guest:
            raw = bytes.fromhex(row["receipt"])
            need(len(raw)==216 and digest(raw[:184])==raw[184:] and
                 struct.unpack("<3I2fI",raw[:24])==(i,prior,t,row["first"],row["second"],3)
                 and raw[24:56]!=bytes(32) and raw[152:184]==owner and
                 len({owner,raw[88:120],raw[120:152]})==3 and raw[56:88]!=off[4:], "guest receipt")
            scores.append(raw[56:88])
        else:
            scores.append(word(row["scores"]))
        pieces.extend(bytes.fromhex(row["piece"]))
        tokens.append(t)
        prior = t
    return tokens, pieces, scores

def grade(packet, rebuild=None):
    check_binding(packet,rebuild)
    run = packet["result"]
    need("failure" not in run, "failed contact")
    a,b = run["guest"],run["native"]
    ids, text, scores = trajectory(a,True)
    controls, native_text, native_scores = trajectory(b,False)
    need(a["ids"]==b["ids"], "different input")
    equal = sum(x==y for x,y in zip(ids,controls,strict=True))
    pairs = list(zip(a["records"],b["records"],strict=True))
    same = sum(all(x[k]==y[k] for k in ("hidden","bf16","prior","piece","eog")) for x,y in pairs)
    vectors = sum(x==y for x,y in zip(scores,native_scores,strict=True))
    need(all((x["first"],x["second"])==(y["first"],y["second"])
             for (x,y),h,k in zip(pairs,scores,native_scores,strict=True) if h==k),
         "inconsistent top scores")
    passed = equal==same==c.STEPS and text==native_text and ids[0]!=0
    return dict(prompt_tokens=len(a["ids"]), generated=len(ids), ids_equal=equal,
                disabled_token=0, first_token=ids[0], identical_inputs_and_bytes=same,
                full_vectors_equal=vectors, scores_checked=c.V*c.STEPS, returned_bytes=a["returned"],
                minimum_margin=min(x["first"]-x["second"] for x in a["records"]),
                max_winning_logit_difference=max(abs(x["first"]-y["first"]) for x,y in pairs),
                text=text.decode(errors="replace"), native_text=native_text.decode(errors="replace"),
                guest_seconds=a["elapsed"], native_seconds=b["elapsed"],
                passed=passed, strict=passed and vectors==c.STEPS)


def load():
    data = RECORD.read_bytes()
    need(digest(data).hex()==PIN, "record changed")
    return json.loads(data)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path)
    result = grade(load(),parser.parse_args().rebuild)
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
    if not result["passed"]:
        raise SystemExit(1)
