#!/usr/bin/env python3
"""Inserts the profiling section and the per-optimization explanations into the post source, filling in
numbers from the profile sweeps, all set against Liftoff's run: ~/repos/wint/.work/prof.jsonl (wint, per
program and configuration: run-phase instructions, cycles and Instruments' top-down split) and lprof.jsonl
(Liftoff's steady run, the same measurements). Run once, before ddi.py:

    python3 _tools/ddi_profile.py _src/data_driven_interpreting.src.html
"""
import json
import math
import os
import sys

SRC = sys.argv[1]
R = [json.loads(l) for l in open(os.path.expanduser('~/repos/wint/.work/prof.jsonl'))]
D = {(r['config'], r['program']): r for r in R}
P = ['bullet', 'commanderkeen', 'fib', 'funky-kart', 'mandelbrot', 'pathfinding', 'rguistyler', 'sandspiel']
BASE = {'bullet': 166035209, 'commanderkeen': 2149097884, 'fib': 13687272613, 'funky-kart': 203180246,
        'mandelbrot': 9209363541, 'pathfinding': 2965076383, 'rguistyler': 181442192, 'sandspiel': 925941372}
LEFT = {'bullet': 0.435, 'commanderkeen': 0.464, 'fib': 0.607, 'funky-kart': 0.537, 'mandelbrot': 0.869,
        'pathfinding': 0.336, 'rguistyler': 0.124, 'sandspiel': 0.542}   # dispatches the held-out library leaves
# Liftoff's steady run phase (~/repos/wint/.work/lprof.py): the slope between 1 and 3 runs of one compiled module
L = {r['program']: r for r in map(json.loads, open(os.path.expanduser('~/repos/wint/.work/lprof.jsonl')))}


def ins(c, p): return D[c, p]['instructions']
def cyc(c, p): return D[c, p]['cycles']
def td(c, p): return D[c, p]['topdown']
def disp(p): return BASE[p] * LEFT[p]
def gm(f): return math.exp(sum(math.log(f(p)) for p in P) / len(P))
def lc(p): return L[p]['cycles']
def li(p): return L[p]['instructions']
def xl(c, p): return cyc(c, p) / lc(p)                  # wint's cycles, in Liftoff runs
def xi(c, p): return ins(c, p) / li(p)


def extra(c, p, k):
    """cycles wint spends in top-down category k (useful, back end, mispredict, front end) beyond Liftoff's own,
    as a fraction of Liftoff's run"""
    return (cyc(c, p) * td(c, p)[k] - lc(p) * L[p]['topdown'][k]) / 100 / lc(p)


def sx(x): return '0%' if round(100 * x) == 0 else f'{100 * x:+.0f}%'   # a fraction of Liftoff's run, signed
def xs(x): return f'{x:.2f}&times;'


def top(c, n=3):
    """the n programs a feature matters most to, in Liftoff runs: 'mandelbrot 1.36&times; &rarr; 1.93&times;, ...'"""
    ps = [p for p in sorted(P, key=lambda p: -(xl(c, p) - xl('all', p)))[:n] if xl(c, p) - xl('all', p) >= 0.01]
    return ', '.join(f'{p} {xs(xl("all", p))} &rarr; {xs(xl(c, p))}' for p in ps)


def ablation(c, label):
    return (f'<p class="prof"><b>Profiled now, against Liftoff:</b> with {label} turned off, wint\'s run goes from '
            f'{xs(gm(lambda p: xl("all", p)))} to {xs(gm(lambda p: xl(c, p)))} Liftoff\'s cycles (geomean of the eight); '
            f'most of all {top(c)}.')


def moved(c, p, k):
    """'+21% to +58%': wint's cycles in category k beyond Liftoff's, all features on and then with c off"""
    return f'{sx(extra("all", p, k))} to {sx(extra(c, p, k))}'


