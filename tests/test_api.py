import json

from fastapi.testclient import TestClient
import pytest
from rescuegap.api import app, IDS, DATA

client = TestClient(app)


def test_catalog():
    assert [d['id'] for d in client.get('/areas').json()] == IDS
    assert client.get('/health').json()['areas'] == 6
    assert client.get('/areas/unknown/roads').status_code == 404


@pytest.mark.parametrize('ident', IDS)
def test_simulations(ident):
    url = '/areas/' + ident
    roads = client.get(url + '/roads').json()['features']
    buildings = client.get(url + '/isolation').json()['features']
    assert len(roads) + len(buildings) <= len(client.get(url).json()['features'])
    ranks = client.get(url + '/priorities').json()
    for key, target in [('reference','reference_isolated'), ('predicted','isolated')]:
        lost = {f['properties']['id'] for f in buildings if f['properties'][target]}
        closures = {f['properties']['id'] for f in roads if f['properties'][key]}
        singles = ranks[key]['singles']
        assert {r['roads'][0] for r in singles} == closures
        assert [r['count'] for r in singles] == sorted([r['count'] for r in singles], reverse=True)
        for r in singles + ranks[key]['pairs']:
            assert set(r['buildings']) <= lost
            assert set(r['roads']) <= closures
            assert len(set(r['buildings'])) == r['count']
        for when in ['before', 'after']:
            assert (DATA / f'{ident}-{when}.webp').read_bytes()[8:12] == b'WEBP'


def test_no_split_overlap_and_report_totals():
    manifest = json.loads((DATA / 'manifest.json').read_text())
    assert len({r['key'] for r in manifest}) == len(manifest) == 148
    assert all((r['region'] == 'Louisiana-East') == (r['split'] == 'test') for r in manifest)
    cols = lambda split: [int(r['key'].split('_')[-2]) for r in manifest if r['split'] == split]
    assert max(cols('train')) + 1 < min(cols('validation'))
    for split in ('validation', 'test'):
        report = client.get('/evaluation').json()[split]
        m = report['metrics']['isolation']
        assert report['sample']['tiles'] == sum(r['split']==split for r in manifest)
        assert round((m['fp'] + m['fn']) / report['sample']['eligible'], 5) == report['metrics']['disagreement']
