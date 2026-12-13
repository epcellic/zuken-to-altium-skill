"""Independent checks on the decoded board, done before anything reaches Altium."""
from .components import *
from shapely.strtree import STRtree


def run():
    res = {}
    res['pin_net_mismatch'] = sum('mism' in v for v in insts)
    if res['pin_net_mismatch']:
        raise ConvertError('%d pads disagree with their pin about the net: the net decoding is wrong' % res['pin_net_mismatch'])
    placed = {v['parent'] for v in insts if v['kind'] == 'pin'} | {f['pin'] for f in copfigs}
    lost = sorted({comps[pin[p]['comp']]['name'] for p in pin if p not in placed and pin[p]['comp'] in comps})
    if lost: warn('Pins with no copper found: '+', '.join(lost))
    par = {}
    def fnd(a):
        while par.setdefault(a, a) != a: par[a] = par[par[a]]; a = par[a]
        return a
    shorts = collections.Counter()
    for k in range(NL):
        S = [s for s in shapes if s[0] == k and not s[2].is_empty]
        if not S: continue
        pr = STRtree([s[2] for s in S]).query([s[2] for s in S], predicate='intersects')
        for a, c in pr.T:
            if a >= c: continue
            A, B = S[a], S[c]
            if A[1] == B[1]: par[fnd(A[4])] = fnd(B[4])
            elif A[1] is not None and B[1] is not None and A[2].intersection(B[2]).area > 1e6:
                shorts[tuple(sorted((netname[A[1]], netname[B[1]])))] += 1
    isl = collections.defaultdict(lambda: collections.defaultdict(set))
    for v in insts:
        if v['kind'] == 'pin' and v['pinnet']:
            isl[v['pinnet']][fnd(v['id'])].add(comps[pin[v['parent']]['comp']]['name'] if pin[v['parent']]['comp'] in comps else '?')
    for f in copfigs:
        if f['net']: isl[f['net']][fnd(f['pin'] or f['id'])].add(comps[f['comp']]['name'])
    res['nets_with_pins'] = len(isl)
    res['open_nets'] = {netname[n]: [sorted(x)[:6] for x in sorted(g.values(), key=len)[:-1]] for n, g in isl.items() if len(g) > 1}
    res['touching_nets'] = {' + '.join(p): n for p, n in shorts.most_common()}
    nopaste = collections.Counter()
    glib = {c for L, c, pi, r, i in libs if L in ROLE['TOPPASTE']+ROLE['BOTTOMPASTE']}
    for v in insts:
        if v['kind'] == 'via' or PS(v['ps'])['hole']: continue
        cid = pin[v['parent']]['comp'] if v['kind'] == 'pin' else v['parent']
        have = {k for k, _ in PS(v['ps'])['ext']}
        for side, r in ((0, 'TOPPASTE'), (LAST, 'BOTTOMPASTE')):
            if side in v.get('pads', {}) and EXT.get(r) not in have and cid not in glib and cid in comps: nopaste[comps[cid]['name']] += 1
    res['pads_without_paste_in_source'] = dict(sorted(nopaste.items()))
    return res
