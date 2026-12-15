"""Generate the original direct-retrieval figure from the sealed scores."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib import pyplot as plt

sys.path.insert(0,str(Path(__file__).resolve().parent))
import design


def figure(path):
    data=json.loads(design.path("results.json").read_bytes())["panels"]
    text="#142f47"; grey="#496079"; rule="#dbe5ec"
    panels=[("polarity","Polarity", "#105d8c"),("image","Image", "#a94017")]
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"text.color":text,
                         "xtick.color":grey,"ytick.color":grey})
    fig=plt.figure(figsize=(13,6),facecolor="white")
    fig.text(.055,.91,"Can the receiver recover the value at a queried address?",weight="bold",size=19)
    fig.text(.055,.85,"Qwen3.5-0.8B   /   Four blocks   /   Frozen J decoder   /   64 independent frames per panel",color=grey)
    a=fig.add_axes([.091,.262,.318,.416])
    b=fig.add_axes([.665,.262,.291,.416])
    for ax in (a,b):
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.tick_params(length=0,pad=9)
    a.set_title("A   Access to the written value",loc="left",weight="bold",pad=20,size=13)
    b.set_title("B   Delayed accuracy and controls",loc="left",weight="bold",pad=20,size=13)
    a.set_ylim(35,110)
    a.set_yticks([50,75,100],["50%","75%","100%"])
    a.set_xticks([0,1,2],["Alone","At write","At query"])
    a.set_xlim(-.29,2.43)
    a.grid(axis="y",color=rule)
    a.axhline(50,color=grey,ls="--",lw=1)
    b.grid(axis="x",color=rule)
    b.set_xlim(39,61)
    b.set_xticks([40,45,50,55,60],["40%","45%","50%","55%","60%"])
    b.set_ylim(-.65,3.65)
    b.axvline(50,color=grey,ls="--",lw=1)
    b.set_yticks([3,2,1,0],["Qwen","First state swapped","Linear J readout","16×16 overwrite"])
    for i,(panel,label,col) in enumerate(panels):
        r=data[panel]
        y=100*np.array([r["singleton"],r["write_time"],r["measures"]["j_residual"]["accuracy"][0]])
        shape="o" if i==0 else "s"
        a.plot([0,1,2],y,marker=shape,color=col,lw=2.5)
        for j,val in enumerate(y):
            a.text(j+(.11 if j==2 and not i else -.08 if i and j==1 else 0.),val+(5 if not i else -5.5),f"{val:.1f}%",color=col,ha="center",va="center",size=10)
        for j,k in enumerate(("j_residual","j_residual_swap","j_linear","original")):
            value,lo,hi=100*np.array(r["measures"][k]["accuracy"])
            b.errorbar(value,3-j+.17-.34*i,xerr=[[value-lo],[hi-value]],color=col,
                       fmt=shape,capsize=4,ms=6,lw=2)
        fig.text(.09+.13*i,.132,("●  " if i==0 else "■  ")+label,weight="bold",color=col)
    fig.text(.421,.132,"Signed key–value memory and raw lookup each reached 100%.",color=text)
    fig.text(.055,.055,"Dashed lines mark chance. Bars are paired frame bootstrap 95% intervals. The registered tests use stricter corrected thresholds.",size=10,color=grey)
    with path.open("xb") as f:
        fig.savefig(f,dpi=130,format="png")
    plt.close(fig)


if __name__=="__main__":
    figure(Path(sys.argv[1]))
