#!/usr/bin/env python3
"""Daily Gem refresh for the TA dashboard (index.html `const DATA = {...}` line).

Usage: python3 -I merge.py PULLS_DIR INDEX_HTML REFRESH_NUM "Mon D" YYYY-MM-DD

Reads the transcribed Gem pulls in PULLS_DIR (formats in QUERIES.md), rebuilds only the
Gem-driven fields of DATA, and rewrites the single DATA line in INDEX_HTML. Every other
field (Workday-sourced fields, aging, category tables, hired_cohort_90d, etc.) is kept.
"""
import json, re, sys, datetime
from collections import OrderedDict, defaultdict

PULLS, INDEX, REFNUM, REFLABEL, TODAY = sys.argv[1:6]
UNTRACKED = {'Brock Barney', 'Ashley Archibald', 'Seth Davis'}
IGN = {'(total)', '(none)', '(no primary recruiter)'}
CODE = {'H': 'Hired', 'IV': 'Interview', 'R1': 'Round 1 PDX', 'R2': 'Round 2 PDX',
        'R3': 'Round 3 PDX', 'SUB': 'Submitted', 'OFF': 'Offer'}
SNAP_ORDER = ['Hired', 'Interview', 'Recruiter Screen', 'Round 1 PDX', 'Round 2 PDX',
              'Round 3 PDX', 'Submitted', 'Offer']


def lines(name):
    with open(f'{PULLS}/{name}', encoding='utf-8') as f:
        return [l.rstrip('\n') for l in f if l.strip() and not l.startswith('#')]


def kv(body):
    out = OrderedDict()
    for part in body.split(','):
        k, v = part.rsplit(':', 1)
        out[k] = None if v == 'None' else (float(v) if '.' in v else int(v))
    return out


def stage_file(name):
    """Either 'ST|name:v,...|total' lines or 'ST|name|v' lines -> {ST: {name: v}}"""
    out = defaultdict(OrderedDict)
    for l in lines(name):
        parts = l.split('|')
        if len(parts) == 3 and ':' in parts[1]:
            out[parts[0]].update(kv(parts[1]))
            out[parts[0]]['(total)'] = int(parts[2])
        else:
            out[parts[0]][parts[1]] = int(parts[2])
    return out


def org_file(name):
    return {a: int(b) for a, b in (l.split() for l in lines(name))}


# ---------- load pulls ----------
meta_fresh = lines('meta.txt')[0].split()[1]
org = {w: org_file(f'org{w}.txt') for w in ('7', '30', '90')}
hire7 = stage_file('hire7.txt')
rec30 = stage_file('rec30.txt')
rec90 = stage_file('rec90.txt')
rnd = {'30': stage_file('rnd30.txt'), '90': stage_file('rnd90.txt')}
tis = {'30': kv(lines('tis30.txt')[0]), '90': kv(lines('tis90.txt')[0])}
otis = {}
for l in lines('otis.txt'):
    w, body = l.split('|')
    otis[w] = kv(body)
evg = [l.split('|') for l in lines('evergreen.txt')]
prof = [l.split('|') for l in lines('profile.txt')]
# cc.txt lines are CostCenter|HiringManager|Recruiter|Profile|n (older 4 field form has no Profile)
cc = []
for _l in lines('cc.txt'):
    _f = _l.split('|')
    if len(_f) == 4:
        _f = _f[:3] + [''] + _f[3:]
    cc.append(_f)
close = {k: [l.rsplit('|', 4) for l in lines(f'close_{k}.txt')] for k in ('r2', 'r3', 'off')}  # rsplit: job titles can contain a pipe
new7 = kv(lines('new7.txt')[0])
status_open = int(re.search(r'Open (\d+)', lines('status.txt')[0]).group(1))
src = {w: stage_file(f'src{w}.txt') for w in ('7', '30', '90')}
rej = defaultdict(dict)
for l in lines('rej.txt'):
    w, st, body = l.split('|')
    rej[w][st] = kv(body)
ip_org = kv(lines('ip_org.txt')[0])
ip_act = kv(lines('ip_act.txt')[0])
ip_rec = {}
for l in lines('ip_rec.txt'):
    r, body = l.split('|')
    ip_rec[r] = kv(body)

# ---------- load DATA ----------
html = open(INDEX, encoding='utf-8').read()
hl = html.split('\n')
idx = [i for i, l in enumerate(hl) if l.startswith('const DATA = ')]
assert len(idx) == 1, 'expected exactly one DATA line'
raw = hl[idx[0]][len('const DATA = '):].rstrip()
semi = raw.endswith(';')
D = json.loads(raw.rstrip(';'), object_pairs_hook=OrderedDict)
REC = D['recruiters']
T = list(REC.keys())
new_names = sorted({r for r, _, _ in evg} - set(T) - UNTRACKED)