rows = []
for p in P:
    rows.append(f'<tr><td>{p}</td><td>{lc(p) / 1e6:,.0f}&nbsp;M</td><td>{xs(xl("all", p))}</td><td>{xs(xi("all", p))}</td>'
                f'<td>{(ins("all", p) - li(p)) / disp(p) + 0:+.1f}</td><td>{abs((cyc("all", p) - lc(p)) / disp(p)) < .05 and "0.0" or f"{(cyc('all', p) - lc(p)) / disp(p):+.1f}"}</td>'
                + ''.join(f'<td>{sx(extra("all", p, k))}</td>' for k in range(4)) + '</tr>')
BASELINE = ('<div class="tablewrap"><table class="data"><tr><th rowspan="2">program</th><th rowspan="2">Liftoff\'s cycles</th>'
            '<th colspan="2">wint, &times; Liftoff\'s</th><th colspan="2">added per dispatch</th>'
            '<th colspan="4">cycles added, in % of Liftoff\'s run</th></tr>'
            '<tr><th>cycles</th><th>instr.</th><th>instr.</th><th>cycles</th><th>useful</th><th>back end</th>'
            '<th>mispredict</th><th>front end</th></tr>' + ''.join(rows) + '</table></div>')


def kind(k):
    """programs sorted by how much category k adds over Liftoff"""
    return sorted(P, key=lambda p: -extra('all', p, k))


def nf(p): return xl('no_fusion', p) / xl('all', p)


