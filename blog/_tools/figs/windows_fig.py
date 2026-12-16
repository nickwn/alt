"""The window-sharing figures for data_driven_interpreting.html, from _tools/data/windows.json and
windows_rir.json (written by wasm_windows.py --fig and --register). Run with the shapegen venv:
    ~/repos/shapegen/.venv/bin/python _tools/figs/windows_fig.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "img/data_driven_interpreting"
# the same settings as lib.py (the conformal_sphere figures): STIX lettering, no top or right spines
plt.rcParams.update({"figure.dpi": 100, "savefig.dpi": 150, "font.size": 11,
                     "font.family": "STIXGeneral", "mathtext.fontset": "stix",
                     "axes.spines.top": False, "axes.spines.right": False})
P = 27
OPCODES, REGISTER = 13_146_758, 6_112_166      # all code in the 27 replays, as Wasm opcodes and as wint's register instructions
PER = OPCODES / REGISTER                        # Wasm opcodes per register instruction
BLUE, GREY = "#1f5aa6", "0.45"   # blue only for the heatmap's scale; lines are black, like the blog's other figures
LINE = "k"
ARROW = dict(arrowstyle="-", lw=0.8, color="0.3")


def table(name):
    return {int(k): {int(n): m for n, m in v.items()} for k, v in json.load(open(ROOT / "_tools/data" / name)).items()}


def shared_pct(t):
    ks = np.array(sorted(t))
    tot = np.array([sum(t[k].values()) for k in ks])
    sh = np.array([sum(m for n, m in t[k].items() if n >= 2) for k in ks])
    return ks, 100 * sh / tot


def heatmap(ax, fig, t, xlabel):
    K = max(t)
    grid = np.zeros((P, K))
    for k, c in t.items():
        for n, m in c.items():
            grid[n - 1, k - 1] = m
    im = ax.imshow(np.ma.masked_equal(grid, 0), origin="lower", aspect="auto", cmap="Blues",
                   norm=LogNorm(1, grid.max()), extent=(0.5, K + 0.5, 0.5, P + 0.5), interpolation="nearest")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("programs containing the window")
    ax.set_yticks([1, 5, 10, 15, 20, 25, 27])
    ax.set_xticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
    fig.colorbar(im, ax=ax, pad=0.02).set_label("distinct windows")


def mark(bx, ks, v, at, dy=6):
    for k in at:
        y = v[k - 1]
        bx.plot([ks[k - 1]], [y], "o", ms=3, color=bx.lines[-1].get_color())
        bx.annotate(f"{y:.0f}%" if y >= 10 else f"{y:.1f}%", xy=(ks[k - 1], y), xytext=(ks[k - 1] + 1.2, y + dy),
                    fontsize=9.5, color="0.15")


def figure(path, top, bottom):
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(7.2, 7.4), gridspec_kw={"height_ratios": [3, 1.3], "hspace": 0.32})
    top(ax, fig)
    bottom(bx)
    fig.savefig(path, transparent=True, bbox_inches="tight", pad_inches=0.04)  # (as lib.save)
    print(path)


wasm, rir = table("windows.json"), table("windows_rir.json")
IMG.mkdir(parents=True, exist_ok=True)


def wasm_top(ax, fig):
    heatmap(ax, fig, wasm, "window length (opcodes)")
    ax.annotate("memcpy", xy=(63, 18), xytext=(52, 22.5), fontsize=10, arrowprops=ARROW, color="0.15")
    ax.annotate("malloc, free,\nlong double helpers", xy=(63, 12), xytext=(41, 15.6), fontsize=10,
                arrowprops=ARROW, color="0.15")
    ax.annotate("raylib / raygui tools", xy=(62, 7), xytext=(36, 4.2), fontsize=10, arrowprops=ARROW, color="0.15")


def wasm_bottom(bx):
    ks, v = shared_pct(wasm)
    bx.plot(ks, v, color=LINE, lw=1.4)
    mark(bx, ks, v, (2, 4, 8, 16, 64))
    bx.set_xlim(0.5, 64.5)
    bx.set_ylim(0, 100)
    bx.set_xticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
    bx.set_ylabel("% in 2+ programs")
    bx.set_xlabel("window length (opcodes)")


def rir_top(ax, fig):
    heatmap(ax, fig, rir, "window length (register instructions)")
    ax.annotate("memcpy", xy=(31, 18), xytext=(38, 22.5), fontsize=10, arrowprops=ARROW, color="0.15")
    ax.annotate("Emscripten runtime\nand raylib tools", xy=(63, 9.5), xytext=(41, 15.6), fontsize=10,
                arrowprops=ARROW, color="0.15")


def rir_bottom(bx):
    ks, v = shared_pct(wasm)
    bx.plot(ks, v, color=GREY, lw=1.3, ls="--", label="Wasm opcodes")
    kr, vr = shared_pct(rir)
    x = kr * PER
    keep = x <= 64.5
    bx.plot(x[keep], vr[keep], color=LINE, lw=1.4, label=f"register instructions (1 = {PER:.2f} opcodes)")
    for k in (1, 2, 4, 8):
        bx.plot([x[k - 1]], [vr[k - 1]], "o", ms=3, color=LINE)
        bx.annotate(f"{vr[k - 1]:.0f}%", xy=(x[k - 1], vr[k - 1]), xytext=(x[k - 1] + 1.2, vr[k - 1] + 6),
                    fontsize=9.5, color="0.15")
    bx.set_xlim(0.5, 64.5)
    bx.set_ylim(0, 100)
    bx.set_xticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
    bx.set_ylabel("% in 2+ programs")
    bx.set_xlabel("Wasm code covered by the window (opcodes)")
    bx.legend(frameon=False, fontsize=9.5, loc="upper right")


figure(IMG / "windows.svg", wasm_top, wasm_bottom)
figure(IMG / "windows_rir.svg", rir_top, rir_bottom)
