#!/usr/bin/env python3
"""Inserts Wasm and AArch64 background into the post source: a primer section before "How I measure", and short
notes where each idea first matters. Each note is anchored on text that appears exactly once; it goes after the
paragraph containing the anchor (or before a code directive). Run once, before ddi.py:

    python3 _tools/ddi_background.py _src/data_driven_interpreting.src.html
"""
import sys

SRC = sys.argv[1]

PRIMER = '''
        <h2>Two machines in five minutes</h2>
        <p>
            This post lives between two machines: the one Wasm describes and the one the interpreter actually runs on. Here's just enough of each.
        </p>
        <h3>WebAssembly</h3>
        <ul class="bg">
            <li><b>A module</b> is a list of sections: types (function signatures), imports, functions, a table, a memory, globals, exports,
                element and data segments (initial contents for the table and memory), and the code. Everything is decoded once at load.</li>
            <li><b>Four value types</b> matter here: <code>i32</code>, <code>i64</code>, <code>f32</code>, <code>f64</code>. Integers have no
                sign; the operation decides (<code>i32.div_s</code> vs <code>i32.div_u</code>). About 175 opcodes are in play across the 27 replays.</li>
            <li><b>A stack machine, validated.</b> Instructions pop operands and push results, and every function is validated before it runs:
                the stack's height and types are known statically at every instruction. A Wasm stack is really a set of numbered temporaries in
                disguise, which is what Part 2 exploits.</li>
            <li><b>Locals</b> are a function's parameters plus declared variables, read and written with <code>local.get</code>,
                <code>local.set</code> and <code>local.tee</code> (set and keep it on the stack). Declared locals start at zero, every call.</li>
            <li><b>Structured control flow.</b> There's no goto. <code>block</code>, <code>loop</code> and <code>if</code> nest, and
                <code>br n</code> jumps to the <i>n</i>th enclosing label: the end of a block, or the start of a loop. <code>br_if</code> is
                conditional, <code>br_table</code> is a jump table over labels.</li>
            <li><b>Linear memory</b> is one flat, resizable byte array in 64&nbsp;KiB pages. A load or store takes a 32-bit address from the stack and
                adds a constant offset from the instruction.</li>
            <li><b>Calls</b> go straight to a function index, or through a table with <code>call_indirect</code>, which checks the callee's
                signature at run time (function pointers, in C terms).</li>
            <li><b>Traps.</b> Anything undefined in C is defined in Wasm, and the rest traps: out-of-bounds memory, division by zero,
                <code>unreachable</code>, a bad indirect call. A trap ends the run, deterministically, in every engine.</li>
        </ul>
        <h3>AArch64, and the M2 Pro it runs on</h3>
        <ul class="bg">
            <li><b>Registers.</b> 31 general registers, <code>x0</code>&ndash;<code>x30</code>, 64 bits each; <code>w9</code> is the low 32 bits of
                <code>x9</code>, and writing it zeroes the top half, which is exactly Wasm's <code>i32</code>. Separately, 32 SIMD and float registers
                <code>v0</code>&ndash;<code>v31</code>; <code>s0</code> and <code>d0</code> are the low 32 and 64 bits of <code>v0</code>.
                Moving a value between the two files takes an <code>fmov</code>.</li>
            <li><b>Load-store.</b> Arithmetic works on registers only; memory is touched by <code>ldr</code> and <code>str</code>. An address is a
                base register plus an immediate (<code>[x21, #16]</code>) or plus another register, optionally zero-extended from 32 bits or shifted
                (<code>[x8, w27, uxtw]</code>). <code>ldp</code> and <code>stp</code> load or store two registers at once, and a trailing
                <code>!</code> updates the base register in the same instruction.</li>
            <li><b>Branches.</b> <code>b.ne</code> and friends branch on the flags a <code>cmp</code> (or <code>adds</code>, <code>subs</code>)
                set; <code>cbz</code> branches on a register being zero. <code>br x0</code> jumps to the address in <code>x0</code>,
                <code>blr</code> calls through a register, and <code>ret</code> returns to the address in <code>x30</code>.</li>
            <li><b>Calling convention.</b> Normally (AAPCS64) arguments go in <code>x0</code>&ndash;<code>x7</code>, and <code>x19</code>&ndash;<code>x28</code>
                are callee-saved, so a function that wants them must save and restore them. Interpreters hate that; Part 1 shows how wint opts out.</li>
            <li><b>The core.</b> An M2 Pro performance core decodes up to 8 instructions a cycle and keeps hundreds in flight, out of order. Its M1 ancestor has
                three load units (Vol. 1); this one has a 128&nbsp;KB L1 data cache and a 192&nbsp;KB L1 instruction cache, and macOS uses 16&nbsp;KiB pages. It runs
                ahead by <i>predicting</i> every branch, including the targets of indirect ones, with history-based predictors (ITTAGE-style for
                indirect branches, AArch64-Explore Vol. 4): the prediction uses the path that led here, not just where the branch is. A wrong guess
                throws away everything fetched after the branch.</li>
            <li><b>What a core like this rewards</b>: short dependency chains (it can run lots of independent work at once, but not a chain faster
                than its latency), predictable branches, and values in registers. What an interpreter naturally produces is the opposite: every
                instruction loads its operands from memory, stores its result back, and ends in an indirect branch. The rest of this post is about
                undoing that, one piece at a time.</li>
        </ul>
'''

