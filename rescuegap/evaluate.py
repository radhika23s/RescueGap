"""Measure downstream consequences, using label-derived access as the reference."""
import json
from collections import Counter
from pathlib import Path
import numpy as np
from pyproj import Geod
from shapely import from_wkt, affinity, STRtree
from shapely.geometry import mapping
from .data import REGIONS, records
from .graph import Access
from .prepare import CACHE, SIZE
from .train import OUT

EXAMPLES = Path('examples')
TASKS = ('roads', 'buildings')


def counts(predicted, actual):
    return Counter(tp=len(predicted & actual), fp=len(predicted - actual),
                   fn=len(actual - predicted))


def metrics(c):
    tp, fp, fn = (int(c[k]) for k in ('tp', 'fp', 'fn'))
    def ratio(n, d):
        return round(n / d, 5) if d else None
    return dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp + fp),
                recall=ratio(tp, tp + fn), f1=ratio(2*tp, 2*tp+fp+fn),
                iou=ratio(tp, tp + fp + fn))


def threshold(tiles, kind):
    def quality(t):
        total = Counter()
        for tile in tiles:
            total.update(counts(tile.predicted(kind, t), tile.truth[kind]))
        return metrics(total)['f1'] or 0
    return max([i/100 for i in range(5, 100, 5)], key=quality)


def score(geometry, scores, kind):
    if kind == 'roads':
        points = [geometry.interpolate(t, normalized=True) for t in
                  np.linspace(0, 1, max(3, int(geometry.length / 5)))]
    else:
        points = [geometry.representative_point()]
    xy = (np.array([[p.x, p.y] for p in points]) * SIZE/1300).astype(int).clip(0, SIZE-1)
    return float(scores[xy[:, 1], xy[:, 0]].mean())


def feature(geom, **props):
    return dict(type='Feature', geometry=mapping(geom), properties=props)


class Tile:
    def __init__(self, row, objects, *, cache=CACHE, predictions=OUT):
        self.row = row
        key = row['key']
        saved = np.load(cache / (key + '.npz'))
        self.bounds = saved['bounds'].tolist()
        x, y, x2, y2 = self.bounds
        geod = Geod(ellps='WGS84')
        dx = geod.inv(x, (y+y2)/2, x2, (y+y2)/2)[2]/1300
        dy = geod.inv(x, y, x, y2)[2]/1300
        self.wgs = [(x2-x)/1300, 0, 0, (y-y2)/1300, x, y2]
        self.geom, self.scores, self.truth = {}, {}, {}
        pred = np.load(predictions / (key + '.npy'))
        mask, labels = saved['targets']
        self.mask, self.labels, self.prob = mask, labels, pred
        for channel, kind in enumerate(TASKS):
            items = [o for o in objects if o['Object'].lower() == kind[:-1]]
            ids = [kind[0].upper()+str(i+1).zfill(3) for i in range(len(items))]
            self.geom[kind] = {i: from_wkt(o['Wkt_Pix']) for i, o in zip(ids, items)}
            self.truth[kind] = {i for i, o in zip(ids, items) if o['Flooded']=='True'}
            self.scores[kind] = {i: score(g, pred[channel], kind)
                                 for i, g in self.geom[kind].items()}
        roads = self.geom['roads']
        metric = [affinity.scale(g, dx, dy, origin=(0, 0)) for g in roads.values()]
        tree = STRtree(metric)
        self.lengths = {k: round(g.length, 2) for k, g in zip(roads, metric)}
        edges = {k: tuple((round(px, 2), round(py, 2)) for px, py in g.coords)
                 for k, g in roads.items()}
        exits = {pt for ends in edges.values() for pt in ends
                 if min(*pt, 1300-pt[0], 1300-pt[1]) <= 1}
        front = {}
        for b, shape in self.geom['buildings'].items():
            p = affinity.scale(shape.centroid, dx, dy, origin=(0, 0))
            idx = int(tree.nearest(p))
            front[b] = list(roads)[idx] if p.distance(metric[idx]) <= 60 else None
        self.net = Access(edges, front, exits)
        self.ref = self.net.isolated(self.truth['roads'])

    def predicted(self, kind, t):
        return {k for k, v in self.scores[kind].items() if v >= t}

    def assess(self, thresholds):
        self.pred = {k: self.predicted(k, thresholds[k]) for k in TASKS}
        self.lost = self.net.isolated(self.pred['roads'])
        c = {k: counts(self.pred[k], self.truth[k]) for k in TASKS}
        c['isolation'] = counts(self.lost, self.ref)
        c['flood_only'] = counts(self.pred['buildings'] & self.net.before, self.ref)
        c['all_open'] = counts(set(), self.ref)
        for j, k in enumerate(TASKS):
            pred = (self.prob[j] >= thresholds[k]) & (self.mask[j] > 0)
            actual = self.labels[j] > 0
            c['pixels_' + k] = Counter(tp=int((pred & actual).sum()),
                fp=int((pred & ~actual).sum()), fn=int((~pred & actual).sum()))
        return c

    def export(self):
        features = []
        for kind in TASKS:
            for key, g in self.geom[kind].items():
                props = dict(id=key, kind=kind, score=round(self.scores[kind][key], 5),
                             predicted=key in self.pred[kind], reference=key in self.truth[kind])
                if kind == 'buildings':
                    props.update(eligible=key in self.net.before, frontage=self.net.frontage[key],
                                 isolated=key in self.lost, reference_isolated=key in self.ref)
                else:
                    props.update(length_m=self.lengths[key])
                features.append(feature(affinity.affine_transform(g, self.wgs), **props))
        from shapely.geometry import Point
        for n, node in enumerate(sorted(self.net.exits), 1):
            features.append(feature(affinity.affine_transform(Point(node), self.wgs),
                                    id=f'E{n}', kind='exits'))
        rankings = {}
        for name, blocked in [('predicted', self.pred['roads']), ('reference', self.truth['roads'])]:
            ranking = self.net.rank(blocked)
            ranking['pairs'] = ranking['pairs'][:12]
            rankings[name] = ranking
        return dict(**self.row, bounds=self.bounds, features=features, rankings=rankings,
                    type='FeatureCollection', attribution='Adapted SpaceNet 8, SpaceNet Partners, Maxar, OpenStreetMap contributors. CC BY-SA 4.0.')


