import pytest
from rescuegap.api import IDS, area
from rescuegap.review import review, reconstruct


@pytest.mark.parametrize('tile_id', IDS)
def test_reconstruction_matches_saved_graph(tile_id):
    tile = area(tile_id)
    for mode, target in [('predicted','isolated'), ('reference','reference_isolated')]:
        result = review(tile, mode)
        props = [f['properties'] for f in tile['features'] if f['properties']['kind']=='buildings']
        assert result['isolated'] == sorted(p['id'] for p in props if p[target])
        assert result['eligible'] == sum(p['eligible'] for p in props)
        reopened = {r['id']:r['buildings'] for r in result['sensitivity'] if r['status']=='blocked'}
        assert reopened == {r['roads'][0]:r['buildings'] for r in tile['rankings'][mode]['singles']}


def test_only_reviewed_in_bounds_facility_entrances():
    tile = area(IDS[0])
    point = tile['features'][0]['geometry']['coordinates'][0]
    entrance = dict(properties={'amenity':'hospital'}, geometry={'type':'Point','coordinates':point})
    facilities = {'features':[entrance]}
    with pytest.raises(ValueError, match='manually verified'):
        reconstruct(tile, facilities, False)
    entrance['properties']['verified'] = True
    assert len(reconstruct(tile, facilities, False).exits) == 1
    entrance['geometry']['coordinates'] = [0,0]
    with pytest.raises(ValueError, match='outside tile'):
        reconstruct(tile, facilities, False)


def test_live_and_offline_road_checks_match():
    from rescuegap.closures import closures
    from rescuegap.api import DATA, app
    from fastapi.testclient import TestClient
    import json
    checks = json.loads((DATA/'closures.json').read_text())
    for tile_id in IDS:
        for mode in ('predicted', 'reference'):
            assert checks[tile_id][mode] == closures(area(tile_id), mode)
    entry = TestClient(app).get('/areas/2-18-60/review').json()['sensitivity'][0]
    assert (entry['id'], entry['changed'], entry['status']) == ('R025', 13, 'open')
