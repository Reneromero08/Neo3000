"""CatCAS public OP 44 integration fixtures. Never load or send model data."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import struct
import sys

ID="neo-ags-v12-ir-routing-2026-12-15"
PINS={
    "control": "c89948445e7816c2fb7d286dbd1b5af823dc4b572fcfc8c6230240bcdf6f2918",
    "joint": "727987af981609cf9939c83c0a4baf52eae99b7b395eb5fdfcde3e7d7686677d",
    "fault": "c89f8a0edb8b1d75c8c3ab1d284ddb236618074adeb2a836937f1138a0dc3a37",
    "rows": "fd49bff4f85e3167034f02348a11c93f1694b3b1ba23ed5794a70d1cabccb9b5",
    "compiler": "57aa6ce1eddf980f1f201286834db3063583651dd93f6f4c70260674395022bc",
    "transport": "c55329c213d3546296a64114595ab7f6e93e2e59b020ad3d644c6ac1f84f6d00",
    "runner": "442cecf00972cbcda502b1cc6176d605cfbb701ad13a3a86bef9336f91f3c0b8",
    "service": "587c0a24e7d18eecd18d1196687184e8cd71165e8f189a109914f550c73ce37c",
    "full": "8af85c694ed9d9fa33639b13d63d4d1a8f65f0ad31216e90a6becaf39aa500bf",
    "vectors": "ac730ce6f1c69ab3d407a596f49f796f61d0c6797cdf452bf4819cfa7aae1865",
    "previous": "90da256a5b9f88c549d13104327c6362a41c242c4b3589cb5dd0f9018768620e"
}
NEO=0x4e454f0c
CASES=[(7,3,-2,-5),(-4,9,2,8),(-9,-3,6,1),(0,4,5,11),(-4,-3,-2,-1),
       (5,5,-1,-2),(-3,-3,-3,-3)]


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(*xs):
    return struct.pack("<%dI"%len(xs),*xs)


def public(scores,head=200,layout=0):
    # Exact integer values representable in BF16. The signed dot is
    # computed normally over 1,024 coordinates. No winner field.
    x=struct.pack("<f",1.0)+bytes(4092)
    w=b"".join(bytes(1024*layout)+struct.pack("<f",s)[2:]+bytes(2046-1024*layout)
               for s in scores)
    return u32(11,head,layout)+x+w


def tape(seed):
    x=seed
    words=[]
    for _ in range(4096):
        x=(1664525*x+1013904223)&0xffffffff
        words.append(x)
    return u32(*words)


def branch(row):
    # No oracle values enter the IR. The public graph always tests < 2.
    return 43 if row<2 else 45


def verify_trace(summary,seed,winner):
    expected=branch(winner)
    index=1 if expected==43 else 2
    original=tape(seed)
    work=hashlib.sha256(original[:16000]).digest()
    trace=hashlib.sha256(original).digest()
    need(summary["preflight_ok"] and not summary["step_cap_hit"] and
         not summary["stopped_on_dirty_node"] and summary["tape_restored_exact"] and
         summary["nodes_executed"]==summary["nodes_restored"]==2 and
         summary["executed_opcodes"]==[NEO,expected] and
         summary["executed_nodes"]==[0,index] and
         summary["branch_decisions"]==[int(index==1),1] and
         summary["sha_tape_before"]==summary["sha_tape_after"]==trace.hex(),"branch")
    snapshots=summary["step_bus_snapshots"]
    need(len(snapshots)==2 and snapshots[0]==[0,0,0,0,winner,0,0,0] and
         snapshots[1]==summary["final_bus"] and snapshots[1][4]==winner,"bus")
    for i,(op,node,taken,bus) in enumerate(zip(summary["executed_opcodes"],
             summary["executed_nodes"],summary["branch_decisions"],snapshots,strict=True)):
        targets=(1,2) if not i else (255,255)
        blob=trace+bytes([i,node,taken,1])+u32(op)+work+u32(*bus)+bytes([*targets,0,0])
        trace=hashlib.sha256(blob).digest()
    need(trace.hex()==summary["in_guest_ir_trace_sha256"],"IR trace")


def run(files):
    paths={}
    need(set(files)==PINS.keys()|{"driver"},"inventory")
    for k,(filename,h) in files.items():
        f=Path(filename)
        need(f.parent==Path("bin") and not f.is_symlink() and
             sha(f.read_bytes())==h==PINS.get(k,h),k)
        paths[k]=filename
    need(Path(paths["driver"]).samefile(__file__),"driver")
    svc,v,r,lib,cc,previous=[runpy.run_path(paths[k]) for k in
                             ("service","transport","runner","vectors","compiler","previous")]
    cg,_=svc["service"]()
    need(os.getpriority(os.PRIO_PROCESS,0)>=10 and svc["headroom"]()>12<<30,"service")
    for f,h in v["BIND"].items():
        need(not f.is_symlink() and previous["sha"](f)==h,"firmware")
    boots=[]
    def probe(name,image,packet):
        need(svc["headroom"]()>6<<30,"RAM")
        p=r["probe"](v,paths[image],packet)
        boots.append(dict(name=name,image=image,input=sha(packet),output=sha(p.stdout),exit=p.returncode))
        return p
    def frame(op,body,seed=7):
        return r["frame"](op,body,hashlib.sha256(body).digest(),seed)
    def inventory(image):
        entry,=r["decoded"](probe("registry-"+image,image,frame(42,b"")))
        need(entry["tape_restored_exact"],"registry return")
        return entry["modules"]
    stock,joint=inventory("control"),inventory("joint")
    need(joint[:-1]==stock and joint[-1]["op"]==NEO and joint[-1]["bw"]==16
         and {m["op"] for m in stock}==set(range(1,46))-{18,44},"OP 42 registry")
    Node=cc["IrNodeSpec"]
    def compile_graph(nodes,registry=joint):
        raw,meta=cc["compile_catalytic_ir"](nodes,registry,max_steps=4)
        need(sha(raw)==meta["ir_sha256"],"compiler")
        return raw
    hdc=Node(43,u32(0,0xc0ffee43,1))
    phase=Node(45,u32(0,0x4b555241))
    def graph(payload,label="projection"):
        return compile_graph([Node(NEO,payload,pred_kind="LT",pred_slot=4,pred_val=2,
                              next_true=1,next_false=2,label=label),hdc,phase])
    sentinels={}
    for op in (hdc,phase):
        leaf,=r["decoded"](probe("direct-"+str(op.opcode),"control",frame(op.opcode,op.payload)))
        need(leaf["tape_restored_exact"],"direct return")
        key="semantic_sha256" if op.opcode==43 else "det_result_sha256"
        sentinels[op.opcode]=(key,leaf[key])
    outcomes=[]
    def routed(scores,head=200,layout=0,seed=7):
        x=public(scores,head,layout)
        raw=graph(x)
        need(raw==graph(x,"arbitrary label"),"label must be compile-time only")
        packet=frame(44,raw,seed)
        stage,chosen,summary=r["decoded"](probe("winner-"+str(len(outcomes)),"joint",packet))
        # Independent host integer reference, after execution.
        sums=v["direct"](x[12:4108],x[4108:] if not layout else b"".join(
            v["rotate"](x[k:k+2048]) for k in range(4108,len(x),2048)))
        need(sums==[i<<282 for i in scores],"vector")
        winner=sums.index(max(sums))
        exact=sha(b"".join(i.to_bytes(72,"little",signed=True) for i in sums))
        need(stage["exact"]==exact and stage["head"]==head and stage["opcode"]==NEO
             and stage["input_tape"]==sha(tape(seed))!=stage["mid"]
             and stage["tape_restored_exact"] and chosen["tape_restored_exact"] and
             chosen["opcode"]==branch(winner) and summary["initrd_sha256"]==sha(packet),"leaf")
        key,want=sentinels[chosen["opcode"]]
        need(chosen[key]==want,"wrong consumer")
        verify_trace(summary,seed,winner)
        outcomes.append(dict(scores=scores,seed=seed,layout=layout,head=head,winner=winner,
                             exact=exact,mid=stage["mid"],consumer=chosen["opcode"],
                             trace=summary["in_guest_ir_trace_sha256"],bus=summary["step_bus_snapshots"]))
    for scores in CASES:
        routed(scores)
    routed(CASES[2],201,1)
    routed(CASES[2],200,0,0xdefaced)
    need(len({outcomes[i]["mid"] for i in (2,7,8)})==3,"physical variants")

    bad=[]
    def reject(name,raw,image="joint"):
        p=probe(name,image,frame(44,raw))
        need(p.returncode==3 and p.stdout==
             b'QEMU_JSON_BEGIN\n{"error":"external_route_rejected"}\nQEMU_JSON_END\n',name)
        bad.append(name)
    good=public(CASES[0])
    # False edge points at NEO even though the projection selects HDC.
    def hidden_leaf(x):
        return compile_graph([Node(NEO,good,pred_kind="LT",pred_slot=4,pred_val=2,
                                   next_true=1,next_false=2),hdc,Node(NEO,x)])
    reject("missing-tiles",hidden_leaf(public(CASES[1],201)),"rows")
    reject("untaken-nan",hidden_leaf(good[:12]+u32(0x7fc00000)+good[16:]))
    reject("untaken-short",hidden_leaf(good[:-1]))
    for name,off,val in [("flags",14,1),("reserved",41,1),("bad-shift",38,32),
                         ("misaligned",20,1),("bad-jump",39,9),("steps",10,17)]:
        raw=bytearray(graph(good))
        raw[off]=val
        reject(name,raw)
    for op in (0,18,44,0x4e454f0b):
        raw=bytearray(graph(good))
        raw[80:84]=u32(op)
        reject("untaken-op-"+str(op),raw)
    # The AGS compiler currently accepts a may-write diamond. NEO needs
    # definite assignment before the predicate on every reaching path.
    join=compile_graph([
        Node(43,hdc.payload,pred_kind="EQ",pred_slot=3,pred_val=2,next_true=1,next_false=2),
        Node(NEO,good,next_true=3),Node(45,phase.payload,next_true=3),
        Node(45,phase.payload,pred_kind="EQ",pred_slot=4)])
    reject("one-path-only",join)
    reject("conditional-writer",compile_graph([Node(43,u32(0,1,0),pred_kind="EQ",pred_slot=3)]))
    # Positive join. Both sides write slot 4 before the last predicate.
    merged=compile_graph([
        Node(43,hdc.payload,pred_kind="EQ",pred_slot=3,pred_val=2,next_true=1,next_false=2),
        Node(NEO,good,next_true=3),Node(NEO,good,next_true=3),
        Node(45,phase.payload,pred_kind="EQ",pred_slot=4)])
    *_,end=r["decoded"](probe("join","joint",frame(44,merged)))
    need(end["nodes_executed"]==end["nodes_restored"]==3 and end["tape_restored_exact"]
         and end["executed_opcodes"]==[43,NEO,45] and end["branch_decisions"][-1]==1,"join")
    loop=compile_graph([Node(NEO,good,next_true=0)])
    *_,end=r["decoded"](probe("cap","joint",frame(44,loop)))
    need(end["nodes_executed"]==end["nodes_restored"]==4 and end["step_cap_hit"]
         and end["tape_restored_exact"],"loop cap")
    fault=inventory("fault")
    raw=compile_graph([Node(401,b"",next_true=1),Node(NEO,good)],fault)
    before,end=r["decoded"](probe("dirty","fault",frame(44,raw)))
    need(before=={"dirty_test":True} and end["stopped_on_dirty_node"] and
         end["nodes_executed"]==1 and end["nodes_restored"]==0 and
         not end["tape_restored_exact"],"dirty halt")
    # Exercise the original bounded UART score route on the new link too.
    synthetic=previous["synthetic"](paths,v,r)
    need(int((cg/"memory.swap.peak").read_text())==0,"swap")
    events=dict(line.split() for line in (cg/"memory.events").read_text().splitlines())
    need(events["oom"]==events["oom_kill"]=="0","memory")
    return dict(boots=boots,stock=len(stock),combined=len(joint),cases=outcomes,
                consumers=sentinels,rejected=bad,join=True,loop_cap=4,dirty_halt=True,
                synthetic=synthetic,peak=int((cg/"memory.peak").read_text()),swap=0,oom=0)


if __name__=="__main__":
    manifest=json.loads(sys.argv[1])
    need(set(manifest)=={"commit","files"} and re.fullmatch(r"[0-9a-f]{40}",manifest["commit"]),
         "manifest")
    result=run(manifest["files"])
    print(json.dumps(dict(id=ID,manifest=manifest,result=result),indent=2,allow_nan=False))