MEASURE = f'''
        <h2>How I measure</h2>
        <p>
            Everything below is measured, and the measuring is half the fun, so here's the setup once. The yardstick throughout is
            Liftoff, V8's baseline compiler: the question is never "how fast is wint" but "what does being an interpreter add on top of
            what a simple compiler produces from the same Wasm".
        </p>
        <ul>
            <li><b>Held out.</b> Each of the eight programs I time runs with a library selected from the other 26 replays' profiles, never its own.
                Every build runs all 27 replays and must end with V8's memory hash: 216 runs per build, all of them matching, or it doesn't count.</li>
            <li><b>Time</b> is an interleaved A/B: the old and new builds alternate, program by program, best of 3, divided by Liftoff's time
                (<code>node --liftoff-only</code>, compile plus run) measured the same way on the same day. Laptops drift by 8&ndash;17% between
                days, so only ratios taken side by side mean anything. The current numbers were taken with macOS Low Power Mode on.
                The "1.251 &rarr; 1.188" numbers below are this geomean, before and after a change.</li>
            <li><b>Instructions and cycles</b> come from <code>proc_pid_rusage</code>, which needs no root, over the run phase only. wint's process
                exits at its call to <code>CC_SHA256</code> (an interposed library), so hashing memory isn't counted, and a run that only loads is
                subtracted. Liftoff's run is the difference between one and three runs of fresh instances of the same compiled module: Liftoff compiles
                each function lazily on its first call, so all of that lands in the first run, and what's left is its steady state. That's harsher than
                the timing ratios, which charge Liftoff its compile.
                One gotcha cost me a whole profiling sweep: macOS strips <code>DYLD_INSERT_LIBRARIES</code> when it launches a protected binary, so a
                <code>/bin/sh</code> wrapper around wint quietly hashed 128&nbsp;MB of rguistyler's memory into every "interpreter" measurement.</li>
            <li><b>Where the cycles go</b> is Instruments' CPU Counters template, which splits each cycle into useful work, back-end stalls
                (mostly waiting on loads), branch mispredicts, and front-end stalls (fetching instructions), for both wint and Liftoff. Subtracting
                Liftoff's cycles in each category from wint's gives what the interpreter <i>adds</i>, category by category.</li>
            <li><b>Dispatches</b> come from the counting build (Part 3), which counts every instruction it runs.</li>
        </ul>
        <p>
            The M-series cores have a few properties that shape everything an interpreter does. Maynard Handley's
            <a href="https://github.com/name99-org/AArch64-Explore">AArch64-Explore</a> volumes are the best map of them, and I re-measured the ones
            that matter here with tiny loops (cycles per iteration, loop overhead removed):
        </p>
        <ul>
            <li><b>A dependent load from L1 costs 3 cycles</b> (Vol. 2). Every operand an interpreter reads from memory is at least that; Liftoff
                keeps most of them in registers.</li>
            <li><b>A store followed by a load of the same address costs 1 cycle</b> when both use the same, unchanged base register plus an
                immediate offset, and <b>6.7 cycles</b> when the offset is in a register. Vol. 1 explains why: Apple's cores do "memory renaming",
                matching the load to the store's base register at rename and handing over the stored register directly, a zero-cycle load.
                Anything else goes through the store queue, about 6 cycles. When Liftoff spills, it spills to <code>[fp, #imm]</code>, the cheap
                kind. Every frame slot in wint is addressed by a byte offset from an operand word, a register, so <i>every value passed through a
                slot pays the 6.7</i>. That one fact explains half of this post.</li>
            <li><b>A round trip from an integer register to a float register and back costs 10 cycles.</b></li>
            <li><b>Register moves are free</b>: the core handles <code>mov</code> at rename (Vol. 1's zero-cycle moves).</li>
            <li><b>The instruction cache is 192&nbsp;KB</b> and each indirect branch has its own prediction (Vol. 4). Liftoff's code has almost
                no indirect branches; an interpreter has one per dispatch. Ending every handler in its own <code>br</code> gets per-handler
                prediction for free; hot handlers that don't fit in 192&nbsp;KB pay at fetch.</li>
        </ul>
        <p>
            Here's what wint adds to Liftoff's run, held out, today. The last four columns split the extra cycles by where they go, in percent of
            Liftoff's whole run, so they add up to the cycles ratio minus one; a negative number means wint spends fewer cycles there than Liftoff does:
        </p>
        {BASELINE}
        <p>
            Read the table by rows and it's three different interpreters. <b>Bullet and funky-kart</b> pay for everything: extra instructions
            ({sx(extra('all', 'bullet', 0))} and {sx(extra('all', 'funky-kart', 0))} of a Liftoff run), waiting on slots, mispredicts and fetch. Their
            profiles are flat, about 3,400 distinct handlers each, many in no training program's library, so they run closest to an unfused interpreter.
            <b>Pathfinding and rguistyler</b> retire no more instructions than Liftoff and lose almost all of it in the back end
            ({sx(extra('all', 'pathfinding', 1))} and {sx(extra('all', 'rguistyler', 1))}): values handed between handlers through slots, the 6.7-cycle
            forward Liftoff avoids by keeping them in registers. <b>Fib, sandspiel, mandelbrot and commanderkeen</b> come out near or under Liftoff, and
            not because wint's code is better: the core is busy waiting on something else in Liftoff's code too, and wint's overhead fills the wait.
            Mandelbrot runs {xs(xi('all', 'mandelbrot'))} Liftoff's instructions, {sx(extra('all', 'mandelbrot', 0))} of a Liftoff run more in useful
            cycles, and gets {-100 * extra('all', 'mandelbrot', 1):.0f}% back in the back end: Liftoff spends {L['mandelbrot']['topdown'][1]:.0f}% of its
            run waiting on floating-point latency, and wint's extra instructions retire in those gaps. Fib, sandspiel and commanderkeen spend
            {L['fib']['topdown'][2]:.0f}%, {L['sandspiel']['topdown'][2]:.0f}% and {L['commanderkeen']['topdown'][2]:.0f}% of Liftoff's run on
            mispredicts, and wint mispredicts <i>less</i> ({sx(extra('all', 'fib', 2))}, {sx(extra('all', 'sandspiel', 2))} and
            {sx(extra('all', 'commanderkeen', 2))}). BBQ, JSC's baseline compiler, mispredicts little on the same three (see "Against JavaScriptCore"), so the branches
            themselves are predictable: it's Liftoff's code for them that isn't, not wint that's especially good. Commanderkeen also
            retires {xs(xi('all', 'commanderkeen'))} Liftoff's instructions, which I haven't explained either. Every optimization below goes after
            one of the first two kinds of overhead.
        </p>
'''

