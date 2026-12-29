"""Read one trace from learn.py. Rebuild P(k) without union-find. No Java invocation."""
import sys
import re
from pathlib import Path


def largest(n, active):
    adj = [[] for _ in range(n)]
    for a, b in active.values():
        adj[a].append(b)
        adj[b].append(a)
    seen = set()
    big = 0
    for source in range(n):
        if source in seen:
            continue
        queue = [source]
        seen.add(source)
        for u in queue:
            for v in adj[u]:
                if v not in seen:
                    queue.append(v)
                    seen.add(v)
        big = max(big, len(queue))
    return big


def parse(trace):
    n = int(re.search(r'N=C=(\d+)', trace)[1])
    if not 9 <= n <= 144 or trace.count('result,0,') != 1 or '\nresult,1,' in trace:
        raise ValueError('Use one classroom history.')
    active = {int(e): (int(a), int(b)) for e, a, b in
              re.findall(r'edge\[(\d+)\].*? -> (\d+)--(\d+)', trace)}
    g, ends = [largest(n, active)], [0]
    for request in re.findall(r'edges=\[([\d, ]+)\]', trace):
        for edge in request.split(','):
            del active[int(edge)]
            g.append(largest(n, active))
        ends.append(len(g)-1)
    if active or len(g) != 2*n+1:
        raise ValueError('Incomplete trace.')
    k = max(range(1, len(g)), key=lambda i: g[i-1]-g[i])
    j = max(range(1, len(ends)), key=lambda i: g[ends[i-1]]-g[ends[i]])
    row = next(s for s in trace.splitlines() if s.startswith('result,')).split(',')
    if k != int(row[2]) or abs((g[k-1]-g[k])/n - float(row[8])) > 1e-8 or abs(
            (g[ends[j-1]]-g[ends[j]])/n - float(row[9])) > 1e-8:
        raise ValueError('Java and Python do not agree.')
    return n, g, ends, k, j


def draw(n, g, ends, k, j):
    m = 2*n
    def x(i): return 68 + 670*i/m
    def y(i): return 326 - 244*g[i]/n
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 390" width="780" height="390">',
             '<rect width="780" height="390" fill="white"/>',
             '<g font-family="Arial, sans-serif" font-size="15" fill="#12344b">',
             f'<text x="24" y="28" font-size="19" font-weight="bold">P(k)    /    N = {n}    /    {m} edges</text>',
             '<text x="24" y="55" fill="#007c78">Line: after each edge</text>',
             '<text x="235" y="55" fill="#19365b">Dots: request boundaries</text>',
             f'<text x="503" y="55" fill="#ad4008">Largest edge drop at k = {k}</text>',
             f'<rect x="{x(ends[j-1])}" y="82" width="{x(ends[j])-x(ends[j-1])}" height="244" fill="#fff1dd"/>']
    for i in range(5):
        ypos = 326-61*i
        parts += [f'<path d="M68 {ypos}H738" stroke="#cfdee3"/>',
                  f'<text x="56" y="{ypos+5}" text-anchor="end">{i/4:g}</text>']
    for i in sorted({round(m*r/8) for r in range(9)}):
        parts.append(f'<text x="{x(i)}" y="348" text-anchor="middle">{i}</text>')
    for i in range(1,m+1):
        parts.append(f'<path d="M{x(i-1)} {y(i-1)} H{x(i)} V{y(i)}" fill="none" stroke="#007c78" stroke-width="2.5"/>')
    parts.append(f'<path d="M{x(k)} {y(k-1)} V{y(k)}" stroke="#c64e12" stroke-width="5"/>')
    for i in ends:
        parts.append(f'<circle cx="{x(i)}" cy="{y(i)}" r="4" fill="#19365b" stroke="white"/>')
    parts.append('<text x="402" y="378" text-anchor="middle">Removed edges k</text></g></svg>')
    return '\n'.join(parts)


if __name__ == '__main__':
    if len(sys.argv) != 1:
        sys.exit('Pipe the output of learn.py with --runs 1 into this script.')
    data = parse(sys.stdin.read(1_000_000))
    with Path('demo.svg').open('x', encoding='utf8') as out:
        out.write(draw(*data))
    print('Verified both jumps. Open demo.svg in a browser.')
