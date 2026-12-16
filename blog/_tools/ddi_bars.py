#!/usr/bin/env python3
"""Part 2's "where the cycles go" chart: one stacked bar per build, in multiples of Liftoff's run-phase cycles.

Each bar's length is the build's measured cycles against Liftoff (geomean of the eight programs, the same numbers as
the grid above it). It is split by the dispatch model of ~/repos/wint/.work/sir/decomp.py: a cycle per dispatch,
about 3 more per fetch restart, about 17 per mispredict, plus back-end stall cycles, each piece sized by its average
share of the build's cycles. The model's pieces needn't add up to the measured cycles (the residual isn't drawn), so
the measured total is marked with a tick. Prints the HTML fragment (chart plus a table view):

    python3 _tools/ddi_bars.py > /tmp/bars.html
"""
import math
import os

W = os.path.expanduser('~/repos/wint/.work/sir')
G = dict(__file__=os.path.join(W, 'decomp.py'), __name__='ddi_bars')
exec(open(os.path.join(W, 'decomp.py')).read().split('K = [')[0], G)
P, cyc, parts, L, SHORT, gm = G['P'], G['cyc'], G['parts'], G['L'], G['SHORT'], G['gm']

BUILDS = ['stack', 'tos', 'reg_plain', 'reg']
PIECES = [('base', 'a cycle per dispatch', 'dispatch'), ('restart', 'fetch restarts', 'restart'),
          ('misp', 'mispredicts', 'misp'), ('backend', 'waiting on memory', 'wait')]


def bar(c):
    tot = gm(lambda p: cyc(c, p) / L[p]['cycles'])
    share = {k: sum(parts(c, p)[k] / cyc(c, p) for p in P) / len(P) for k, *_ in PIECES}
    return tot, {k: tot * share[k] for k, *_ in PIECES}


B = {c: bar(c) for c in BUILDS}
MAX = math.ceil(max(max(t, sum(v.values())) for t, v in B.values()))  # axis end, in Liftoff runs
pct = lambda v: f'{100 * v / MAX:.3f}%'

CSS = ('.cyc{--c-dispatch:var(--accent);--c-restart:color-mix(in srgb,var(--accent) 55%,var(--bg));--c-misp:color-mix('
       '@media (prefers-color-scheme:dark){.cyc{--c-restart:color-mix(in srgb,var(--accent) 62%,var(--bg));--c-wait:color-mix(in srgb,var(--muted) 45%,var(--head))}.cyc .tr i.dk[style*="c-wait"]{color:var(--bg)}}'
       'in srgb,var(--muted) 75%,var(--bg));--c-wait:color-mix(in srgb,var(--muted) 35%,var(--bg));margin:1.4em 0 .5e'
       'm;font-size:.82em;font-variant-numeric:tabular-nums lining-nums}.cyc .lg{display:flex;flex-wrap:wrap;gap:.3em '
       '1.2em;color:var(--muted);margin-bottom:.9em}.cyc .lg span::before{content:"";display:inline-block;width:.75em;'
       'height:.75em;border-radius:1px;margin-right:.4em;vertical-align:-.05em;background:var(--k)}.cyc .lg span.tk::b'
       'efore{display:none}.cyc .row{display:grid;grid-template-columns:7.5em 1fr 3.5em;align-items:center;gap:.6em;ma'
       'rgin:.4em 0}.cyc .nm{color:var(--text)}.cyc .tt{color:var(--head)}.cyc .tr{position:relative;height:22px}.cyc '
       '.tr i{position:absolute;top:0;bottom:0;border-right:2px solid var(--bg);border-radius:2px;background:var(--k);'
       'box-sizing:border-box;font-style:normal;font-size:.92em;line-height:22px;padding-left:.4em;overflow:hidden;whi'
       'te-space:nowrap}.cyc .tr i.lt{color:var(--bg)}.cyc .tr i.dk{color:var(--head)}.cyc .tr b{position:absolute;top'
       ':-3px;bottom:-3px;width:2px;margin-left:-1px;background:var(--head)}.cyc .ax{display:grid;grid-template-column'
       's:7.5em 1fr 3.5em;gap:.6em;color:var(--muted)}.cyc .ax div{position:relative;height:1.4em;border-top:1px solid'
       ' var(--line)}.cyc .ax span{position:absolute;transform:translateX(-50%);top:.2em}.cyc .ax span:first-child{tra'
       'nsform:none}')

out = [f'<style>{CSS}</style>', '<div class="cyc" role="img" aria-label="Where each build\'s cycles go, in multiples of '
       'Liftoff\'s cycles; exact numbers in the table below">', '<div class="lg">']
out += [f'<span style="--k:var(--c-{v})">{name}</span>' for _, name, v in PIECES]
out += ['<span class="tk">&#9475; measured total</span>', '</div>']
for c in BUILDS:
    tot, v = B[c]
    x, segs = 0.0, []
    for k, name, var in PIECES:
        w = v[k]
        label = f'{w:.2f}' if w / MAX > 0.06 else ''
        tone = 'lt' if k == 'base' else 'dk'
        segs.append(f'<i class="{tone}" style="left:{pct(x)};width:{pct(w)};--k:var(--c-{var})" '
                    f'title="{SHORT[c]}: {name}, {w:.2f}&times; Liftoff">{label}</i>')
        x += w
    out.append(f'<div class="row"><span class="nm">{SHORT[c]}</span><div class="tr">{"".join(segs)}'
               f'<b style="left:{pct(tot)}" title="{SHORT[c]}: measured, {tot:.2f}&times; Liftoff"></b></div>'
               f'<span class="tt">{tot:.2f}&times;</span></div>')
ticks = ''.join(f'<span style="left:{pct(t)}">{t}&times;</span>' for t in range(0, MAX + 1, 2))
out += [f'<div class="ax"><em></em><div>{ticks}</div><em></em></div>', '</div>']
out.append('<div class="center"><i>Where each build\'s cycles go, in multiples of a Liftoff run\'s (geomean of the eight programs): the model\'s estimate, split by cause, with the measured total marked by the tick.</i></div>')

head = ''.join(f'<th>{name}</th>' for _, name, _ in PIECES)
rows = ''.join(f'<tr><td>{SHORT[c]}</td>' + ''.join(f'<td>{B[c][1][k]:.2f}</td>' for k, *_ in PIECES)
               + f'<td><b>{B[c][0]:.2f}</b></td></tr>' for c in BUILDS)
out += ['<details class="aside"><summary>The numbers</summary>',
        f'<div class="tablewrap"><table class="data"><tr><th>build</th>{head}<th>measured total</th></tr>{rows}</table></div>',
        '</details>']
print('\n'.join(out))
