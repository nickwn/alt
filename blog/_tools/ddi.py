#!/usr/bin/env python3
"""Builds data_driven_interpreting.html from its source, splicing in code from the wint repository at a
pinned commit, and checks that every line of the files the post walks through appears exactly once.

    python3 _tools/ddi.py _src/data_driven_interpreting.src.html data_driven_interpreting.html

In the source, a line `<!-- code FILE A-B -->` becomes lines A..B of FILE (1-based, inclusive) as a code
block. FILE is a path in the wint repository.
"""
import html
import os
import re
import subprocess
import sys

REPO = os.path.expanduser('~/repos/wint')
COMMIT = '82bc590'
COVERED = ('wint.c', 'gen_rir.py', 'ops.py')  # every line of these must appear exactly once
LANG = {'.c': 'c', '.py': 'python', '.h': 'c'}
DIRECTIVE = re.compile(r'^\s*<!-- code (\S+) (\d+)-(\d+) -->\s*$')


def source(path, cache={}):
    if path not in cache:
        out = subprocess.run(['git', '-C', REPO, 'show', f'{COMMIT}:{path}'], capture_output=True, text=True,
                             check=True).stdout
        cache[path] = out.split('\n')
        if cache[path] and cache[path][-1] == '':
            cache[path].pop()
    return cache[path]


def main():
    src, out = sys.argv[1], sys.argv[2]
    used = {f: [0] * len(source(f)) for f in COVERED}
    res = []
    for line in open(src):
        m = DIRECTIVE.match(line)
        if not m:
            res.append(line)
            continue
        f, a, b = m.group(1), int(m.group(2)), int(m.group(3))
        lines = source(f)
        if not (1 <= a <= b <= len(lines)):
            raise SystemExit(f'{f} {a}-{b}: out of range (1-{len(lines)})')
        if f in used:
            for i in range(a - 1, b):
                used[f][i] += 1
        body = '\n'.join(lines[a - 1:b])
        lang = LANG.get(os.path.splitext(f)[1], 'plaintext')
        res.append(f'<pre><code class="language-{lang}">{html.escape(body, quote=False)}</code></pre>\n')
    bad = False
    for f, u in used.items():
        for what, test in (('missing', lambda n: n == 0), ('repeated', lambda n: n > 1)):
            runs, start = [], None
            for i, n in enumerate(u + [None]):
                hit = n is not None and test(n)
                if hit and start is None:
                    start = i
                if not hit and start is not None:
                    runs.append((start + 1, i))
                    start = None
            if runs:
                bad = True
                print(f'{f}: {what} lines ' + ', '.join(f'{a}-{b}' for a, b in runs), file=sys.stderr)
    open(out, 'w').write(''.join(res))
    if bad:
        sys.exit(1)
    print(f'{out}: every line of {", ".join(COVERED)} appears once')


if __name__ == '__main__':
    main()