NOTES = [  # (anchor, 'after' the paragraph containing it, or 'before' it if the anchor is a directive, html)
    ('no stack frames, no spills, no returns.', 'after', '''
        <p class="bg">
            <b>AArch64:</b> under the normal convention, a chain of handlers would spill the interpreter's state at every call boundary that ran out
            of argument registers, and save callee-saved registers in every handler that touched them. <code>preserve_none</code> makes the callee
            save nothing and turns most general registers into argument registers, so <code>pc</code>, <code>fp</code>, memory, the operand word and
            all the value registers ride in fixed registers forever: in the handler below, <code>pc</code> is always <code>x20</code>,
            <code>fp</code> always <code>x21</code>. And <code>musttail</code> makes "call the next handler" a plain <code>br</code>, never a
            <code>blr</code>, so nothing ever returns and the stack never grows.
        </p>'''),
    ('Traps without checks.', 'after', '''
        <p class="bg">
            <b>Wasm:</b> a trap isn't something the program can catch, not even with Wasm's newer exception handling; it ends the computation, and the embedder
            gets an error. So a trap only has to stop cleanly, and the interpreter is free to make the common path pay nothing for it.
            <b>AArch64:</b> <code>brk #n</code> is a breakpoint instruction that raises <code>SIGTRAP</code>; one 4-byte instruction on a path that's
            never taken costs nothing but its space.
        </p>'''),
    ('Reading the binary is LEB128', 'after', '''
        <p class="bg">
            <b>Wasm:</b> LEB128 stores an integer 7 bits per byte, low bits first, with the top bit of each byte saying "more follows". 624,485 is
            <code>e5 8e 26</code>; small numbers, which is most of them, are one byte. Constants use the signed variant, so
            <code>i32.const -1</code> is the single byte <code>7f</code>. It's compact and slow to decode, which is one more reason to decode once.
        </p>'''),
    ('The f32 pair is the one interesting bit', 'after', '''
        <p class="bg">
            <b>AArch64:</b> integers and floats live in separate register files, with separate execution units. <code>ldr s0, [...]</code> loads 32 bits
            straight into a float register, so the value never visits an integer register; an <code>fmov</code> between the two files is cheap to issue
            but it's an extra step on the value's dependency chain, and a round trip costs 10 cycles (measured below).
        </p>'''),
    ("Wasm's integer and float semantics, which C doesn't quite share", 'after', '''
        <p class="bg">
            <b>Wasm vs C vs AArch64:</b> Wasm takes shift counts mod 32 (or 64), where C calls a shift by 32 undefined. <code>i32.div_s</code> traps on
            division by zero and on <code>INT_MIN / -1</code>; C leaves both undefined, and AArch64's <code>sdiv</code> quietly answers 0 and
            <code>INT_MIN</code>, so the trap has to be an explicit check. <code>f32.min</code> returns NaN if either input is NaN and orders &minus;0 below
            +0, which C's <code>fminf</code> doesn't promise, but AArch64's <code>fmin</code> does. And <code>i32.trunc_f32_s</code> traps on NaN or an
            out-of-range float, where <code>fcvtzs</code> saturates. Each mismatch is a few lines below.
        </p>'''),
    ('Linear memory is an 8', 'after', '''
        <p class="bg">
            <b>Wasm:</b> a wasm32 memory is at most 4&nbsp;GiB (65,536 pages), and an access's address is its 32-bit index plus the instruction's
            32-bit offset, computed without wrapping. <b>AArch64:</b> the load form <code>[x8, w27, uxtw]</code> zero-extends a 32-bit register as part of
            computing the address, so the Wasm index goes into the access exactly as Wasm defines it, with no extra instruction. Reserving 8&nbsp;GiB of
            address space costs nothing until pages are touched; it's only page tables.
        </p>'''),
    ('so <code>call_indirect</code> can check', 'after', '''
        <p class="bg">
            <b>Wasm:</b> type equality is structural: two signatures declared separately with the same parameters and results are the same type, and
            <code>call_indirect</code> must accept either. Canonicalizing at load time turns that into one integer compare at run time.
        </p>'''),
    ('got that to 1.81', 'after', '''
        <p class="bg">
            <b>Wasm:</b> validation is what makes this possible. Every instruction's effect on the stack is fixed by its type, and at a merge point
            (the end of a block, a branch to a label) the stack must have the same shape on every path. So the stack height at each instruction is a
            compile-time constant, and "the value at height 3" is a fixed place in the frame, a register in all but name. Liftoff relies on exactly
            the same property to allocate registers in one pass.
        </p>'''),
    ('makes its own continuation the new top', 'after', '''
        <p class="bg">
            <b>Wasm:</b> a <code>call</code> pops the callee's parameters off the caller's stack and pushes its results, so the arguments already sit
            in the caller's top slots, in order: that's why the callee's frame can simply start there. <b>AArch64:</b> a native call is
            <code>bl</code>, which puts the return address in <code>x30</code>; <code>ret</code> jumps back, and the core's return-address stack
            predicts it almost perfectly. wint's return is a <code>br</code> through <code>lpc</code>, predicted by the indirect predictor instead.
        </p>'''),
    ('Structured control flow, with a control stack', 'after', '''
        <p class="bg">
            <b>Wasm:</b> because control flow is structured, every branch target is a label that's still open when the branch is seen: a
            <code>loop</code>'s start (already emitted, so the target is known) or a block's end (not yet emitted, so it's patched later). A one-pass
            translator never needs a control-flow graph. Block types can also carry values, <code>(block (result i32) ...)</code>, which is the
            "branch carrying values".
        </p>'''),
    ('becomes one compare-and-branch', 'after', '''
        <p class="bg">
            <b>AArch64:</b> comparisons don't produce a value; <code>cmp</code> sets the NZCV flags and <code>b.ne</code> reads them. Apple's decoder
            fuses a compare with the branch after it into a single operation (AArch64-Explore Vol. 1). Wasm's <code>i32.ne</code> produces a 0 or 1 that
            the next <code>br_if</code> tests; doing that literally would be a <code>cset</code>, a store, a load and a <code>cbnz</code>.
        </p>'''),
    ('Every dispatch costs an indirect branch', 'after', '''
        <p class="bg">
            <b>AArch64:</b> "can't see past it" is literal. Fetch runs ahead of execution by following predictions; at a <code>br x0</code> it fetches
            from wherever the predictor says, long before <code>x0</code> is known. Most of the time that's right, and an 8-wide core keeps itself
            fed. When it's wrong, the work fetched along the wrong path is discarded and fetch restarts from the real target, so an unpredictable
            dispatch costs the whole depth of the pipeline. A superinstruction has fewer of these branches, and its internal control flow becomes
            ordinary conditional branches, each with its own predictor entry.
        </p>'''),
    ('having turned <code>i != n</code>', 'after', '''
        <p class="bg">
            <b>AArch64:</b> <code>adds</code> is an add that also sets the flags, so the loop's compare is folded into the counter update; the
            "<code>i != n</code>" test has become "the counter isn't zero yet". Three instructions per iteration, and the multiply's 3-cycle latency is
            all that's left of the loop's cost.
        </p>'''),
]


def main():
    s = open(SRC).read()
    if 'Two machines in five minutes' in s:
        raise SystemExit('already applied')
    h = '        <h2>How I measure</h2>'
    assert s.count(h) == 1
    s = s.replace(h, PRIMER.lstrip('\n') + '\n' + h, 1)
    for anchor, where, html in NOTES:
        assert s.count(anchor) == 1, anchor
        i = s.index(anchor)
        if where == 'after':
            j = s.index('</p>', i) + len('</p>')
            s = s[:j] + html + s[j:]
        else:
            j = s.rindex('\n', 0, i) + 1
            s = s[:j] + html.lstrip('\n') + '\n' + s[j:]
    css = ('<style>p.bg,ul.bg li{}p.bg{border-left:3px dotted var(--line);padding-left:.9em}'
           'ul.bg li{margin-bottom:.45em}</style>')
    s = s.replace('<body>', '<body>\n        ' + css, 1)
    open(SRC, 'w').write(s)
    print('applied', len(NOTES), 'notes')


main()
