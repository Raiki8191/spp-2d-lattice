"""Run from the repository root. Generation exclusively creates a new directory."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path
from time import perf_counter

HEADER = 'edge_id,original_source,original_target,source,target,type'


def log(directory, message):
    with (directory / 'progress.log').open('a', encoding='utf8') as stream:
        print(datetime.now().astimezone().isoformat(), message, file=stream)


def save(directory, name, data):
    with (directory / name).open('x', encoding='utf8') as stream:
        json.dump(data, stream, indent=2)


def generate(size, directory):
    start = perf_counter()
    partial = directory / 'topology.csv.partial'
    with partial.open('x', encoding='ascii', newline='\n') as stream:
        print(HEADER, file=stream)
        for row in range(size):
            for col in range(size):
                v = row * size + col
                right = v + 1 if col + 1 < size else v - col
                down = v + size if row + 1 < size else col
                stream.write(f'{2*v},{v},{right},{v},{right},A\n')
                stream.write(f'{2*v+1},{v},{down},{v},{down},A\n')
            if (row + 1) % 256 == 0:
                log(directory, f'generated lattice rows {row+1}/{size}')
        stream.flush()
        os.fsync(stream.fileno())
    save(directory, 'generation.json', dict(L=size, seconds=perf_counter()-start))
    partial.rename(directory / 'topology.csv')


def check(location, expected, observed):
    if observed != expected:
        raise ValueError(f'{location}: expected {expected!r}, observed {observed!r}')


def verify(size, directory):
    start = perf_counter()
    generation = json.loads((directory / 'generation.json').read_text())
    check('L', generation['L'], size)
    n = size**2
    degrees = bytearray(n)
    digest = hashlib.sha256()
    wraps = [0, 0]
    count = 0
    path = directory / 'topology.csv'
    with path.open('rb') as stream:
        header = stream.readline()
        digest.update(header)
        check('line 1', HEADER.encode(), header.rstrip(b'\r\n'))
        for e, raw in enumerate(stream):
            digest.update(raw)
            v, direction = divmod(e, 2)
            row, col = divmod(v, size)
            r = (row + direction) % size
            c = (col + 1 - direction) % size
            w = r * size + c
            expected = f'{e},{v},{w},{v},{w},A'.encode()
            if v >= n:
                check(f'line {e+2}', 'EOF', raw)
            check(f'line {e+2}', expected, raw.rstrip(b'\r\n'))
            degrees[v] += 1
            degrees[w] += 1
            if w < v:
                wraps[direction] += 1
            count += 1
            if count % 1048576 == 0:
                log(directory, f'verified edges {count}/{2*n}')
    check(f'EOF line {count+2}, edge count', 2*n, count)
    for v, degree in enumerate(degrees):
        if degree != 4:
            check(f'degree of vertex {v}', 4, degree)
    check('horizontal/vertical wraps', [size, size], wraps)
    result = dict(L=size, N=n, E=count, q=0, boundary='periodic on both axes',
                  edge_ids='v=row*L+col; 2*v right, 2*v+1 down; fixed original_source',
                  bytes=path.stat().st_size, sha256=digest.hexdigest(),
                  generation_seconds=generation['seconds'], verification_seconds=perf_counter()-start,
                  wraps=wraps, vertices_of_degree_4=n, verification='PASS',
                  topology='Every vertex has its unique right and down edge. For L>=3 these edges are distinct and loop-free. Right/down steps reach every coordinate.')
    save(directory, 'verification.json', result)
    if size == 4:
        cmd = ['java','-cp',str(directory.parent / 'classes'),'Reference']
        reference = subprocess.check_output(cmd).splitlines()
        observed = path.read_bytes().splitlines()
        check('reference line count', len(reference), len(observed))
        for line, (a, b) in enumerate(zip(reference, observed), 1):
            check(f'Java reference line {line}', a, b)
        log(directory, 'Java reference seed=42 matches all 33 lines')
    (directory / 'COMPLETE').touch(exist_ok=False)
    log(directory, 'complete')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['generate', 'verify'])
    parser.add_argument('size', type=int)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    if args.size < 3:
        parser.error('L must be >= 3')
    if args.action == 'generate':
        args.directory.mkdir(parents=True, exist_ok=False)
    elif (args.directory / 'COMPLETE').exists():
        parser.error('directory already complete')
    log(args.directory, subprocess.list2cmdline([sys.executable, *sys.argv]))
    try:
        (generate if args.action == 'generate' else verify)(args.size, args.directory)
    except Exception:
        log(args.directory, 'INCOMPLETE\n' + traceback.format_exc())
        raise