def main():
    EXAMPLES.mkdir(exist_ok=True)
    rows = json.loads(Path('work/manifest.json').read_text())
    catalog = {region: records(region)[0] for region in REGIONS}
    def tiles(split):
        return [Tile(r, catalog[r['region']][r['key']]) for r in rows if r['split']==split]
    validation = tiles('validation')
    thresholds = {k: threshold(validation, k) for k in TASKS}
    results = {'thresholds': thresholds}
    audit = []
    for split, group in [('validation', validation), ('test', tiles('test'))]:
        total, stats, rank = {}, Counter(), Counter()
        for tile in group:
            for task, c in tile.assess(thresholds).items():
                total.setdefault(task, Counter()).update(c)
            stats.update(dict(tiles=1, buildings=len(tile.geom['buildings']),
                roads=len(tile.geom['roads']), eligible=len(tile.net.before),
                dry_lost=len(tile.ref - tile.truth['buildings']),
                off_frontage=len([b for b in tile.ref if tile.net.frontage[b] not in tile.truth['roads']]),
                no_exit=int(not tile.net.exits)))
            rank.update(tile.net.compare(tile.pred['roads'], tile.truth['roads'], tile.lengths))
            audit.append(dict(key=tile.row['key'], split=split, eligible=len(tile.net.before),
                blocked=len(tile.pred['roads']), reference_roads=len(tile.truth['roads']),
                predicted=len(tile.lost), reference=len(tile.ref), correct=len(tile.lost & tile.ref),
                dry=len(tile.ref - tile.truth['buildings'])))
        m = {k: metrics(v) for k, v in total.items()}
        m['disagreement'] = round((m['isolation']['fp']+m['isolation']['fn']) / stats['eligible'], 5)
        results[split] = dict(metrics=m, sample=stats, top5=rank)
    print(json.dumps(results, indent=2), flush=True)
    Path('work/audit.json').write_text(json.dumps(audit, indent=2))
    outputs = [('results', results), ('manifest', rows)]
    if Path('work/history.json').exists():
        outputs.append(('history', json.loads(Path('work/history.json').read_text())))
    for name, obj in outputs:
        (EXAMPLES / f'{name}.json').write_text(json.dumps(obj, indent=2)+'\n')


if __name__ == '__main__':
    main()
