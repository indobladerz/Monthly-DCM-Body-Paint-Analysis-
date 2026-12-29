#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert the text returned by the Google Drive connector (read_file_content) for a monthly
'LAPORAN NERACA & RUGILABA PT DCM BODYPAINT' PDF into the data/raw/<yyyy-mm>.txt layout parse_dcm.py expects.

Usage:  python3 normalize_drive_text.py INPUT.txt [-o data/raw/2026-10.txt]
INPUT may be the plain text or the connector's JSON ({"fileContent": "...", "title": ...}).
Without -o the month is read from the 'Period <Bulan> <yyyy> to ...' line and the file is written to data/raw/<yyyy-mm>.txt.

What it does (all observed in the connector output):
  * drops blank lines;
  * splits and drops the 'ACCURATE Accounting System Report' page footer, also when glued to the previous word;
  * drops the statement header block ('PT ... (Multi Periode)' + 'Period ...') when it repeats after a page break
    (the 'Description <month> ...' line carries data and is kept; parse_dcm.py strips it).
It never changes a number. It refuses to write if the period is not a single month or the two statements are missing.
"""
import re, sys, os, json

FOOTER = 'ACCURATE Accounting System Report'
# Indonesian month names as ACCURATE and the accounting team write them. Both the standard (EYD) spelling and the
# older spelling still in everyday use are accepted: Nopember/November, Pebruari/Februari, plus common abbreviations.
MONTH_ALIASES = {
    1: ('januari', 'jan'), 2: ('februari', 'pebruari', 'feb', 'peb'), 3: ('maret', 'mar', 'mrt'), 4: ('april', 'apr'),
    5: ('mei',), 6: ('juni', 'jun'), 7: ('juli', 'jul'), 8: ('agustus', 'agt', 'ags', 'agts', 'agu'),
    9: ('september', 'sept', 'sep'), 10: ('oktober', 'okt'), 11: ('november', 'nopember', 'nov', 'nop'), 12: ('desember', 'des'),
}
MONTH_NUM = {alias: n for n, aliases in MONTH_ALIASES.items() for alias in aliases}
MONTHS = [MONTH_ALIASES[n][0] for n in range(1, 13)]   # canonical names, index 0 = January (kept for callers)
PT = re.compile(r'^PT DUTA CENDANA MOBILINDO BODY PAINT (Neraca|Laba/Rugi) \(Multi Periode\)$')
PERIOD = re.compile(r'^Period ([A-Za-z]+) (\d{4}) to ([A-Za-z]+) (\d{4})$')

def load(path):
    raw = open(path, encoding='utf-8').read()
    s = raw.lstrip()
    if s.startswith('{'):
        try:
            return json.loads(s)['fileContent']
        except (ValueError, KeyError):
            pass
    return raw

def normalize(text):
    text = text.replace('\r\n', '\n').replace(FOOTER, '\n' + FOOTER + '\n')
    out, seen_pt, skip_period = [], set(), False
    for line in (l.strip() for l in text.split('\n')):
        if not line or line == FOOTER:
            continue
        m = PT.match(line)
        if m:
            if m.group(1) in seen_pt:       # repeated page header
                skip_period = True
                continue
            seen_pt.add(m.group(1))
        elif skip_period and PERIOD.match(line):
            skip_period = False
            continue
        else:
            skip_period = False
        out.append(line)
    return '\n'.join(out) + '\n', seen_pt

def period_key(text):
    for line in text.split('\n'):
        m = PERIOD.match(line)
        if m:
            a, ya, b, yb = m.group(1).lower(), m.group(2), m.group(3).lower(), m.group(4)
            if a not in MONTH_NUM or b not in MONTH_NUM:
                raise SystemExit(f'unknown month name in period line: {line!r} (known: {sorted(MONTH_NUM)})')
            if (MONTH_NUM[a], ya) != (MONTH_NUM[b], yb):
                raise SystemExit(f'not a single-month statement: {line!r}')
            return f'{ya}-{MONTH_NUM[a]:02d}'
    raise SystemExit('no "Period <month> <yyyy> to <month> <yyyy>" line found')

def main(argv):
    if not argv or argv[0].startswith('-'):
        sys.exit(__doc__)
    src, out = argv[0], None
    if '-o' in argv:
        out = argv[argv.index('-o') + 1]
    text, seen = normalize(load(src))
    if seen != {'Neraca', 'Laba/Rugi'}:
        raise SystemExit(f'expected both a Neraca and a Laba/Rugi statement, found {sorted(seen)}')
    key = period_key(text)
    out = out or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'raw', f'{key}.txt')
    open(out, 'w', encoding='utf-8').write(text)
    print(f'{key}: wrote {out} ({len(text)} chars)')

if __name__ == '__main__':
    main(sys.argv[1:])
