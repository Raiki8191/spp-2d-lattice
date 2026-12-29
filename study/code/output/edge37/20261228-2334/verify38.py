"""Read-only release checks. The caller must separately witness manager termination."""
from common import *

H = Path('output/edge38/20261229-0226')
LS = (512, 64, 128, 256, 1024)
US = (0, 100, 200, 300, 400, 500, 600, 700, 1000, 10000)
P_LEVELS = (99, 95, 90, 85, 80, 75, 70, 65, 60, 55, 50)
P_SITES = {'P'+str(p) for p in P_LEVELS}
REMOVED = (0, 5, 10, 20, 30, 40, 50, *range(100, 701, 50))
RELATIVE = (25, 50, 75, 90, 95, 100, 105, 110)
SITES = P_SITES | {'init', 'jump'} | {'p'+str(p) for p in REMOVED} | {'t'+str(t) for t in RELATIVE}


def _archive(path, required=()):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        assert names and len(names) == len(z.infolist()), path
        for item in required:
            key = item.relative_to(H).as_posix()
            assert key in names and z.getinfo(key).file_size == item.stat().st_size > 0, key
        bad = z.testzip()
        assert bad is None, (path, bad)
    return dict(files=len(names), sha256=sha(path))


def recovery36():
    # The old run.err is deliberately preserved. Only the verified repair supersedes it.
    s, c = js(V/'status.json'), js(V/'complete.json')
    root = V/'recovery01'
    assert s['stage'] == 'complete' and s['completed'] == c['added'] == 700 and s['remaining'] == 0
    assert s['total'] == c['total'] == 56770 and s['recovery'] == c['recovery'] == root.name
    assert s['errArchive'] == sha(V/'run.err') and c['verified'] == sha(root/'verified.json')
    for job in ('verify', 'publish'):
        assert js(root/(job+'.json'))['exit'] == 0, job
    check36 = js(root/'verified.json')
    assert (check36['graphs'], check36['added'], check36['total']) == (70, 700, 56770)
    for name, value in check36['files'].items():
        assert sha(V/'final'/name) == value, name
    production = js(V/'production.json')
    assert len(production) == len({x['graph'] for x in production.values()}) == 70
    for name, job in production.items():
        assert sha(V/'raw'/(name+'.zip')) == job['sha256'], name
    assert (V/'final/REPORT.md').stat().st_size > 0
    assert _archive(V/'final/Figures22.zip')['files'] == 22
    _archive(V/'final/Results.zip')
    return c


def _child(folder, job, size):
    checkpoint = folder/f'{job}.py-{size}.json'
    record = js(checkpoint)
    log = Path(record['log'])
    assert record['exit'] == 0 and log.parent.resolve() == (H/'recovery01').resolve(), checkpoint
    assert log.name.startswith(f'{job}.py-{size}-') and js(Path(str(log)+'.json')) == record, checkpoint
    assert all(Path(str(log)+suffix).is_file() for suffix in ('.out', '.err')), log


def _workers():
    ok = set()
    for path in (H/'recovery01').glob('java-*.exit.json'):
        end = js(path)
        start = js(path.with_name(path.name.removesuffix('.exit.json')+'.json'))
        if end['exit'] == 0 and start['pid'] == end['pid']:
            ok.add((start['L'], start['pid']))
    return ok


