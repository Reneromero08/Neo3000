"""Optional figure from the locked replication. Usage: figure.py NEW.png"""
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import cross_score as c


def plot(path):
    key=bytes.fromhex(c.read(c.file("opening"))["key"])
    _,labels=c.design(key)
    d=np.array([r["angle"] for r in c.read(c.file(""))["rows"]]).mean(1)
    results=c.read(c.file("results"))["metrics"]
    navy="#132e4c"
    teal="#087663"
    orange="#a84616"
    grey="#4a6076"
    light="#dce5ea"
    plt.rcParams.update({"font.family":"DejaVu Sans","text.color":navy,"font.size":11,
                         "xtick.color":grey,"ytick.color":grey,"axes.labelcolor":grey})
    fig=plt.figure(figsize=(13,6),facecolor="#ffffff")
    fig.text(.052,.917,"Which pulse lasts longer in Qwen’s recurrent state?",weight="bold",size=20)
    fig.text(.052,.857,"24 new frames  /  Qwen3.5-0.8B  /  First gated delta block  /  Paired positive and negative pulses",color=grey)
    left=fig.add_axes([.075,.235,.414,.474])
    right=fig.add_axes([.654,.235,.30,.474])
    for ax in (left,right):
        ax.tick_params(length=0,pad=7)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
    left.grid(axis="y",color=light)
    left.set_ylim(.22,1.057)
    left.set_xlim(3.92,9.55)
    left.set_xticks(range(4,9),["4\npulse","5","6","7","8"])
    left.set_yticks([.25,.50,.75,1],["25%","50%","75%","100%"])
    left.set_title("A   Angular displacement remaining",loc="left",pad=16,weight="bold",size=13)
    for k,color,label,delta in [(0,orange,"Along",-.007),(1,"#657d92","",0),
                                (2,"#849aaa","",0),(3,teal,"Across",.021)]:
        a=d[(labels[:,1]==k//2)&(labels[:,2]==k%2)]
        y=np.exp(np.log(a/a[:,:1]).mean(0))
        left.plot(range(4,9),y,"o-" if label else "--",lw=2.7 if label else 1.4,
                  markersize=5,color=color,zorder=3 if label else 1)
        if label:
            left.text(8.13,y[-1]+delta,f"{label}  {y[-1]:.1%}",va="center",weight="bold",color=color,fontsize=10)
    left.text(8.13,.430,"Paths turn",color=grey,va="center",fontsize=10)
    right.grid(axis="x",color=light)
    right.axvline(1.,color=navy,lw=1.2,ls="--")
    right.set_xlim(.955,2.07)
    right.set_ylim(-.6,2.6)
    right.set_yticks([2,1,0],["Straight path","Incoming path","Outgoing path"])
    right.set_xticks([1,1.25,1.5,1.75,2],["1×","1.25×","1.5×","1.75×","2×"])
    right.set_title("B   Across / along retention",loc="left",pad=16,weight="bold",size=13)
    for name,dy,color,shape in (("angle",.15,teal,"o"),("raw",-.15,navy,"s")):
        for i,term in enumerate(("straight","past","future")):
            point,lo,hi=results[name]["tests"][term]["ratio"]
            pos=2-i+dy
            right.errorbar(point,pos,xerr=[[point-lo],[hi-point]],fmt=shape,color=color,
                           markersize=6,capsize=4,lw=2)
            right.text(hi+.027,pos,f"{point:.2f}",va="center",fontsize=10,color=color)
    fig.text(.653,.144,"●  Angular",color=teal,weight="bold")
    fig.text(.773,.144,"■  Raw state",color=navy,weight="bold")
    fig.text(.052,.060,"Geometric means across frames. Intervals use 60,000 paired bootstrap samples and 98.33% coverage per contrast.",size=10,color=grey)
    with path.open("xb") as f:
        fig.savefig(f,dpi=135,format="png")
    plt.close(fig)


if __name__=="__main__":
    plot(Path(sys.argv[1]))
