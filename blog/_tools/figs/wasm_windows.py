"""How much straight-line Wasm do the Wasm-R3 replays share? Each function body becomes its sequence of
opcodes (immediates dropped: which local, which constant, which offset), and every window of k consecutive
opcodes is counted by how many of the 27 programs contain it.

    python3 _tools/figs/wasm_windows.py              # prints the table
    python3 _tools/figs/wasm_windows.py --fig        # also writes _tools/data/windows.json for windows_fig.py
    python3 _tools/figs/wasm_windows.py --register   # the same over wint's register code (windows_rir.json)

--register reads each program's register code as wint's counting build dumps it, without running it:
    WINT_STATIC=~/repos/wint/.work/static/NAME.txt wint_count -n NAME.wasm
one line a function, each instruction named as superinstruction keys name it.
"""
import collections
import glob
import os
import sys
from pathlib import Path

import numpy as np

REPLAYS = os.path.expanduser('~/repos/wasm-r3/benchmarks/wasm-r3-bench')
IMG = Path(__file__).resolve().parents[2] / 'img/data_driven_interpreting'
KMAX = 64
STATIC = os.path.expanduser('~/repos/wint/.work/static')


def leb(b, i):
    r = s = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, i


def skip_leb(b, i):
    while b[i] & 0x80:
        i += 1
    return i + 1


def blocktype(b, i):
    if b[i] == 0x40 or 0x6F <= b[i] <= 0x7F:
        return i + 1
    return skip_leb(b, i)


def opcodes(b, i, end):
    """the opcodes of one function body (after its locals), as small ints; 0xFC xx as 0xFC00 | xx"""
    out = []
    while i < end:
        o = b[i]
        i += 1
        if o in (0x02, 0x03, 0x04):
            i = blocktype(b, i)
        elif o in (0x0C, 0x0D, 0x10, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0xD2, 0x41, 0x42):
            i = skip_leb(b, i)
        elif o == 0x0E:
            n, i = leb(b, i)
            for _ in range(n + 1):
                i = skip_leb(b, i)
        elif o == 0x11:
            i = skip_leb(b, skip_leb(b, i))
        elif o == 0x1C:
            n, i = leb(b, i)
            for _ in range(n):
                i = skip_leb(b, i)
        elif 0x28 <= o <= 0x3E:
            i = skip_leb(b, skip_leb(b, i))
        elif o in (0x3F, 0x40, 0xD0):
            i += 1
        elif o == 0x43:
            i += 4
        elif o == 0x44:
            i += 8
        elif o == 0xFC:
            sub, i = leb(b, i)
            o = 0xFC00 | sub
            if sub in (8,):
                i = skip_leb(b, i) + 1
            elif sub in (9, 13, 15, 16, 17):
                i = skip_leb(b, i)
            elif sub in (10, 12, 14):
                i = skip_leb(b, skip_leb(b, i))
            elif sub == 11:
                i += 1
        elif o == 0xFD or o == 0xFB or o == 0xFE:
            raise SystemExit(f'unsupported prefix {o:#x}')
        out.append(o)
    return out


def module(path):
    """[(function name or None, [opcodes])] for every defined function"""
    b = open(path, 'rb').read()
    i, nimp, bodies, names = 8, 0, [], {}
    while i < len(b):
        sid = b[i]
        size, i = leb(b, i + 1)
        se = i + size
        if sid == 2:
            n, j = leb(b, i)
            for _ in range(n):
                for _ in range(2):
                    m, j = leb(b, j)
                    j += m
                kind = b[j]
                j += 1
                if kind == 0:
                    nimp += 1
                    j = skip_leb(b, j)
                elif kind == 1:
                    j += 1
                    fl = b[j]
                    j = skip_leb(b, skip_leb(b, j + 1)) if fl & 1 else skip_leb(b, j + 1)
                elif kind == 2:
                    fl = b[j]
                    j = skip_leb(b, skip_leb(b, j + 1)) if fl & 1 else skip_leb(b, j + 1)
                elif kind == 3:
                    j += 2
        elif sid == 10:
            n, j = leb(b, i)
            for _ in range(n):
                sz, j = leb(b, j)
                be = j + sz
                nl, k = leb(b, j)
                for _ in range(nl):
                    k = skip_leb(b, k)
                    k += 1
                bodies.append(opcodes(b, k, be))
                j = be
        elif sid == 0:
            ln, j = leb(b, i)
            if b[j:j + ln] == b'name':
                j += ln
                while j < se:
                    sub = b[j]
                    sz, j = leb(b, j + 1)
                    if sub == 1:
                        n, k = leb(b, j)
                        for _ in range(n):
                            idx, k = leb(b, k)
                            m, k = leb(b, k)
                            names[idx] = b[k:k + m].decode('utf-8', 'replace')
                            k += m
                    j += sz
        i = se
    return [(names.get(nimp + f), ops) for f, ops in enumerate(bodies)]