def _run(path, block, old, p0, workers):
    with gzip.open(path, 'rt', encoding='utf8') as f:
        d = json.load(f)  # full gzip read also verifies its CRC
    l, u = int(block['L']), int(block['u'])
    run = old['run']
    n = l*l
    assert d['origin'] == 'production' and d['run'] == run and d['id'] == block['id'], path
    assert d['old'] == old and (l, d['worker']) in workers, path
    assert (d['L'], d['u'], d['q'], d['N'], d['C']) == (l, u, u/10000, n, n), path
    k, states, loc, cross = d['best'], d['states'], d['loc'], d['cross']
    assert k == int(old['k']) and loc['jump'] == k-1 and loc['init'] == 0, run
    assert states[str(k-1)]['P'] == float(old['Pm']), run
    assert set(cross) == P_SITES and set(loc) | P_SITES == SITES, run
    for p in REMOVED:
        assert loc['p'+str(p)] == int(p*2*n/1000+.5), run
    for t in RELATIVE:
        assert loc['t'+str(t)] == int(p0*2*n*t/100+.5), run
    for site, info in cross.items():
        target = int(site[1:])/100
        if info['stage'] == 'initial_below':
            assert site not in loc and states['0']['P'] < target, run
            continue
        a, b = info['left'], info['right']
        assert b == a+1 and states[str(a)]['P'] >= target > states[str(b)]['P'], run
        assert loc[site] == (a if info['leftError'] <= -info['rightError'] else b), run
        assert info['stage'] == ('jump' if b == k else 'before' if b < k else 'after'), run
    assert all(str(i) in states for i in loc.values()), run
    for key, state in states.items():
        g, cap, sh = state['G'], state['K'], state['shell']
        assert int(key) == state['k'] and 0 < g <= n and state['P'] == g/n, run
        assert cap == min(g, 64) == sh[0] and sum(sh) == g*cap, run
        assert len(sh) == len(state['A']) == len(state['V']) == len(state['D']), run
        assert state['V'][-1] == g and max(state['D']) == state['Dmax'], run
    return loc


