"""Plot the 512-write result from the published frame statistics."""
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

sys.path.insert(0,str(Path(__file__).resolve().parent))
import draw


def render(path):
    data=json.loads(draw.file("results.json").read_bytes())
    ink="#11314b"
    text="#4b6272"
    grid="#dbe4e9"
    focus="#006a63"
    alert="#ab4a17"
    labels=[("single","Isolated J message"),("ordinary","Ordinary write and read"),
            ("ordinary_dual","Ordinary write, dual read"),("feedback","Feedback, ordinary read"),
            ("feedback_dual","Feedback, dual read"),("swap","After tape swap"),
            ("dual","Dual 16 × 16, raw inputs")]
    plt.rcParams.update({"font.family":"DejaVu Sans","text.color":ink,"font.size":11})
    fig=plt.figure(figsize=(12.6,6.6),facecolor="white")
    fig.text(.045,.908,"Can one read recover the current value after 512 writes?",weight="bold",size=19)
    fig.text(.045,.85,"CatCAS    /    OP163    /    No write indices    /    Four overlapping addresses    /    Frozen J receiver",color=text)
    for col,(panel,title) in enumerate([("polarity","Polarity"),("image","Handwritten image")]):
        ax=fig.add_axes([.293+.353*col,.23,.256,.50])
        ax.set_title(title,loc="left",weight="bold",size=13,pad=12)
        ax.spines[:].set_visible(False)
        ax.set_xlim(-3,103)
        ax.set_ylim(6.5,-.5)
        ax.set_xticks([0,50,100],["0%","50%","100%"])
        ax.set_yticks([])
        ax.tick_params(length=0,pad=7,labelsize=10,colors=text)
        ax.axvline(50,ls="--",color="#98a8b3",lw=1)
        for i,(key,label) in enumerate(labels):
            stat=data["panels"][panel]["levels"]["512"][key]
            color=focus if key=="feedback_dual" else alert if key=="swap" else text
            wt="bold" if key=="feedback_dual" else "normal"
            if col==0:
                ax.text(-.97,i,label,transform=ax.get_yaxis_transform(),va="center",weight=wt,color=color)
            x=stat["mean"]*100
            low,high=[val*100 for val in stat["ci95"]]
            ax.hlines(i,0,100,color=grid,lw=1.)
            ax.hlines(i,low,high,color=color,lw=2.5)
            ax.plot(x,i,"o",color=color,ms=9 if wt=="bold" else 6.8)
            ax.text(1.03,i,f"{x:.1f}%",transform=ax.get_yaxis_transform(),va="center",weight=wt,color=color)
    fig.text(.045,.092,"Each point covers 256 choices nested in 64 frames. Bars show 95% frame bootstrap intervals. Chance is 50%.",size=10,color=text)
    fig.text(.045,.049,"A tape swap exchanges stored bindings before the same query. The raw control bypasses the encoder and receiver.",size=10,color=text)
    with path.open("xb") as f:
        fig.savefig(f,dpi=125,format="png")
    plt.close(fig)


if __name__=="__main__":
    render(Path(sys.argv[1]))
