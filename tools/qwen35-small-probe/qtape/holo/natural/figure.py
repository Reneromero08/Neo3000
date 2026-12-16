"""Report graph. Requires only the stored results and the diagnostic record."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import draw

ink="#12324a"
quiet="#435e73"
grid="#dbe4e9"
accent="#006e67"
warn="#ac4716"


def render(dest):
    data=json.loads(draw.file("results.json").read_bytes())
    post=json.loads(draw.file("diagnosis.json").read_bytes())
    high=data["levels"]["32/8192"]
    fig=plt.figure(figsize=(12.6,6.2),facecolor="white")
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"text.color":ink})
    fig.text(.049,.905,"What survived 8,192 writes on the V16 dirty tape?",fontsize=20,weight="bold")
    fig.text(.05,.843,"CatCAS    /    Qwen3.5-0.8B    /    Frozen receiver    /    48 scenes    /    32 live addresses per scene",color=quiet)
    for pos,title in ((.05,"Address errors"),(.505,"Correct decisions")):
        fig.text(pos,.732,title,weight="bold",fontsize=14)
    fig.text(.05,.68,"Perturbed cues, out of 1,536 lookups",color=quiet)
    fig.text(.505,.68,"Two choices, 768 decisions per panel",color=quiet)
    a=fig.add_axes([.226,.279,.182,.32])
    a.set_xlim(-1,25)
    a.set_ylim(3.5,-.5)
    a.set_xticks([0,10,20])
    a.set_yticks([])
    a.tick_params(length=0,labelcolor=quiet)
    a.spines[:].set_visible(False)
    for i,(name,label) in enumerate((("camera","Raw camera"),("raw_hidden","Qwen hidden*"),
                                     ("float_J","Floating-point J*"),("Q13","Guest Q13"))):
        miss=post["diagnosis"]["32"]["misses"][name]
        color=accent if i==3 else quiet
        a.text(-.97,i,label,transform=a.get_yaxis_transform(),va="center",color=color,weight="bold" if i==3 else "normal")
        a.hlines(i,0,23,color=grid)
        a.hlines(i,0,miss,color=color,lw=3)
        a.plot(miss,i,"o",color=color,ms=8)
        a.text(miss+1.3,i,str(miss),va="center",weight="bold",color=color)
    b=fig.add_axes([.678,.279,.227,.32])
    b.set_xlim(0,105)
    b.set_ylim(3.5,-.5)
    b.set_xticks([0,50,100],["0%","50%","100%"])
    b.set_yticks([])
    b.spines[:].set_visible(False)
    b.tick_params(length=0,labelcolor=quiet)
    b.axvline(50,ls="--",color=quiet,lw=1)
    for i,(panel,arm,title) in enumerate([("polarity","exact","Polarity, exact"),("polarity","noisy","Polarity, perturbed"),
                                          ("image","exact","Image, exact"),("image","noisy","Image, perturbed")]):
        rec=high[panel]["rows"][arm]
        color=quiet if arm=="exact" else accent
        b.text(-.76,i,title,transform=b.get_yaxis_transform(),va="center",color=color)
        b.barh(i,100,color=grid,height=.36)
        b.barh(i,100*rec["mean"],color=color,height=.36)
        b.text(1,i,f'{100*rec["mean"]:.2f}%',transform=b.get_yaxis_transform(),va="center",color=color,weight="bold")
    fig.text(.05,.146,"Both owners returned identical responses. A compact table with the same routing matched every decision.",color=ink,weight="bold",fontsize=11)
    fig.text(.05,.077,"* Post-opening checks on the same observations. All 21 incorrect Q13 routes also occurred with floating-point J.",color=quiet,fontsize=10)
    with dest.open("xb") as f:
        fig.savefig(f,dpi=120,format="png")
    plt.close(fig)


if __name__=="__main__":
    render(Path(sys.argv[1]))