def _size(f, l, blocks, p0, workers):
    stats = f[10]
    done = js(stats/f'done{l}.json')
    assert done['L'] == l and done['count'] == js(stats/f'measured{l}.json')['count'] == 1000, l
    for job in ('analyse38', 'fig38'):
        _child(stats, job, l)
    sites = {}
    expected = collections.Counter()
    audit = list(rows(stats/f'audit{l}.csv'))
    by_run = {x['run']: x for x in audit}
    assert len(by_run) == len(audit) == 1000, l
    for block in blocks:
        u = int(block['u'])
        src = Path(block['path'])
        assert sha(src) == block['hash'], src
        with zipfile.ZipFile(src) as z:
            old = list(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
        assert len(old) == 10, src
        for i, row in enumerate(old):
            run = block['id']+'_'+str(i)
            assert row['run'] == run and row['graph_seed'] == block['seed'], run
            item = by_run.pop(run)
            assert int(item['L']) == l and float(item['q']) == u/10000 and item['best'] == row['k'], run
            loc = _run(f[3]/(run+'.json.gz'), block, row, p0, workers)
            sites[run] = loc
            expected.update((u, site) for site in loc)
    assert not by_run and len(sites) == 1000, l
    seen = set()
    for row in rows(stats/f'locations{l}.csv'):
        run, site = row['run'], row['site']
        assert site in SITES and (run, site) not in seen, (run, site)
        seen.add((run, site))
        if site in sites[run]:
            assert int(float(row['k'])) == sites[run][site], (run, site)
        else:
            assert row['stage'] == 'initial_below' and site in P_SITES, (run, site)
    assert len(seen) == 41000, l
    need = {(u, site) for u in US for site in SITES}
    for row in rows(stats/f'summary{l}.csv'):
        key = (round(float(row['q'])*10000), row['site'])
        need.remove(key)
        assert int(row['L']) == l and int(row['n']) == expected[key], (l, key)
        if expected[key]:
            assert all(math.isfinite(float(row[k])) for k in ('ell', 'G', 'Dmax')), (l, key)
    assert not need, l
    assert sum(1 for _ in rows(stats/f'sensitivity{l}.csv')) == 990, l
    assert sum(1 for _ in rows(stats/f'anchors{l}.csv')) == 10, l
    assert sum(1 for _ in rows(f[9]/f'V0_{l}.csv')) == 410, l
    for u in (*US, 450, 525, 550, 575, 650):
        with gzip.open(stats/f'curves{l}_{u}.csv.gz', 'rb') as curve:
            assert curve.readline() and curve.readline(), (l, u)
            while curve.read(1024*1024):
                pass
        if u in US:
            _archive(stats/f'draws{l}_{u}.npz')
    for folder, count in ((5, 29), (6, 7), (7, 5)):
        images = list((f[folder]/f'L{l}').rglob('*.png'))
        assert len(images) >= count and all(p.stat().st_size for p in images), (folder, l)
    return collections.Counter(round(float(r['q'])*100) for r in audit)


def verify(progress=None):
    """After the manager exits, independently check the release without changing either campaign."""
    say = progress or (lambda _: None)
    status = js(H/'status.json')
    assert status['stage'] == 'complete' and status['completed'] == status['total'] == 5000, status
    assert js(H/'complete.json')['n'] == 5000 and js(H/'managerExit.json')['exit'] == 0
    assert json.loads((H/'events.jsonl').read_bytes().splitlines()[-1]) == status
    f = {i: next(H.glob(f'{i:02}_*')) for i in range(1, 12)}
    for path, digest in js(H/'seal-recovery01.json').items():
        assert sha(Path(path)) == digest, path
    say('edge36 recovery')
    recovery = recovery36()
    _child(f[10], 'release38', 512)
    _child(f[10], 'final38', 0)
    plan = list(rows(f[2]/'plan.csv'))
    assert len(plan) == len({x['id'] for x in plan}) == 500
    assert collections.Counter((int(x['L']), int(x['u'])) for x in plan) == {
        (l, u): 10 for l in LS for u in US}
    assert len(list(f[3].glob('*.json.gz'))) == 5000
    workers = _workers()
    p0 = js(f[2]/'p0.json')
    counts, cells = {}, []
    for l in LS:
        say(f'edge38 L={l}')
        actual = _size(f, l, [x for x in plan if int(x['L']) == l], p0[str(l)]['p0'], workers)
        assert actual == {u//100: 100 for u in US}, (l, actual)
        cells.extend(dict(L=l, q100=q, n=n) for q, n in sorted(actual.items()))
        counts[str(l)] = sum(actual.values())
    assert len(list(f[8].glob('*.png'))) >= 50
    assert sum(1 for _ in rows(f[8]/'contrasts.csv')) == 450
    professor = [p for p in f[4].rglob('*') if p.is_file() and p.suffix in ('.png', '.csv', '.gz')]
    assert {'P_D_10_init_6.png','P_D_6_init_6.png','ell_A_0.png','Dmax_table.csv',
            'ell_table.csv','P50_counts.csv','p450.png','t100.png'} <= {p.name for p in professor}
    analysis = [f[10]/f'summary{l}.csv' for l in LS]
    numeric = [f[10]/'precision.csv', f[11]/'REPORT.md', *analysis]
    figures = [f[8]/'contrasts.csv', f[8]/'fits.csv', f[9]/'low_effect.csv']
    figures += [f[5]/f'L{l}/P_D_10_init_6.png' for l in LS]
    archives = {}
    for name, files in [('Professor_L512', professor), ('L512_Analysis', [*professor, analysis[0]]),
                        ('AllSizes', figures), ('Report', numeric), ('Analysis', [*numeric, *figures])]:
        say('edge38 '+name+'.zip')
        archives[name] = _archive(H/(name+'.zip'), files)
    # The caller supplies active_workers from the live process list. Never assume zero.
    unique = sum(counts.values())
    proof = dict(run=H.name, all_sizes_final=True, all_jobs_exited_ok=True,
                 production_only=True, plan_ids_equal=True, analysis_ok=True,
                 figures_ok=True, artifacts_ok=True, unique_histories=unique,
                 remaining=status['total']-unique, duplicates=0, errors=0,
                 counts=cells, final_zips=['AllSizes.zip','Report.zip','Analysis.zip'])
    return dict(edge38='complete', proof38=proof, recovery36=recovery,
                status38=status, sizes=counts, archives=archives,
                plan=sha(f[2]/'plan.csv'), verified=stamp())