def load():
    return {Path(f).stem: module(f) for f in sorted(glob.glob(os.path.join(REPLAYS, '*.wasm')))}


def load_register():
    """{program: [(None, [instruction ids])]}: wint's register code, one list per function"""
    ids, progs = {}, {}
    for f in sorted(glob.glob(os.path.join(STATIC, '*.txt'))):
        progs[Path(f).stem] = [(None, [ids.setdefault(t, len(ids)) for t in line.split()]) for line in open(f)]
    return progs


def streams(progs):
    """per program: its opcodes, functions concatenated with -1 between them (no window crosses one)"""
    out = {}
    for p, fns in progs.items():
        a = []
        for _, ops in fns:
            a.extend(ops)
            a.append(-1)
        out[p] = np.array(a, dtype=np.int64)
    return out


def window_hashes(progs, kmax=KMAX):
    """yields k, {program: (hash of each window of k opcodes starting at i, valid[i])}"""
    st = streams(progs)
    M = np.uint64(0x100000001B3)
    h = {p: np.zeros(len(a), dtype=np.uint64) for p, a in st.items()}
    ok = {p: np.ones(len(a), dtype=bool) for p, a in st.items()}
    for k in range(1, kmax + 1):
        for p, a in st.items():
            n = len(a) - k + 1
            x = a[k - 1:]
            hp = h[p][:n] * M ^ (x.astype(np.uint64) + np.uint64(1)) * np.uint64(0x9E3779B97F4A7C15)
            h[p] = hp
            ok[p] = ok[p][:n] & (x >= 0)
        yield k, h, ok, st


def share_counts(progs, kmax=KMAX):
    """per window size k: {number of programs containing a window: how many distinct windows}"""
    table = {}
    for k, h, ok, _ in window_hashes(progs, kmax):
        u = np.concatenate([np.unique(h[p][ok[p]]) for p in h])
        _, c = np.unique(u, return_counts=True)
        table[k] = {int(n): int(m) for n, m in zip(*np.unique(c, return_counts=True))}
    return table


def shared_at(progs, k, minprogs):
    """windows of k opcodes found in at least minprogs programs: {hash: set of programs}, and for each
    (hash, program) the functions holding it"""
    for kk, h, ok, st in window_hashes(progs, k):
        if kk == k:
            break
    owner = {}
    for p, fns in progs.items():
        f = np.repeat(np.arange(len(fns)), [len(o) + 1 for _, o in fns])
        owner[p] = f
    u = {p: np.unique(h[p][ok[p]]) for p in h}
    allh, c = np.unique(np.concatenate(list(u.values())), return_counts=True)
    keep = set(allh[c >= minprogs].tolist())
    res = collections.defaultdict(lambda: collections.defaultdict(set))
    for p in h:
        idx = np.nonzero(ok[p] & np.isin(h[p], np.array(sorted(keep), dtype=np.uint64)))[0]
        for i in idx:
            nm = progs[p][owner[p][i]][0] or f'func{owner[p][i]}'
            res[int(h[p][i])][p].add(nm)
    return res


if __name__ == '__main__':
    reg = '--register' in sys.argv
    progs = load_register() if reg else load()
    t = share_counts(progs)
    for k in (1, 2, 4, 8, 16, 32, 64):
        c = t[k]
        print(k, sum(c.values()), 'in 1:', c.get(1, 0), ' 2-4:', sum(c.get(n, 0) for n in range(2, 5)),
              ' 5+:', sum(c.get(n, 0) for n in range(5, 28)), ' max share', max(c),
              ' shared %.1f%%' % (100 * sum(m for n, m in c.items() if n >= 2) / sum(c.values())))
    if '--fig' in sys.argv or reg:
        import json
        name = 'windows_rir.json' if reg else 'windows.json'
        json.dump(t, open(Path(__file__).resolve().parents[1] / 'data' / name, 'w'))