def snap(d):
    m = OrderedDict()
    tmp = defaultdict(int)
    for k, v in d.items():
        if k == 'HMR':
            continue
        name = 'Recruiter Screen' if k in ('RS', 'RSP') else CODE[k]
        tmp[name] += v
    for s in SNAP_ORDER:
        if tmp.get(s, 0) > 0:
            m[s] = tmp[s]
    return m


def jobname(j):
    return re.sub(r'\s*\[JR-\d+\]\s*$', '', j)


# ---------- per-recruiter ----------
open_by, evg_by = defaultdict(int), defaultdict(int)
for r, e, n in evg:
    open_by[r] += int(n)
    if e == 'Yes':
        evg_by[r] += int(n)
profiles_by = defaultdict(list)
for r, p, n in prof:
    profiles_by[r].append((p, int(n)))
hms_by = defaultdict(set)
for c, h, r, p, n in cc:
    hms_by[r].add(h)
closing_jobs = OrderedDict()  # JR key -> (title, rec, cc, hm, profile)
for k in ('r2', 'r3', 'off'):
    for j, r, c, h, p in close[k]:
        closing_jobs.setdefault(j, (j, r, c, h, p))
offer_by = defaultdict(set)
for j, r, c, h, p in close['off']:
    offer_by[r].add(j)
closing_by = defaultdict(set)
for j, (_, r, c, h, p) in closing_jobs.items():
    closing_by[r].add(j)

for r in T:
    o = REC[r]
    g = lambda dd, st: dd.get(st, {}).get(r, 0) or 0
    screens = g(rec30, 'RS') + g(rec30, 'RSP')
    h30 = g(rec30, 'H')
    o['open_reqs'] = float(open_by.get(r, 0))
    o['active_candidates'] = float(ip_act.get(r, 0))
    o['screens_30d'] = float(screens)
    o['screen_to_hire_30d'] = round(h30 / screens * 100, 1) if screens else None
    o['evergreen_reqs'] = evg_by.get(r, 0)
    o['reqs_at_offer'] = len(offer_by.get(r, ()))
    o['hires_7d'] = g(hire7, 'H')
    o['hires_30d'] = h30
    o['hires_90d'] = g(rec90, 'H')
    o['unique_profiles'] = len(profiles_by.get(r, ()))
    o['hm_count'] = len(hms_by.get(r, ()))
    o['closing_soon'] = len(closing_by.get(r, ()))
    o['new_7d'] = int(new7.get(r, 0))
    o['days_in_submitted_90d'] = tis['90'].get(r)
    o['days_in_submitted_30d'] = tis['30'].get(r)
    o['active_by_stage'] = snap(ip_rec.get(r, {}))
    o['submitted_30d'] = g(rec30, 'SUB')
    o['submitted_90d'] = g(rec90, 'SUB')
    o['offers_30d'] = g(rec30, 'OFF')
    o['candidates_past_submitted'] = sum(v for k, v in o['active_by_stage'].items() if k != 'Submitted')

# ---------- live ----------
L = D['live']
tracked_open = int(sum(REC[r]['open_reqs'] for r in T))
tracked_evg = sum(REC[r]['evergreen_reqs'] for r in T)
L['open_reqs_total'] = status_open
L['open_reqs_org_total'] = status_open
L['open_reqs_shown'] = tracked_open
L['recruiters_shown'] = sum(1 for r in T if REC[r]['open_reqs'] > 0)
L['active_by_stage'] = snap(ip_org)
L['closing_soon_total'] = len(closing_jobs)
L['new_7d_total'] = int(sum(v for k, v in new7.items() if k != '(total)'))
L['new_7d_recruiter_count'] = sum(1 for r in T if REC[r]['new_7d'] > 0)
uniq = {p for r in T for p, _ in profiles_by.get(r, ())}
L['unique_reqs'] = len(uniq)
L['repeat_postings'] = (tracked_open - tracked_evg) - len(uniq)

cl_cell = defaultdict(set)  # keyed by (cc, hm, rec, profile)
for j, (_, r, c, h, p) in closing_jobs.items():
    cl_cell[(c, h, r, p)].add(j)
L['cost_center_rows'] = [[c, h, r, int(n), len(cl_cell.get((c, h, r, p), ())), p] for c, h, r, p, n in cc]
L['cost_center_total'] = sum(int(n) for _, _, _, _, n in cc)
L['cost_center_tracked_total'] = sum(int(n) for _, _, r, _, n in cc if r in T)

