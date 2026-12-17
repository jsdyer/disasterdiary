"""Check the independently maintained Storm Tracks data against the hand-reviewed event matches."""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.request import urlopen

from import_cdd import ROOT, check, verify


def load(name, source):
    if source:
        return json.loads((source / f'{name}.json').read_bytes())
    with urlopen(f'https://coolcode.ca/stormtracks/data/{name}.json', timeout=60) as response:
        check(response.status == 200, 'Storm Tracks request failed')
        return json.load(response)


def compare(notes, tracks, gauges):
    by_id = {storm['id']: storm for storm in tracks['storms']}
    check(len(by_id) == len(tracks['storms']), 'Duplicate NOAA storm IDs')
    links = gauge_links = 0
    for key, note in notes.items():
        if 'storm' not in note:
            continue
        identifier = note['storm']
        storm = by_id.get(identifier)
        check(storm and storm['name'].casefold() in note['title'].casefold(), f'{key} storm mismatch')
        start, end = [datetime.fromtimestamp(storm['p'][i][0] * 60, timezone.utc).date() for i in (0, -1)]
        check(start <= date.fromisoformat(note['date']) <= end, f'{key} outside track dates')
        links += 1
        if 'gauge' not in note:
            continue
        gauge = note['gauge']
        source = gauges['storms'][identifier]
        stations = [s for s in source['stations'] if s['label'] == gauge['station']]
        check(len(stations) == 1, f'{key} missing or ambiguous gauge')
        differences = stations[0]['differences']
        valid = [v for v in differences if v is not None]
        check(len(differences) == 193 and len(valid) == gauge['pairs'] and max(valid) == gauge['peak'],
              f'{key} coverage or peak changed')
        at = datetime.fromisoformat(source['start'].replace('Z', '+00:00')) + timedelta(
            minutes=15*differences.index(max(valid)))
        check(at.isoformat().replace('+00:00', 'Z') == gauge['at'], f'{key} peak time changed')
        gauge_links += 1
    return links, gauge_links


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, help='Use local tracks.json and harbours.json')
    args = parser.parse_args()
    verify(ROOT / 'web')
    config = json.loads((ROOT / 'web/config.json').read_bytes())
    links, gauge_links = compare(config['notes'], load('tracks', args.directory), load('harbours', args.directory))
    print(f'Checked {links} event-to-track links and {gauge_links} gauge peaks')
