#!/usr/bin/env python3
"""Inserts the JavaScriptCore comparison (BBQ, its baseline compiler, and IPInt, its interpreter) before "Where it
lands", from ~/repos/wint/.work: engines.jsonl (interleaved best-of-3 times of wint, Liftoff, BBQ and IPInt),
lprof.jsonl and jprof.jsonl (Liftoff's, BBQ's and IPInt's steady run phase) and prof.jsonl (wint's). Run once:

    python3 _tools/ddi_jsc.py _src/data_driven_interpreting.src.html
"""
import json
import math
import os
import sys

SRC = sys.argv[1]
WK = os.path.expanduser('~/repos/wint/.work')
P = ['bullet', 'commanderkeen', 'fib', 'funky-kart', 'mandelbrot', 'pathfinding', 'rguistyler', 'sandspiel']
T = {r['program']: r for r in map(json.loads, open(os.path.join(WK, 'engines.jsonl')))}
RUN = {('liftoff', r['program']): r for r in map(json.loads, open(os.path.join(WK, 'lprof.jsonl')))}
RUN.update({('wint', r['program']): r for r in map(json.loads, open(os.path.join(WK, 'prof.jsonl'))) if r['config'] == 'all'})
RUN.update({(r['engine'], r['program']): r for r in map(json.loads, open(os.path.join(WK, 'jprof.jsonl')))})
E = ['bbq', 'wint', 'ipint']
NAME = {'liftoff': 'Liftoff', 'bbq': 'BBQ', 'wint': 'wint', 'ipint': 'IPInt'}


def t(e, p): return T[p][e] / T[p]['liftoff']
def c(e, p): return RUN[e, p]['cycles'] / RUN['liftoff', p]['cycles']
def i(e, p): return RUN[e, p]['instructions'] / RUN['liftoff', p]['instructions']
def mis(e, p): return RUN[e, p]['topdown'][2]
def gm(f): return math.exp(sum(math.log(f(p)) for p in P) / len(P))
def x(v): return f'{v:.2f}' if v < 10 else f'{v:.1f}'


rows = ''.join(f'<tr><td>{p}</td><td>{T[p]["liftoff"]:,.1f}</td>' + ''.join(f'<td>{x(t(e, p))}</td>' for e in E) + '</tr>' for p in P)
rows += '<tr><td><b>geomean</b></td><td></td>' + ''.join(f'<td><b>{x(gm(lambda p: t(e, p)))}</b></td>' for e in E) + '</tr>'
TIMES = ('<div class="tablewrap"><table class="data"><tr><th>program</th><th>Liftoff, ms</th>'
         + ''.join(f'<th>{NAME[e]}</th>' for e in E) + '</tr>' + rows + '</table></div>')

rows = ''.join(f'<tr><td>{p}</td>' + ''.join(f'<td>{x(i(e, p))}</td>' for e in E) + ''.join(f'<td>{x(c(e, p))}</td>' for e in E)
               + ''.join(f'<td>{mis(e, p):.0f}%</td>' for e in ['liftoff'] + E) + '</tr>' for p in P)
RUNS = ('<div class="tablewrap"><table class="data"><tr><th rowspan="2">program</th><th colspan="3">instructions, &times; Liftoff\'s</th>'
        '<th colspan="3">cycles, &times; Liftoff\'s</th><th colspan="4">share of cycles lost to mispredicts</th></tr><tr>'
        + ''.join(f'<th>{NAME[e]}</th>' for e in E) * 2 + ''.join(f'<th>{NAME[e]}</th>' for e in ['liftoff'] + E) + '</tr>'
        + rows + '</table></div>')

