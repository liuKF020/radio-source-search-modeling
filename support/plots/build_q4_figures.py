"""Matplotlib geometry figures; schematic panels do not represent experiment runs."""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Wedge, Polygon
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'results/figures'
from common import chinese_font
font = chinese_font()
plt.rcParams.update({
    "font.family": font,
    "font.size": 10, "axes.unicode_minus": False,
    "pdf.fonttype": 3, "text.usetex": False,
})
BLUE, RED, GREEN = "#286e9d", "#be5344", "#529270"

def tidy(ax, extent):
    ax.set(xlim=(-extent, extent), ylim=(-extent, extent), aspect="equal")
    ax.axis("off")

def source(ax, p=(0, 0), label="$g$"):
    ax.scatter(*p, s=65, marker="*", c="#222222", zorder=6)
    ax.annotate(label, p, xytext=(5, -13), textcoords="offset points")

def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(ROOT / f"results/figures/{name}.png", dpi=170, bbox_inches="tight")
    plt.close(fig)

fig, axes = plt.subplots(1, 3, figsize=(10, 3.65))
for ax in axes[:2]:
    tidy(ax, 1.25)
    ax.add_patch(Circle((0, 0), 1, fill=False, ls="--", ec="#909090"))
    ax.add_patch(Wedge((0, 0), 1, -90, 90, fc="#e1efe6", ec=GREEN, lw=1))
    ax.annotate("", (.9, 0), (0, 0), arrowprops=dict(arrowstyle="->", color=GREEN))
    source(ax)
bad = np.array([[-.72, .48], [-.8, -.22], [-.32, -.62]])
good = np.array([[-.72, .48], [-.42, -.67], [.8, .12]])
for ax, pts in zip(axes, [bad, good]):
    ax.add_patch(Polygon(pts, fc="#dceaf4", ec=BLUE, alpha=.65))
    ax.scatter(pts[:, 0], pts[:, 1], c=BLUE, s=28, zorder=5)
axes[0].set_title("(a) 距离足够，仍可能全部背向", fontsize=11)
axes[1].set_title("(b) 近点包围源，避免方向盲区", fontsize=11)
axes[0].text(0, -1.2, "绿色半圆：一个可能的接收区域", ha="center", fontsize=9)
axes[1].text(0, -1.2, "蓝色三角形：近检测点的凸包", ha="center", fontsize=9)
ax = axes[2]
tidy(ax, 2250)
sites = json.loads((ROOT / "results/examples/q4_21_coordinates.json").read_text())["sites"]
for radius, style in [(1800, "--"), (995, ":"), (1864, ":")]:
    ax.add_patch(Circle((0, 0), radius, fill=False, ls=style, ec="#bbbbbb"))
for s in sites:
    col = BLUE if s["id"].startswith("I") else RED if s["id"].startswith("O") else "#222222"
    ax.scatter(s["x"], s["y"], c=col, s=20, zorder=5)
    if s["id"] in ("C", "I0", "O0", "I1", "O3"):
        ax.annotate(s["id"], (s["x"], s["y"]), xytext=(4, 5), textcoords="offset points", fontsize=8)
ax.set_title("(c) 中心、内圈8点、外圈12点", fontsize=11)
ax.text(0, -2150, "内圈995 m；外圈1864 m", ha="center", fontsize=9)
fig.subplots_adjust(left=.02, right=.99, top=.86, bottom=.10, wspace=.22)
save(fig, "q4_direction_coverage")

fig, axes = plt.subplots(1, 2, figsize=(8.1, 3.6))
ax = axes[0]
tidy(ax, 1.90)
n = np.array([[-.72, -.42], [.72, -.42], [0, .75]])
rad = 1.05
for i, p in enumerate(n):
    ax.add_patch(Circle(p, rad, fill=False, ec="#b8b8b8", lw=.85))
    ax.scatter(*p, c=RED, marker="x", s=40, zorder=6)
    ax.annotate(f"$n_{i+1}$", p, xytext=(5, -14), textcoords="offset points")
grid = np.linspace(-1.45, 1.45, 550)
x, y = np.meshgrid(grid, grid)
mask = np.ones(x.shape, dtype=bool)
for p in n:
    mask &= (x-p[0])**2 + (y-p[1])**2 <= rad**2
for p, q in zip(n, np.roll(n, -1, axis=0)):
    mask &= (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0]) >= 0
ax.contourf(x, y, mask.astype(float), levels=[.5, 1.5], colors=["#edc7c0"], alpha=.95)
ax.add_patch(Polygon(n, fill=False, ec=BLUE, ls="--", lw=1.2))
ax.text(0, -.05, "$E^-$", ha="center", fontsize=14)
ax.set_title("(a) 三处无信号：排除包围区域", fontsize=11)
ax.text(0, -1.88, "三个圆的半径均取已知接收半径下界", ha="center", fontsize=9)
ax = axes[1]
tidy(ax, 1.45)
s1, s2, neg, g = np.array([-.85, .65]), np.array([-.85, -.65]), np.zeros(2), np.array([1.03, .1])
ax.add_patch(Polygon([[0, 0], [1.4, 1.4*.65/.85], [1.4, -1.4*.65/.85]], fc="#edc7c0", ec=RED, lw=1))
ax.add_patch(Polygon([s1, s2, g], fill=False, ec=BLUE, ls="--", lw=1.1))
for p, label in [(s1, "$s_1^+$"), (s2, "$s_2^+$")]:
    ax.scatter(*p, s=30, c=BLUE, zorder=5)
    ax.annotate(label, p, xytext=(-10, 9), textcoords="offset points")
ax.scatter(*neg, marker="x", s=40, c=RED, zorder=7)
ax.annotate("$n$", neg, xytext=(-14, -16), textcoords="offset points")
source(ax, g)
ax.text(.83, -.82, "候选源排除区域", ha="center", fontsize=9, color=RED)
ax.text(0, -1.40, "负点落入两正点与候选源的三角形内", ha="center", fontsize=10)
ax.set_title("(b) 两正一负：利用接收域凸性", fontsize=11)
fig.subplots_adjust(left=.025, right=.98, top=.86, bottom=.07, wspace=.26)
save(fig, "q4_negative_geometry")
print("Generated two Q4 PDF figures and PNG previews.")