agg = OrderedDict()
for j, (title, r, c, h, p) in closing_jobs.items():
    key = (jobname(title), r, p)
    agg[key] = agg.get(key, 0) + 1
rows = [{'job_name': k[0], 'recruiter': k[1], 'profile': k[2], 'reqs': v} for k, v in agg.items()]
rows.sort(key=lambda x: -x['reqs'])  # stable
L['closing_soon_worklist']['rows'] = rows

byprof = defaultdict(list)
for r, p, n in prof:
    byprof[p].append({'recruiter': r, 'open_reqs': int(n)})
for p in byprof:
    byprof[p].sort(key=lambda x: (-x['open_reqs'], x['recruiter']))
plist = sorted(byprof, key=lambda s: (s.lower(), s))
L['job_profile_recruiters']['lookup'] = [[p, byprof[p]] for p in plist]
L['open_reqs_by_job_profile_recruiter']['rows'] = [
    {'profile': p, 'recruiter': x['recruiter'], 'open_reqs': x['open_reqs']} for p in plist for x in byprof[p]]

# ---------- trailing ----------
TR = D['trailing']


def r4(a, b):
    return round(a / b, 4) if b else None


for w in ('7', '30', '90'):
    o = org[w]
    t = TR[f'd{w}']
    rs = o['RS'] + o['RSP']
    t['stage_entries'] = OrderedDict([
        ('Submitted', o['SUB']), ('Recruiter Screen', rs), ('Interview', o['IV']),
        ('Round 1 PDX', o['R1']), ('Round 2 PDX', o['R2']), ('Round 3 PDX', o['R3']),
        ('Offer', o['OFF']), ('Hired', o['H'])])
    t['passthrough'] = OrderedDict([
        ('screen_to_interview', r4(o['IV'], rs)), ('interview_to_r1', None),
        ('r1_to_r2', r4(o['R2'], o['R1'])), ('r2_to_r3', r4(o['R3'], o['R2'])),
        ('r3_to_offer', None), ('offer_to_hire', None if w == '7' else r4(o['H'], o['OFF']))])
    if w != '7':
        t['screen_to_hire'] = round(o['H'] / rs, 3) if rs else None
    ot = otis[w]
    rs_tis = None
    if rs and ot.get('RS') is not None and ot.get('RSP') is not None:
        rs_tis = round((ot['RS'] * o['RS'] + ot['RSP'] * o['RSP']) / rs, 1)
    t['days_in_stage'] = OrderedDict([
        ('Submitted', ot.get('SUB')), ('Recruiter Screen', rs_tis), ('Interview', ot.get('IV')),
        ('Round 1 PDX', ot.get('R1')), ('Round 2 PDX', ot.get('R2')), ('Round 3 PDX', ot.get('R3')),
        ('Offer', ot.get('OFF'))])
    for k, v in list(t['days_in_stage'].items()):
        if isinstance(v, int):
            t['days_in_stage'][k] = float(v)

    def merged(stages):
        m = defaultdict(int)
        for st in stages:
            for k, v in src[w].get(st, {}).items():
                if k == '(total)':
                    continue
                m['Referral' if k == 'Employee Referral' else k] += v
        return m

    def ordered(prev, m):
        out = OrderedDict((k, m[k]) for k in prev if m.get(k))
        for k, v in m.items():
            if v and k not in out:
                out[k] = v
        return out

    TR[f'sources_{w}d'] = ordered(TR[f'sources_{w}d'], merged(('RS', 'RSP')))
    TR[f'hires_by_source_{w}d'] = ordered(TR[f'hires_by_source_{w}d'], merged(('H',)))
    dis = defaultdict(int)
    for st in ('RS', 'RSP'):
        for k, v in rej[w][st].items():
            dis[k] += v
    TR[f'dispositions_{w}d'] = OrderedDict((k, dis.get(k, 0)) for k in TR[f'dispositions_{w}d'])

