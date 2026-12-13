#!/usr/bin/env python3
"""Convert a Zuken board database (binary .pcb) to an Altium ASCII PcbDoc.

  python zuken2altium.py inspect board.pcb
  python zuken2altium.py convert board.pcb out.PcbDoc [--profile my.json] [--report report.json] [--overwrite]

Exit codes: 0 done, 1 usage, 2 the file holds something the decoder does not understand.
"""
import argparse, json, os, struct, sys, traceback
sys.dont_write_bytecode = True
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zk import config


def inspect():
    from zk import db
    print('objects %d, types %d, nets %d, components %d, pins %d, vias+pads %d' % (
        len(db.obj), sum(1 for v in db.by.values() if v), len(db.netname), len(db.by[0x2b0b]), len(db.by[0x2b0a]), len(db.by[0x2f13])))
    print('pin-name table: %d names' % len(db.PINNAMES))
    print('\ncopper layers (top to bottom):')
    for i, k in db.COP.items(): print('  %2d  %s' % (k, db.layers[i][1]))
    print('\nlayer roles from the profile:')
    for r, l in db.ROLE.items():
        need = r in config.PROFILE['required_layers']
        print('  %-14s %s' % (r, ', '.join('/'.join(x for x in db.layers[i][1:] if x) for i in l) or ('MISSING - required' if need else 'not found')))
    used = {}
    for t, l in db.by.items():
        if t and 0x2f10 <= t <= 0x2f2f or t == 0x2f0c:
            for i in l:
                w = db.words(i)
                if len(w) > 5 and w[5] in db.layers and w[5] not in db.COP: used[w[5]] = used.get(w[5], 0)+1
    roles = {i for l in db.ROLE.values() for i in l}
    print('\nother layers holding graphics (not converted unless added to the profile):')
    for i, n in sorted(used.items(), key=lambda z: -z[1]):
        if i not in roles: print('  %6d  %s' % (n, ' / '.join(x for x in db.layers[i][1:] if x) or '(unnamed)'))
    if any(not db.ROLE.get(r) for r in config.PROFILE['required_layers']): return 2
    return 0


def convert(report):
    try: import shapely
    except ImportError: print('ERROR: shapely is missing. Run: python -m pip install shapely'); return 1
    from zk import checks
    res = checks.run()
    from zk import altium
    res['written'] = altium.COUNTS
    res['pin_names'] = 'from file' if altium.PINNAMES else 'sequential'
    res['warnings'] = config.WARN
    if report: json.dump(res, open(report, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('wrote', config.OUT); print('counts', res['written'])
    print('nets %d, open in this check: %s' % (res['nets_with_pins'], json.dumps(res['open_nets'], ensure_ascii=False) or 'none'))
    print('different nets touching (net ties or real shorts):', len(res['touching_nets']), 'pairs')
    for p, n in res['touching_nets'].items(): print('   ', p, n)
    print('pads with no paste opening in the source:', res['pads_without_paste_in_source'])
    for m in config.WARN: print('WARNING', m)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['inspect', 'convert']); ap.add_argument('source'); ap.add_argument('out', nargs='?')
    ap.add_argument('--profile'); ap.add_argument('--report'); ap.add_argument('--overwrite', action='store_true')
    a = ap.parse_args()
    if a.command == 'convert' and not a.out: ap.error('convert needs an output file')
    if a.out and os.path.exists(a.out) and not a.overwrite:
        print('ERROR: %s exists; choose another name or add --overwrite' % a.out); return 1
    config.SRC, config.OUT = os.path.abspath(a.source), os.path.abspath(a.out) if a.out else None
    if a.profile: config.PROFILE = json.load(open(a.profile, encoding='utf-8'))
    try:
        return inspect() if a.command == 'inspect' else convert(a.report)
    except config.ConvertError as e:
        print('STOPPED:', e); return 2
    except (struct.error, IndexError, KeyError, AssertionError, UnicodeDecodeError):
        traceback.print_exc(); print('STOPPED: an object did not match the known layout; see references/zuken-format.md'); return 2


if __name__ == '__main__':
    sys.exit(main())
