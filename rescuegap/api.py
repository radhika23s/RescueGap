"""Read-only API over the same exports as the standalone dashboard."""
from functools import lru_cache
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'examples'
IDS = json.loads((DATA / 'areas.json').read_text())
app = FastAPI(title='RescueGap', description='Historical simulation. Field verification required.')


@lru_cache(maxsize=32)
def area(area_id: str):
    if area_id not in IDS:
        raise HTTPException(status_code=404, detail='Unknown area')
    return json.loads((DATA / (area_id + '.geojson')).read_text())


@app.get('/areas')
def areas():
    return [{k: area(i)[k] for k in ('id', 'name', 'bounds', 'split')} for i in IDS]


@app.get('/evaluation')
def evaluation():
    return json.loads((DATA / 'results.json').read_text())


@app.get('/evaluation/louisiana')
def louisiana():
    """Original model only, using the same two samples as the web comparison."""
    replay = json.loads((DATA / 'phase3/comparison.json').read_text())
    result = {}
    for name in ('test', 'fresh'):
        pilot = replay[name]['old']
        result[name] = dict(tiles=pilot['tiles'], eligible=pilot['eligible'],
                            isolation=pilot['metrics']['isolation'],
                            flood_only=pilot['metrics']['flood_only'])
    return result


def layer(area_id, kind):
    tile = area(area_id)
    return dict(type='FeatureCollection', attribution=tile['attribution'],
                features=[f for f in tile['features'] if f['properties']['kind'] == kind])


@app.get('/areas/{area_id}/roads')
def roads(area_id: str):
    return layer(area_id, 'roads')


@app.get('/areas/{area_id}/isolation')
def isolation(area_id: str):
    return layer(area_id, 'buildings')


@app.get('/areas/{area_id}/priorities')
def priorities(area_id: str):
    return area(area_id)['rankings']


@app.get('/areas/{area_id}')
def all_layers(area_id: str):
    return area(area_id)


@app.get('/health')
def health():
    return {'status': 'ok', 'areas': len(IDS)}


@app.get('/areas/{area_id}/review')
def sensitivity(area_id: str):
    from .review import review
    return review(area(area_id))


if (ROOT / 'web/dist/index.html').exists():
    app.mount('/', StaticFiles(directory=ROOT / 'web/dist', html=True), name='dashboard')