ip = lambda p: T[p]['ipint'] / T[p]['wint']
SECTION = f'''
        <h2>Against JavaScriptCore</h2>
        <p>
            Liftoff is one engine's idea of a baseline. Safari's engine, JavaScriptCore, runs Wasm in three tiers: <b>IPInt</b>, an interpreter that
            every function starts in; <b>BBQ</b> ("build bytecode quickly"), a single-pass baseline compiler like Liftoff; and <b>OMG</b>, the optimizing
            compiler. JSC's interpreter is the interesting one here: it's a production Wasm interpreter, hand-written in JSC's portable assembly, and, as far as I know,
            what JSC runs where it isn't allowed to compile. The <code>jsc</code> shell that ships with macOS can pin each tier:
            <code>--useBBQJIT=false --useOMGJIT=false</code> for IPInt alone, and for BBQ alone OMG off, BBQ's tier-up checks off, and a warm-up
            threshold of 0, so every function moves to BBQ on its first call (as <code>--liftoff-only</code> compiles each function on its first call).
            Every run of every tier ends with V8's memory hash.
        </p>
        <p>
            Times, interleaved with wint and Liftoff on the same day, best of 3, compile plus run, as a multiple of Liftoff's:
        </p>
        {TIMES}
        <p>
            BBQ and Liftoff are the same idea with different strengths: {x(gm(lambda p: t('bbq', p)))}&times; overall, BBQ twice as fast on sandspiel
            and 1.5&times; slower on mandelbrot. wint is {x(gm(lambda p: t('wint', p)) / gm(lambda p: t('bbq', p)))}&times; BBQ. And against the other
            interpreter, wint is {x(gm(ip))}&times; faster ({x(min(ip(p) for p in P))}&times; on commanderkeen to {x(max(ip(p) for p in P))}&times;
            on rguistyler).
        </p>
        <p>
            Over the run phase, measured the way Liftoff's was (the slope between one run and several of one compiled module):
        </p>
        {RUNS}
        <p>
            <b>IPInt is what this post started from.</b> It interprets Wasm bytecode in place: one dispatch per Wasm instruction, operands on a
            stack in memory. It retires {x(min(i('ipint', p) for p in P))}&ndash;{x(max(i('ipint', p) for p in P))}&times; Liftoff's instructions, where
            wint retires {x(min(i('wint', p) for p in P))}&ndash;{x(max(i('wint', p) for p in P))}&times;, and it loses
            {min(mis('ipint', p) for p in P):.0f}&ndash;{max(mis('ipint', p) for p in P):.0f}% of its cycles to mispredicts, where wint loses
            {max(mis('wint', p) for p in P):.0f}% at most. Those are the two costs of Parts 2 and 3: register form takes the stack traffic out
            (four Wasm instructions become one handler), and superinstructions take the dispatches out. My own first engine, which interpreted
            bytecode more or less in place, ran at 2.04&times; Liftoff even with superinstructions; IPInt, built for fast startup and small
            memory rather than peak speed, has neither.
        </p>
        <p>
            <b>BBQ is a check on Liftoff.</b> Earlier, wint mispredicted less than Liftoff on fib, sandspiel and commanderkeen.
            BBQ settles it: on the same programs it loses {mis('bbq', 'fib'):.0f}%, {mis('bbq', 'sandspiel'):.0f}% and
            {mis('bbq', 'commanderkeen'):.0f}% of its cycles to mispredicts, against Liftoff's {mis('liftoff', 'fib'):.0f}%,
            {mis('liftoff', 'sandspiel'):.0f}% and {mis('liftoff', 'commanderkeen'):.0f}%. Those programs' branches are predictable; something in the
            code Liftoff generates for them isn't. That's also most of why wint beats Liftoff on commanderkeen and ties it on sandspiel, and of why
            BBQ beats Liftoff on all three (and wint on two of them). Mandelbrot is the other way around: BBQ waits in the back end for {RUN['bbq', 'mandelbrot']['topdown'][1]:.0f}% of its
            cycles, against Liftoff's {RUN['liftoff', 'mandelbrot']['topdown'][1]:.0f}%, retiring {RUN['bbq', 'mandelbrot']['instructions'] /
            RUN['bbq', 'mandelbrot']['cycles']:.2f} instructions a cycle; my guess is longer floating-point dependency chains in its loop, but I haven't
            read its code. A baseline compiler's speed depends a lot on a few code-generation choices, which is one more reason to compare against
            two of them.
        </p>
'''


def main():
    s = open(SRC).read()
    if '<h2>Against JavaScriptCore</h2>' in s:
        raise SystemExit('already applied')
    h = '        <h2>Where it lands</h2>'
    assert s.count(h) == 1
    s = s.replace(h, SECTION.lstrip('\n') + '\n' + h, 1)
    open(SRC, 'w').write(s)
    print('applied')


main()
