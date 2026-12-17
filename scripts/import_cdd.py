"""Import one independently reviewed historical CDD workbook using only the standard library."""
import argparse
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from string import ascii_uppercase
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'scripts/edition.json').read_text(encoding='utf-8'))
SOURCE = 'https://open.canada.ca/data/en/dataset/1c3d15f9-9cfa-4010-8462-0d67e493d9b9'
LICENSE = 'https://open.canada.ca/en/open-government-licence-canada'
PROVINCES = set('AB BC MB NB NL NS NT NU ON PE QC SK YT'.split())
EVENTS = 'data/events.json'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(content):
    return sha256(content).hexdigest()


def read_sheet(content):
    # Decode only the reviewed, single-sheet edition. Do not parse arbitrary XLSX files.
    check(digest(content) == LOCK['sha256'], 'Workbook changed. Review the new source before importing.')
    with ZipFile(io.BytesIO(content)) as z:
        workbook = ET.fromstring(z.read('xl/workbook.xml'))
        sheets = workbook.findall('.//{*}sheet')
        check(len(sheets) == 1 and sheets[0].get('name') == 'CDD EXTRACT', 'Unexpected sheet')
        check(not workbook.find('{*}workbookPr').get('date1904'), 'Unexpected date system')
        strings = [''.join(t.text or '' for t in si.iterfind('.//{*}t'))
                   for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheet = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    columns = ascii_uppercase[:len(LOCK['headers'])]
    merges = {m.get('ref') for m in sheet.findall('.//{*}mergeCell')}
    check(merges == {f'{col}{i-1}:{col}{i}' for i in LOCK['continuations'] for col in columns},
          'Unreviewed merged cells')
    rows = []
    for n, row in enumerate(sheet.find('{*}sheetData'), 1):
        check(row.get('r') == str(n) and len(row) == len(columns), f'Missing cells in row {n}')
        values = []
        for col, cell in zip(columns, row):
            check(cell.get('r') == col + str(n) and cell.find('{*}f') is None, f'Unexpected cell {col}{n}')
            value = cell.findtext('{*}v')
            if cell.get('t') == 's':
                check(0 <= int(value) < len(strings), 'Bad string index')
                value = strings[int(value)]
            elif value is not None:
                check(cell.get('t', 'n') == 'n', 'Unknown cell type')
                value = int(value) if value.isdigit() else float(value)
            values.append(value)
        if n == 1:
            check(values == LOCK['headers'], 'Workbook schema changed')
        elif n in LOCK['continuations']:
            check(all(v is None for v in values), 'Unexpected values in merged continuation')
        else:
            rows.append(values)
    return rows


def number(value, *, money=False):
    if value == 'NULL':
        return None
    check((type(value) is int or (money and type(value) is float)) and 0 <= value < 10**13,
          'Invalid impact measure')
    return value


def excel_day(value):
    check(type(value) is int and value > 60, 'Unexpected date value')
    return (date(1899, 12, 30) + timedelta(days=value)).isoformat()


def transform(rows):
    seen, events, excluded, errors = set(), [], Counter(), {}
    for row in rows:
        id_, category, group, _, code, label = row[:6]
        check(type(id_) is int and id_ > 0 and id_ not in seen, f'Invalid or duplicate event {id_}')
        seen.add(id_)
        if group != 'Natural':
            check(group in ('Technology', 'Conflict') and category == 'Incident', 'Unknown group')
            excluded[group] += 1
            continue
        check(category == 'Disaster', 'Inconsistent category')
        provinces = row[24].split()
        check(provinces and set(provinces) <= PROVINCES | {'IN'} and len(set(provinces)) == len(provinces),
              f'Invalid province list for {id_}')
        if provinces == ['IN']:
            excluded['internationalOnly'] += 1
            continue
        start, end = map(excel_day, row[7:9])
        if end < start:
            errors[str(id_)] = [start, end]
            end = None
        events.append(dict(id=id_, type=code, label=label, start=start, end=end,
                           injured=number(row[9]), deaths=number(row[10]), evacuated=number(row[11]),
                           place=' '.join(row[12].split()), cost=number(row[14], money=True),
                           provinces=sorted(PROVINCES.intersection(provinces))))
    check(len(rows) + len(LOCK['continuations']) == LOCK['sourceRows'] and
          excluded == LOCK['excluded'] and errors == LOCK['endErrors'], 'Event reconciliation failed')
    events.sort(key=lambda r: (r['start'], r['id']), reverse=True)
    validate(events)
    return events


def validate(events):
    check(len(events) == len({r['id'] for r in events}) == LOCK['count'], 'Unexpected event count or IDs')
    check(Counter(r['type'] for r in events) == LOCK['types'], 'Type totals differ')
    check(Counter(r['start'][:3]+'0' for r in events) == LOCK['startsByDecade'], 'Decade totals differ')
    check(len({(r['type'], r['label']) for r in events}) == len(LOCK['types']), 'Type names differ')
    for row in events:
        check(row['place'] and row['label'] and row['provinces'] and set(row['provinces']) <= PROVINCES,
              'Missing or unrecognized place or label')
        if row['end'] is None:
            check(str(row['id']) in LOCK['endErrors'], 'Unexpected missing end')
        else:
            check(date.fromisoformat(row['start']) <= date.fromisoformat(row['end']), 'Reversed dates')
        for key in ('deaths', 'injured', 'evacuated', 'cost'):
            if row[key] is not None:
                check(number(row[key], money=key == 'cost') is not None, 'Non-numeric value')


def status(events):
    return {**{k: LOCK[k] for k in ('name', 'download', 'published', 'retrieved', 'sha256', 'sourceRows',
                                    'continuations', 'excluded', 'outputHash')},
            'source': SOURCE, 'license': LICENSE, 'count': len(events),
            'firstStart': events[-1]['start'], 'lastStart': events[0]['start'],
            'withheldEnds': sorted(map(int, LOCK['endErrors']))}


def verify(web):
    data = (web / EVENTS).read_bytes()
    events = json.loads(data)
    validate(events)
    check(digest(data) == LOCK['outputHash'], 'Event data changed')
    check(json.loads((web / 'data-status.json').read_bytes()) == status(events), 'Status disagrees with data')
    config = json.loads((web / 'config.json').read_bytes())
    by_id = {str(r['id']): r for r in events}
    check(type(config['pageSize']) is int and 1 <= config['pageSize'] <= 100, 'Invalid page size')
    for id_, note in config['notes'].items():
        check(id_ in by_id and by_id[id_]['start'] == note['date'] and note['title'], 'Stale event note')
        if 'storm' in note:
            check(by_id[id_]['type'] == 'HU' and re.fullmatch(r'\d{7}N\d{5}', note['storm']) and
                  note['storm'][:4] == note['date'][:4], 'Invalid storm identity')
        if 'station' in note:
            check(re.fullmatch(r'\d{7}', note['station']), 'Invalid station ID')
        if 'gauge' in note:
            gauge = note['gauge']
            check('storm' in note and gauge['pairs'] in range(1, 194) and
                  by_id[id_]['start'] <= gauge['at'][:10] <= by_id[id_]['end'] and
                  re.fullmatch(r'[a-z]+-\d{4}', gauge['slug']), 'Invalid gauge reference')
    check(config['featured'] and all(str(i) in config['notes'] for i in config['featured']), 'Bad preset')


def install(content, web):
    events = transform(read_sheet(content))
    data = ('[\n' + ',\n'.join(json.dumps(e, ensure_ascii=False, separators=(',', ':')) for e in events)
            + '\n]\n').encode('utf-8')
    check(digest(data) == LOCK['outputHash'], 'Review output digest ' + digest(data))
    with TemporaryDirectory(dir=web.parent) as tmp:
        stage = Path(tmp)
        (stage / 'data').mkdir()
        (stage / EVENTS).write_bytes(data)
        (stage / 'data-status.json').write_text(json.dumps(status(events), indent=2)+'\n', encoding='utf-8')
        (stage / 'config.json').write_bytes((web / 'config.json').read_bytes())
        verify(stage)
        (web / 'data').mkdir(exist_ok=True)
        for name in (EVENTS, 'data-status.json'):
            (stage / name).replace(web / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Use the original local XLSX instead of downloading it')
    args = parser.parse_args()
    if args.input:
        content = args.input.read_bytes()
    else:
        with urlopen(LOCK['download'], timeout=60) as response:
            check(response.status == 200, 'Download failed')
            content = response.read(5_000_000)
    install(content, ROOT / 'web')
    print('Verified and imported', LOCK['count'], 'events')


if __name__ == '__main__':
    main()
