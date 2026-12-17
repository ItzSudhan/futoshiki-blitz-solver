"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from <input dir>/<id>.in and writes the
solved grids to <output dir>/<id>.out.

Each cell keeps its possible values as a bitmask (bit v set = value v is
still possible).  Propagation is queue driven:
  * a cell down to one value removes it from its row and column,
  * every inequality a < b keeps b above a's smallest value and a below
    b's largest value, so bounds travel through chains of empty cells,
  * at each fixed point a value that fits in only one cell of a row or a
    column is placed there (hidden single).
Search branches on the open cell with the fewest values left.
"""
import os
import sys


def solve_puzzle(n, grid, ineqs):
    nn = n * n
    full = (1 << (n + 1)) - 2
    peers = []
    for c in range(nn):
        r, k = divmod(c, n)
        peers.append([r * n + j for j in range(n) if j != k]
                     + [i * n + k for i in range(n) if i != r])
    units = [list(range(r * n, r * n + n)) for r in range(n)]
    units += [list(range(k, nn, n)) for k in range(n)]
    above = [[] for _ in range(nn)]  # cells that must hold a larger value
    below = [[] for _ in range(nn)]  # cells that must hold a smaller value
    for a, b in ineqs:
        above[a].append(b)
        below[b].append(a)

    def prop(D, q):
        while True:
            while q:
                c = q.pop()
                m = D[c]
                if not m & (m - 1):
                    nm = ~m
                    for p in peers[c]:
                        d = D[p]
                        if d & m:
                            d &= nm
                            if not d:
                                return False
                            D[p] = d
                            q.append(p)
                ab = above[c]
                if ab:
                    keep = -((m & -m) << 1)
                    for p in ab:
                        d = D[p]
                        nd = d & keep
                        if nd != d:
                            if not nd:
                                return False
                            D[p] = nd
                            q.append(p)
                be = below[c]
                if be:
                    keep = (1 << (m.bit_length() - 1)) - 1
                    for p in be:
                        d = D[p]
                        nd = d & keep
                        if nd != d:
                            if not nd:
                                return False
                            D[p] = nd
                            q.append(p)
            # hidden singles
            for u in units:
                once = 0
                twice = 0
                for c in u:
                    m = D[c]
                    twice |= once & m
                    once |= m
                if once != full:
                    return False
                single = once & ~twice
                if single:
                    for c in u:
                        m = D[c]
                        s = m & single
                        if s and m != s:
                            if s & (s - 1):
                                return False
                            D[c] = s
                            q.append(c)
            if not q:
                return True

    def search(D):
        while True:
            best = -1
            bc = 99
            for i in range(nn):
                k = D[i].bit_count()
                if 1 < k < bc:
                    bc = k
                    best = i
                    if k == 2:
                        break
            if best < 0:
                return D
            m = D[best]
            b = m & -m
            E = D[:]
            E[best] = b
            if prop(E, [best]):
                r = search(E)
                if r is not None:
                    return r
            D[best] = m ^ b
            if not prop(D, [best]):
                return None

    D = [full] * nn
    q = []
    for i, v in enumerate(grid):
        if v:
            D[i] = 1 << v
            q.append(i)
    q.extend(range(nn))
    if not prop(D, q):
        return None
    return search(D)


def run(data):
    it = iter(data.split())
    t = int(next(it))
    out = []
    for _ in range(t):
        n = int(next(it))
        k = int(next(it))
        grid = [int(next(it)) for _ in range(n * n)]
        ineqs = []
        for _ in range(k):
            r1 = int(next(it)); c1 = int(next(it))
            r2 = int(next(it)); c2 = int(next(it))
            ineqs.append((r1 * n + c1, r2 * n + c2))
        D = solve_puzzle(n, grid, ineqs)
        vals = [m.bit_length() - 1 for m in D]
        for r in range(n):
            out.append(" ".join(map(str, vals[r * n:r * n + n])))
    return "\n".join(out) + "\n"


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = []
    try:
        names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    except OSError:
        pass
    if not names:
        sys.stdout.write(run(sys.stdin.read()))
        return
    for name in names:
        with open(os.path.join(in_dir, name)) as f:
            data = f.read()
        res = run(data)
        with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as f:
            f.write(res)


main()
