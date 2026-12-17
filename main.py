"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from <input dir>/<id>.in and writes the
solved grids to <output dir>/<id>.out (stdin to stdout when run by hand).

Each cell keeps its possible values as a bitmask (bit v set = value v is
still possible).  Propagation is queue driven:
  * a cell down to one value removes it from its row and column,
  * every inequality a < b keeps b above a's smallest value and a below
    b's largest value, so bounds travel through chains of empty cells,
  * at each fixed point a value that fits in only one cell of a row or a
    column is placed there (hidden single), and a row or column that has
    lost a value altogether is a contradiction.  A value can only appear
    or vanish in a row or column whose cells changed, so that sweep runs
    over those alone, kept as a bit per row and column.
A cell is queued only when that can lead somewhere: it became a single
value, or it has an inequality and its smallest or largest value moved.
Search branches on the open cell with the fewest values left: first the
smallest value, then (on failure) the cell without it, propagated again.
"""
import os
import sys

_TABLES = {}


def tables(n):
    t = _TABLES.get(n)
    if t is None:
        nn = n * n
        peers = []
        for c in range(nn):
            r, k = divmod(c, n)
            peers.append(tuple([r * n + j for j in range(n) if j != k]
                               + [i * n + k for i in range(n) if i != r]))
        units = [tuple(range(r * n, r * n + n)) for r in range(n)]
        units += [tuple(range(k, nn, n)) for k in range(n)]
        rowu = [nn + c // n for c in range(nn)]
        colu = [nn + n + c % n for c in range(nn)]
        # the row and the column of a cell as one pair of bits
        ubit = [(1 << (c // n)) | (1 << (n + c % n)) for c in range(nn)]
        # mask -> what an inequality leaves of the cell above it (every
        # value over the mask's smallest) and of the cell below it (every
        # value under the mask's largest); a table beats bit_length() here
        lim = 1 << (n + 1)
        hi = [0] * lim
        lo = [0] * lim
        pk = [0] * lim
        for m in range(1, lim):
            hi[m] = -((m & -m) << 1)
            lo[m] = (1 << (m.bit_length() - 1)) - 1
            # branching key: eight times the count of values left, so the
            # number of inequalities can break ties; a cell with one value
            # left is kept out of the running altogether
            pk[m] = m.bit_count() * 8 if m & (m - 1) else 9999
        t = _TABLES[n] = (peers, units, rowu, colu, ubit, hi, lo, pk)
    return t


def solve_puzzle(n, grid, ineqs):
    nn = n * n
    full = (1 << (n + 1)) - 2
    peers, units, rowu, colu, ubit, hi, lo, pk = tables(n)
    above = [[] for _ in range(nn)]  # cells that must hold a larger value
    below = [[] for _ in range(nn)]  # cells that must hold a smaller value
    hasq = [False] * nn
    deg = [0] * nn
    for a, b in ineqs:
        above[a].append(b)
        below[b].append(a)
        hasq[a] = True
        hasq[b] = True
        deg[a] += 1
        deg[b] += 1

    def prop(D, q, dirty):
        peers_ = peers
        above_ = above
        below_ = below
        hasq_ = hasq
        rowu_ = rowu
        colu_ = colu
        ubit_ = ubit
        units_ = units
        hi_ = hi
        lo_ = lo
        push = q.append
        pop = q.pop
        while True:
            while q:
                c = pop()
                m = D[c]
                if not m & (m - 1):
                    u = rowu_[c]
                    if D[u] & m:
                        # already placed here: this is a repeat queue entry
                        continue
                    D[u] |= m
                    D[colu_[c]] |= m
                    nm = ~m
                    for p in peers_[c]:
                        d = D[p]
                        if d & m:
                            nd = d & nm
                            dirty |= ubit_[p]
                            if not nd & (nd - 1):
                                if not nd:
                                    return False
                                D[p] = nd
                                push(p)
                            else:
                                D[p] = nd
                                if hasq_[p] and ((d & -d) == m or m << 1 > d):
                                    push(p)
                ab = above_[c]
                if ab:
                    keep = hi_[m]
                    for p in ab:
                        d = D[p]
                        nd = d & keep
                        if nd != d:
                            if not nd:
                                return False
                            D[p] = nd
                            dirty |= ubit_[p]
                            push(p)
                be = below_[c]
                if be:
                    keep = lo_[m]
                    for p in be:
                        d = D[p]
                        nd = d & keep
                        if nd != d:
                            if not nd:
                                return False
                            D[p] = nd
                            dirty |= ubit_[p]
                            push(p)
            # hidden singles, and every value still somewhere in each unit,
            # over the rows and columns that lost a value since the last
            # sweep (nothing can have changed in the others).  D[nn + u]
            # holds the values already placed in unit u (rows, then
            # columns), so only values not yet placed count here.
            todo = dirty
            dirty = 0
            while todo:
                ub = todo & -todo
                todo ^= ub
                k = ub.bit_length() - 1
                u = units_[k]
                once = 0
                twice = 0
                for c in u:
                    m = D[c]
                    twice |= once & m
                    once |= m
                if once != full:
                    return False
                s = once & ~twice & ~D[nn + k]
                if s:
                    # a value that fits only one cell of the unit goes there
                    for c in u:
                        m = D[c]
                        t = m & s
                        if t and m != t:
                            if t & (t - 1):
                                return False
                            D[c] = t
                            dirty |= ubit_[c]
                            push(c)
            if not q:
                return True

    def search(D):
        r = range(nn)
        pk_ = pk
        deg_ = deg
        while True:
            best = 0
            bc = 9999
            # fewest values first; among equals, the most inequalities.
            # pk scores a cell with one value left far above any open one,
            # so the scan needs no test of its own.
            for i in r:
                k = pk_[D[i]] - deg_[i]
                if k < bc:
                    bc = k
                    best = i
            if bc > 900:
                return D
            m = D[best]
            b = m & -m
            E = D[:]
            E[best] = b
            ub = ubit[best]
            if prop(E, [best], ub):
                res = search(E)
                if res is not None:
                    return res
            D[best] = m ^ b
            if not prop(D, [best], ub):
                return None

    D = [full] * nn + [0] * (2 * n)
    q = []
    for i in range(nn):
        v = grid[i]
        if v:
            D[i] = 1 << v
            q.append(i)
        elif hasq[i]:
            q.append(i)
    if not prop(D, q, (1 << (2 * n)) - 1):
        return None
    return search(D)


def run(data):
    vals = list(map(int, data.split()))
    t = vals[0]
    pos = 1
    out = []
    digits = [str(v) for v in range(10)]
    for _ in range(t):
        n = vals[pos]
        k = vals[pos + 1]
        pos += 2
        nn = n * n
        grid = vals[pos:pos + nn]
        pos += nn
        ineqs = []
        for _ in range(k):
            ineqs.append((vals[pos] * n + vals[pos + 1],
                          vals[pos + 2] * n + vals[pos + 3]))
            pos += 4
        D = solve_puzzle(n, grid, ineqs)
        if D is None:  # no solution (never for valid input): echo the givens
            D = [1 << v for v in grid]
        cells = [digits[m.bit_length() - 1] for m in D[:nn]]
        for r in range(0, nn, n):
            out.append(" ".join(cells[r:r + n]))
    return "\n".join(out) + "\n"


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    except OSError:
        names = []
    if not names:
        sys.stdout.write(run(sys.stdin.buffer.read()))
        return
    for name in names:
        with open(os.path.join(in_dir, name), "rb") as f:
            data = f.read()
        res = run(data)
        with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as f:
            f.write(res)


if __name__ == "__main__":
    main()
