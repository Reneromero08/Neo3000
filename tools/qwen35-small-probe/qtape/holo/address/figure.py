"""Render the hard condition from the preserved aggregate, with no model dependency."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

sys.path.insert(0,str(Path(__file__).resolve().parent))
import material as m


def render(path):
    data=json.loads(m.file("results.json").read_bytes())["panels"]
    ink="#132d43"
    grey="#425d72"
    light="#dce5eb"
    blue="#086c84"
    orange="#ad470c"
    plt.rcParams.update({"font.family":"DejaVu Sans","text.color":ink,"font.size":11})
    fig=plt.figure(figsize=(12.4,6.1),facecolor="white")
    fig.text(.042,.898,"What survives a rewrite at overlapping addresses?",fontsize=20,weight="bold")
    fig.text(.043,.838,"CatCAS     /     Qwen3.5-0.8B     /     Frozen J receiver     /     Key cosine 0.75     /     96 frames per panel",color=grey)
    rows=[("signed","Original signed 16 × 16"),("direct","Qwen · direct pooling"),
          ("conditioned","Qwen · conditioned read"),("clocks","Three fixed decay rates"),
          ("decoded_dual","Dual keys · decoded values"),("dual","Dual keys · raw values")]
    for col,(panel,title) in enumerate([("polarity","Polarity"),("image","Handwritten image")]):
        ax=fig.add_axes([.277+col*.357,.228,.259,.49])
        ax.set_xlim(42,104)
        ax.set_ylim(5.5,-.5)
        ax.set_title(title,loc="left",pad=13,size=13,weight="bold")
        ax.spines[:].set_visible(False)
        ax.set_xticks([50,75,100],["50%","75%","100%"])
        ax.tick_params(length=0,labelsize=10,pad=7,colors=grey)
        ax.set_yticks([])
        ax.axvline(50,color="#9fb0bc",ls="--",lw=1)
        ax.axvline(100,color=light,lw=.9)
        for i,(arm,desc) in enumerate(rows):
            cell=data[panel]["cells"]["joint"][arm]
            x=100*cell["mean"]
            lo,hi=[100*v for v in cell["ci95"]]
            color=blue if i==2 else (orange if i==5 else grey)
            wt="bold" if i in (2,5) else "normal"
            if not col:
                ax.text(-.903,i,desc,transform=ax.get_yaxis_transform(),va="center",size=11,color=color,weight=wt)
            ax.hlines(i,42,104,color=light,lw=.8)
            ax.hlines(i,lo,hi,color=color,lw=2.7)
            ax.plot(x,i,marker="o",color=color,ms=9 if i==2 else 7)
            ax.text(1.043,i,f"{x:.1f}%",transform=ax.get_yaxis_transform(),va="center",
                    weight=wt,size=11,color=color)
    fig.text(.043,.09,"Each point covers 384 choices. Bars show 95% frame bootstrap intervals. The dashed line marks chance.",size=10,color=grey)
    fig.text(.043,.046,"Dual keys preserve the other address during a write. The raw control stores image vectors directly.",size=10,color=grey)
    with path.open("xb") as f:
        fig.savefig(f,format="png",dpi=140)
    plt.close(fig)


if __name__=="__main__":
    render(Path(sys.argv[1]))