INS = {  # directive -> (before or after, html)
    'wint.c 26-32': ('after', f'''
        <p class="prof">
            <b>On an M-series core</b>, a handler's last instruction is a <code>br</code> to the next handler. Each of those branches is a separate site
            for the indirect branch predictor, so it learns, per handler, what usually comes next: <code>r_i32_add_sis</code> followed by
            <code>r_i32_ne_rst</code>, say. That's the classic argument for threaded code over a <code>switch</code> loop with one shared branch.
            It isn't free: Liftoff's code has no such branches at all, and wint's mispredicts cost bullet {sx(extra('all', 'bullet', 2))} and funky-kart
            {sx(extra('all', 'funky-kart', 2))} of a Liftoff run beyond Liftoff's own, because their handlers have many successors.
        </p>'''),
    'wint.c 93-119': ('after', f'''
        <p class="prof">
            <b>The operand word rides with the handler.</b> This is the single biggest thing in the post. Originally a handler loaded its operand word
            as its first act: <code>ldr x26, [x20, #8]</code>, a 3-cycle L1 load, then pulled a field out of it, then loaded the slot it named, another
            3 cycles, then did its one add. Liftoff's add has its operands in registers already; wint's sat 6 cycles behind two loads. Its slot loads
            couldn't start until that first load was back, and a <code>br</code> handler couldn't even
            load its target. Passing <code>pc[1].u</code> as an argument lets clang fetch the next handler pointer and its operand word with one
            <code>ldp x0, x26, [x20, #16]!</code>, before the branch. By the time the next handler starts, its operands are already in a register:
            one 3-cycle load gone from the critical path of every single dispatch.
            Held out: 1.251 &rarr; 1.188, fib 10.8% faster, sandspiel 9.7%, pathfinding 6.5%, commanderkeen 3.6%, every program faster.
            Fib and sandspiel gain most because they're the programs that run at 5+ instructions a cycle: their time <i>is</i> that chain.
        </p>'''),
    'wint.c 152-189': ('after', '''
        <p class="prof">
            <b>Why signals:</b> a bounds check is a compare and a branch on every memory access and every <code>call_indirect</code>. Liftoff on
            64-bit hosts uses guard regions too, so checks would be pure overhead over it. Never-taken branches are
            cheap on these cores, but they still take decode and issue slots and grow every handler. A guard page costs nothing until it's touched.
            The function table switched to a guard region, together with zeroing callees' locals 32 bytes per store (below), in one change: 2.09 &rarr; 2.00,
            commanderkeen 21% faster (it zeroed 1.5 billion slots; one of its hot functions has 158 locals).
        </p>'''),
    'wint.c 216-255': ('after', f'''
        <p class="prof">
            <b>f32 through float registers.</b> Slots hold 64-bit integers, so an f32 read used to be <code>ldr w</code> plus <code>fmov s0, w8</code>,
            and a write the reverse. Each crossing between the integer and float register files is on the value's dependency chain, and a round trip
            costs 10 cycles here; Liftoff keeps floats in float registers and never crosses. Now an f32 slot is read with <code>ldr s</code> straight
            into a float register and written with <code>str d</code>
            (the upper half of an f32 slot is never read, and a 64-bit store still forwards to a later 64-bit copy).
            1.392 &rarr; 1.365; bullet, which is mostly f32 physics, 7.9% faster; funky-kart 3.8%. The first version left loop handlers storing f32 locals
            the old way and missed one: funky-kart under bullet's library stopped matching V8, and the 216-run check caught it.
        </p>'''),
    'wint.c 372-387': ('after', '''
        <p class="prof">
            <b>Base plus offset first.</b> <code>ADDR</code> used to compute <code>mem + address + offset</code> left to right, so after the address came
            back from its slot (3 cycles), an add still sat between it and the access. Liftoff folds the offset into the access. Written as
            <code>(mem + offset) + address</code>, the first add
            depends only on the operand word, which arrived with the handler, so it's done early, and the access takes the address as its index
            register (<code>ldr w24, [x8, w27, uxtw]</code>). 1.192 &rarr; 1.180: pathfinding 2.2% faster, funky-kart 1.4%, bullet, sandspiel and
            rguistyler about 1%.
        </p>'''),
    'wint.c 2312-2414': ('after', '''
        <p class="prof">
            A small detail in <code>run</code>: the trampoline enters through <code>h_call</code> like any other call, so the first function's locals
            are zeroed the same way and its return lands on <code>h_halt</code>, which simply returns out of the whole chain of tail calls.
        </p>'''),
    'wint.c 1870-1907': ('after', '''
        <p class="prof">
            <b>Byte offsets.</b> The translator writes slot <i>numbers</i>, and handlers used to address <code>fp + 8 * n</code>. AArch64 can fold a scale
            into a load, but only by the access size: <code>ldr w9, [x21, x9, lsl #2]</code> scales by 4, never 8. So every 32-bit slot read (i32, f32)
            needed its own <code>lsl</code> first, which turned out to be 9% of bullet's instructions, instructions Liftoff never runs. Pre-scaling at
            load time removed them: 1.364 &rarr; 1.355, bullet 3.6% faster. It limits frames to 8,191 slots; the biggest frame in the 27 replays has 4,155.
        </p>
        <p class="prof">
            <b>Lanes.</b> Decoding fields was a third of the handlers' instructions: a 64-bit load, then a shift and a mask per 16-bit field. With each
            handler's fields moved into 32-bit halves of their own, a lone field in the low half is an index as it is (<code>uxtw</code> in the load
            itself), and a packed immediate in the high half needs nothing. <code>h_mov</code> went from 7 instructions to 5.
            1.259 &rarr; 1.251, funky-kart 1.8% faster. The opposite idea, one <code>ldrh</code> per field, cut retired instructions by 6&ndash;16% and made
            every program slower, up to 14.9%: loads are the scarce resource, and shifts on otherwise idle ALUs are free.
        </p>'''),
    'ops.py 26-76': ('after', '''
        <p class="prof">
            f32 and f64 loads put their value straight into a float register, and stores take it from one, for the same 10-cycle reason as the f32 slots
            in Part 1: a float loaded from memory is almost always used as a float next.
        </p>'''),
    'gen_rir.py 56-114': ('after', '''
        <p class="prof">
            Why all these registers? Because of the 6.7-cycle slot. Liftoff's register allocator keeps a value in a register from the instruction that
            makes it to the one that uses it; wint's default is a slot. Every register treatment below takes a value that would have gone through a slot
            and keeps it where it is. Each kind's registers are <i>passed</i> to every handler, which costs nothing (<code>preserve_none</code> keeps them
            put), and the before-last move, <code>mov x25, x24</code>, is a zero-cycle move handled at rename.
        </p>'''),
    'gen_rir.py 245-328': ('after', '''
        <p class="prof">
            <b>Packed immediates</b> are <code>packs()</code> above. An immediate used to be a word of its own after the operand word: a second load per
            instruction, and a word more of code. Liftoff encodes immediates in the instruction itself. With i32 and f32 immediates in the operand word's
            high half, the one load that brings the fields brings it.
            1.499 &rarr; 1.478: pathfinding 4.5% faster, fib 4.1%, rguistyler 3.2%. Fib's instruction count didn't change at all; its operand simply arrives
            sooner. (On the unfused build it was neutral: there, fib's immediate now waits for a shift after the shared load instead of arriving by its own
            load in parallel. Superinstructions hide the shift.)
        </p>'''),
    'gen_rir.py 477-535': ('after', '''
        <p class="prof">
            <b>The return stack's top in registers.</b> A call used to push <code>{pc, fp}</code> with a post-incremented store, and a return popped them a
            few cycles later. A post-incremented base doesn't get memory renaming, so the return's load of <code>fp</code> took the slow store-queue path,
            and <i>every</i> slot access after the return waited on <code>fp</code>. Liftoff's frame pointer is restored from the machine stack with a
            <code>ret</code> the return-address stack predicts, and nothing reads a slot through a just-reloaded base. Now wint's top entry lives in
            <code>lpc</code>, <code>lfp</code>: the same one store
            and one load per call, but the load is of an older entry that nothing waits on until the next return. 1.185 &rarr; 1.159: pathfinding 7.1% faster,
            fib 3.2%, rguistyler 2.0%. Pushing further didn't pay: return-stack entries that also carried the continuation's handler and first operand word
            made fib 6.5% slower (two more loads and stores per call, and a 32-byte entry).
        </p>
        <p class="prof">
            <b>Zeroing in the call.</b> <code>h_call</code> zeroes 8 of the callee's locals with straight-line 8-byte stores and no branch, and
            <code>h_zero</code> does larger ranges 32 bytes per store. Before, a callee's entry zeroed its locals in a loop. The pre-pass (below) later made
            most calls zero nothing at all.
        </p>'''),
    'wint.c 550-593': ('after', ablation('no_mirror', 'the mirror') + f''' Mandelbrot's back-end stalls beyond Liftoff's go from
            {moved('no_mirror', 'mandelbrot', 1)} of a Liftoff run: its f64 values, handed from one handler to the next through slots, pay the
            6.7-cycle forward every time, where Liftoff hands them over in a register. When the mirror first went in (1.62 &rarr; 1.46), mandelbrot's
            unfused build went from 11.2&nbsp;s to 8.9&nbsp;s.</p>'''),
    'wint.c 629-656': ('after', ablation('no_pin', 'f64 pins') + f''' Mandelbrot's back-end stalls beyond Liftoff's go from
            {moved('no_pin', 'mandelbrot', 1)}: its loop-carried <code>x</code> and <code>y</code> are exactly the two pinned locals, and Liftoff keeps
            them in registers across the loop too. When pins went in, mandelbrot went from 1.28&times; Liftoff to 1.08&times;.</p>
        <p class="prof">
            Why only f64? Pinning integer and f32 locals too made the geomean 4.3% <i>worse</i> (sandspiel 18%): those locals are written all through hot code,
            and a write to a pinned register has to end a superinstruction window, because a fused handler wouldn't update the register. A variant that wrote
            the slot and synced the register with a separate fusible instruction was worse still (1.475 &rarr; 1.566). On the unfused build integer pins make
            pathfinding 7% faster: the loss is all in fusion. And a second integer accumulator, estimated first, would have served 0&ndash;8% of integer
            slot reads: most reads are of locals written further back.
        </p>'''),
    'wint.c 938-983': ('after', ablation('no_retacc', 'call results in the accumulator') + '''
            Fib is almost all calls, and its next instruction after a call reads the result; Liftoff returns it in <code>w0</code>, and without this
            wint waits on the store of the return value to the frame and the forward back.</p>'''),
    'wint.c 893-937': ('after', '''
        <p class="prof">
            A compare-and-branch is one handler: the comparison's result never exists as a boolean in a slot, and the branch is a conditional branch in
            the handler, predicted per handler. Making <code>br_if</code> on an
            <code>eqz</code> and <code>select</code> also read their condition from a mirrored
            accumulator was measured and dropped (1.181 &rarr; 1.178, funky-kart 2.1% faster but pathfinding 2.0% slower).
        </p>'''),
    'wint.c 1076-1271': ('after', '''
        <p class="prof">
            <b>Zeroing only what a read can see:</b> 1.163 &rarr; 1.108, the largest single gain in a long while. Before this, every local that wasn't
            block-local was zeroed on every call. Now fib's recursive call needs no stores at
            all (<code>h_calln</code>) and commanderkeen's hot callees far
            fewer: commanderkeen 19.0% faster, pathfinding 6.1%, fib 5.0%, bullet 3.0%, mandelbrot unchanged.
        </p>'''),
    'gen_rir.py 1004-1035': ('after', ablation('no_prev', 'the result-before-last register') + f'''
            Rguistyler's back-end stalls beyond Liftoff's go from {moved('no_prev', 'rguistyler', 1)} of a Liftoff run: its hot function
            re-reads the same pointers from memory in every statement; with only one accumulator, each first result went out to its
            slot and came back 6.7 cycles later. This one went in for f32 first (1.359 &rarr; 1.343, bullet 5.0%), then for every kind (1.285 &rarr; 1.278).</p>'''),
    'wint.c 81-92': ('after', '''
        <p class="prof">
            The counting build is the same source with this one macro switched on, so its profile describes exactly the code the real build runs.
            The counter is an add to memory per dispatch; it slows the run a lot but changes nothing about which instructions run, which is all a
            profile needs.
        </p>'''),
    'wint.c 2415-2532': ('after', f'''
        <p class="prof">
            What profiling says, before any library: unfused, the eight programs dispatch between {BASE['rguistyler'] / 1e9:.2f} and {BASE['fib'] / 1e9:.1f}
            billion times. Held out, the library leaves {100 * LEFT['rguistyler']:.0f}% of rguistyler's dispatches, {100 * LEFT['pathfinding']:.0f}% of
            pathfinding's, {100 * LEFT['bullet']:.0f}&ndash;{100 * LEFT['sandspiel']:.0f}% of bullet's, commanderkeen's, funky-kart's and sandspiel's,
            {100 * LEFT['fib']:.0f}% of fib's and {100 * LEFT['mandelbrot']:.0f}% of mandelbrot's. Against Liftoff, fusion is most of the story: unfused,
            wint's run is {xs(gm(lambda p: xl('no_fusion', p)))} Liftoff's cycles instead of {xs(gm(lambda p: xl('all', p)))} (geomean): pathfinding
            {xs(xl('no_fusion', 'pathfinding'))} instead of {xs(xl('all', 'pathfinding'))}, fib {xs(xl('no_fusion', 'fib'))} instead of
            {xs(xl('all', 'fib'))}, and mandelbrot barely moves ({xs(xl('no_fusion', 'mandelbrot'))}), because it's bound by floating-point latency,
            not dispatch. Unfused, mispredicts become the biggest thing wint adds: {moved('no_fusion', 'fib', 2).split(' to ')[1]} of a Liftoff run for
            fib instead of {sx(extra('all', 'fib', 2))}, {moved('no_fusion', 'pathfinding', 2).split(' to ')[1]} for pathfinding instead of
            {sx(extra('all', 'pathfinding', 2))}. A superinstruction removes the branches the predictor finds hardest, the ones between handlers,
            which Liftoff's straight-line code never had.
        </p>'''),
    'library.py 69-81': ('after', '''
        <p class="prof">
            The estimate has to match what the loader will actually do, or the ranking optimizes the wrong thing. It once didn't: when matching restarts
            at a branch target inside a window, it credited the windows from there with the target's whole count, including executions already saved by the
            window around them, and rguistyler's estimated saving came out larger than its dispatches. Now matching tracks each instruction's executions
            not yet inside a window, and the estimate equals the counting build's dispatches exactly (held-out fib: 8,306,175,181 both ways).
        </p>'''),
    'library.py 143-174': ('after', '''
        <p class="prof">
            One ranking for keys and loops is recent. An earlier version let a loop claim the windows inside it, so keys used only inside training loops
            ranked lower. Bullet got 4.8% slower: other programs run the same windows outside loops. Keys are ranked by their use everywhere.
            More keys didn't help either: 150,000 kept every program within 1% and grew the binary to 32&nbsp;MB; windows of up to 12 instructions changed
            the geomean by 0.3%.
        </p>'''),
    'gen_rir.py 717-823': ('after', '''
        <p class="prof">
            <b>Variants:</b> in executed superinstructions, 22&ndash;23% of slot fields name a slot an earlier component of the same window already read or
            wrote. Reading it again costs a load; reading it after a write costs the 6.7-cycle forward; Liftoff would have it in a register. A variant
            keeps it in a C variable instead, which clang puts in a register.
            1.343 &rarr; 1.290: rguistyler 16.7% faster, pathfinding 6.1%. Four per key instead of one: 1.292 &rarr; 1.285. The first version loaded a class
            inside one arm of a <code>select</code>'s <code>?:</code>, so on the other arm the variable was never loaded, and boa looped forever; bisecting
            over the variants found it, and now classes load at the start of the component that first reads them.
        </p>
        <p class="prof">
            <b>Loop forms:</b> 1.480 &rarr; 1.437. Pathfinding got 17.8% faster: 31% of its dispatches are one byte-copy loop, which two other programs also
            run (its unfused build went from 2,651 to 2,046&nbsp;ms). A loop form is the closest wint gets to what Liftoff does: one handler, the loop's
            body as straight-line machine code, a predicted backward branch. Allowing exits inside loops and loops closed by a <code>br</code>: 1.437 &rarr; 1.394,
            rguistyler 22.1% faster, because 28% of its dispatches are two 8-instruction loops with an exit that other programs share (158.8 &rarr; 123.3&nbsp;ms
            unfused). Longer loops, up to 64 instructions with branches inside, would cover a third of commanderkeen's and funky-kart's dispatches, but no
            other program has those loops, so a held-out library never would.
        </p>
        <p class="prof">
            What a superinstruction must <i>not</i> do: keys used to lump f32 and f64 add, sub, mul and div into one component that branched on the
            operation, to make more windows match. Removing that made bullet 5% faster (it ran 37 million of those branches, and its instructions fell 14%);
            putting it back once made mandelbrot 36% slower, because the branch sat on its floating-point critical path.
        </p>'''),
    'gen_rir.py 832-875': ('after', f'''
        <p class="prof">
            <b>Link order.</b> Bullet once lost 22% of its cycles to instruction delivery: it runs 3,457 distinct handlers, scattered through a 25&nbsp;MB binary,
            and the instruction cache is 192&nbsp;KB. Linking in order of bullet's own counts made it 11.5% faster, an upper bound using data the protocol
            doesn't allow. Ordering by the training programs' use: 1.277 &rarr; 1.266, bullet 4.8% faster. Today wint's front end adds
            {sx(extra('all', 'bullet', 3))} of a Liftoff run to bullet and {sx(extra('all', 'funky-kart', 3))} to funky-kart: about 1,300 of the handlers
            funky-kart runs aren't used by any training program, so nothing can place them, while Liftoff lays out each function's code contiguously.
            Profile-guided optimization of wint itself went the other way: 25&ndash;44% slower,
            because clang compiled the handlers the training programs rarely use as cold code, and a held-out program uses lots of them.
        </p>'''),
    'wint.c 1908-2022': ('after', '''
        <p class="prof">
            <b>Windows through branch targets:</b> a window used to end before every branch target, so a target reached both by a jump and by falling through
            split the code on both sides. In fib, a lone constant at an <code>else</code> and the join after it ran 8% of all dispatches. Since fusion only
            rewrites the window's first handler word, a window may run straight through a target: 1.268 &rarr; 1.255, pathfinding 5.1% faster, fib 1.6%
            (its dispatches fell 8.4%, its time less: fib's time is the latency chain into its branches). Without the restart at a window's end, rguistyler
            dispatched 12% more: the path that went through the target continued inside the target's own window, unfused.
        </p>
        <p class="prof">
            Things that cut dispatches and still lost: canonical forms (compares always branching on true, commutative operands in one order) cut
            dispatches by up to 12% and made the geomean 1.122 &rarr; 1.136, fib 7.3% slower, because its entry compare now branched the other way;
            relaxed matching (an instruction matching a key in a different but equivalent operand form) cut bullet's dispatches 11% and made it 2% slower, by
            reading a mirrored value back from its slot. Fewer dispatches only help when they're on the critical path.
        </p>'''),
}


def main():
    s = open(SRC).read()
    if 'How I measure' in s:
        raise SystemExit('already applied')
    s = s.replace('        <h2>Part 1: the boring parts</h2>', MEASURE + '\n        <h2>Part 1: the boring parts</h2>', 1)
    for k, (where, html) in INS.items():
        d = f'<!-- code {k} -->'
        assert s.count(d) == 1, k
        html = html.lstrip('\n')
        s = s.replace(d, d + '\n' + html if where == 'after' else html + '\n' + d)
    css = ('<style>table.data{border-collapse:collapse;font-size:.78em;line-height:1.35;margin:1.2em 0;width:100%;'
           'font-variant-numeric:tabular-nums}table.data th,table.data td{padding:.3em .45em;text-align:right;'
           'border-bottom:1px solid var(--line)}table.data th{font-weight:400;color:var(--muted)}'
           'table.data td:first-child,table.data th:first-child{text-align:left}.tablewrap{overflow-x:auto}'
           'p.prof{border-left:3px solid var(--line);padding-left:.9em}</style>')
    s = s.replace('<body>', '<body>\n        ' + css, 1)
    open(SRC, 'w').write(s)
    print('applied')


main()