# Paradox usage
PS, PR = TR['paradox_screen_usage'], TR['paradox_round_usage']
for w, rec in (('30', rec30), ('90', rec90)):
    names = [n for n in list(rec.get('RS', {})) + list(rec.get('RSP', {})) if n not in IGN]
    rows = []
    for n in dict.fromkeys(names):
        m, p = rec.get('RS', {}).get(n, 0), rec.get('RSP', {}).get(n, 0)
        if m + p:
            rows.append({'recruiter': n, 'manual': m, 'pdx': p, 'total': m + p,
                         'pct_via_paradox': round(p / (m + p) * 100, 1)})
    rows.sort(key=lambda x: (-x['pct_via_paradox'], -x['total'], x['recruiter']))
    om, op = rec['RS']['(total)'], rec['RSP']['(total)']
    PS['windows'][f'{w}d'] = OrderedDict([('org_manual', om), ('org_pdx', op), ('by_recruiter', rows)])
    PS['adoption_rate'][f'screen_{w}d'] = round(op / (om + op) * 100, 1)
    rd = rnd[w]
    names = [n for st in ('IV', 'R1', 'R2', 'R3') for n in rd.get(st, {}) if n not in IGN]
    rows = []
    for n in dict.fromkeys(names):
        m = rd.get('IV', {}).get(n, 0)
        p = sum(rd.get(st, {}).get(n, 0) for st in ('R1', 'R2', 'R3'))
        if m + p:
            rows.append({'recruiter': n, 'interview_manual': m, 'pdx_rounds': p, 'total': m + p,
                         'pct_via_paradox': round(p / (m + p) * 100, 1)})
    rows.sort(key=lambda x: (-x['pct_via_paradox'], -x['total'], x['recruiter']))
    PR['windows'][f'{w}d']['by_recruiter'] = rows
    tm = rd['IV']['(total)']
    tp = sum(rd[st]['(total)'] for st in ('R1', 'R2', 'R3'))
    PR['adoption_rate'][f'round_{w}d'] = round(tp / (tm + tp) * 100, 1)

# KPI history
in_play = sum(v for k, v in L['active_by_stage'].items() if k != 'Submitted')
entry = OrderedDict([
    ('date', TODAY), ('open_reqs', tracked_open), ('in_play', in_play),
    ('screen_to_hire_30d', TR['d30']['screen_to_hire']), ('hires_30d', org['30']['H']),
    ('closing_soon_total', L['closing_soon_total']),
    ('pdx_adoption_screen_30d', PS['adoption_rate']['screen_30d']),
    ('pdx_adoption_screen_90d', PS['adoption_rate']['screen_90d']),
    ('pdx_adoption_round_30d', PR['adoption_rate']['round_30d']),
    ('pdx_adoption_round_90d', PR['adoption_rate']['round_90d'])])
TR['kpi_history'] = [e for e in TR['kpi_history'] if e.get('date') != TODAY] + [entry]

# ---------- meta ----------
M = D['meta']
prev_v = int(M['schema_version'])
fresh = datetime.datetime.fromisoformat(meta_fresh).astimezone(datetime.timezone.utc)
M['generated'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
M['data_as_of'] = fresh.strftime('%Y-%m-%dT%H:%M:%SZ')
M['schema_version'] = str(prev_v + 1)
_add = (
    f" v{prev_v + 1} (refresh #{REFNUM}, {REFLABEL}): per-recruiter fields, trailing windows, sources, "
    "dispositions, Paradox usage and in-play candidates (current open-job stage occupancy, active plus hired) "
    "rebuilt from Gem. Open reqs by cost center, hiring manager and recruiter (live.cost_center_rows) and the "
    "closing soon worklist are refreshed from the same pull. Aging, avg time open, category tables, the aging "
    "worklist and Workday-sourced fields were NOT refreshed this cycle.")
assert '\u2014' not in _add
M['schema_note'] += _add

# ---------- checks ----------
s = json.dumps(D, separators=(',', ':'), ensure_ascii=False)
assert 'NaN' not in s and 'Infinity' not in s
assert L['cost_center_total'] == status_open, (L['cost_center_total'], status_open)
assert sum(r[4] for r in L['cost_center_rows']) == L['closing_soon_total']
assert sum(x['reqs'] for x in L['closing_soon_worklist']['rows']) == L['closing_soon_total']
assert sum(x['open_reqs'] for x in L['open_reqs_by_job_profile_recruiter']['rows']) == status_open
assert sum(open_by.values()) == status_open
for w in ('7', '30', '90'):
    assert sum(TR[f'dispositions_{w}d'].values()) == TR[f'd{w}']['stage_entries']['Recruiter Screen']
    assert sum(TR[f'sources_{w}d'].values()) == TR[f'd{w}']['stage_entries']['Recruiter Screen']
    assert sum(TR[f'hires_by_source_{w}d'].values()) == TR[f'd{w}']['stage_entries']['Hired']

hl[idx[0]] = 'const DATA = ' + s + (';' if semi else '')
open(INDEX, 'w', encoding='utf-8').write('\n'.join(hl))
print(json.dumps({'schema_version': M['schema_version'], 'open_org': status_open, 'open_tracked': tracked_open,
                  'closing': L['closing_soon_total'], 'new_7d': L['new_7d_total'], 'in_play': in_play,
                  'hires_30d': org['30']['H'], 'unique': len(uniq), 'repeat': L['repeat_postings'],
                  'new_untracked_recruiters_with_reqs': new_names}))
