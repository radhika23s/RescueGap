"""Audit input coverage and tile proximity without reading any comparison scores."""
import json
from collections import Counter, defaultdict

import numpy as np
import rasterio

from .data import RAW
from .phase3 import CACHE, MANIFEST, digest, write_json
from .phase3_data import RUN, check_split


def proximity(source, other):
    """Test bounds in the same CRS. Include diagonal neighbours within one pixel."""
    near = overlap = 0
    for a, dx, dy in source:
        intersections = [
            (min(a.right, b.right) - max(a.left, b.left),
             min(a.top, b.top) - max(a.bottom, b.bottom))
            for b, _, _ in other
        ]
        near += any(w >= -dx and h >= -dy for w, h in intersections)
        overlap += any(w > dx and h > dy for w, h in intersections)
    return dict(tiles=len(source), near_or_overlapping=near, overlap_over_one_pixel=overlap)


def main():
    rows = json.loads(MANIFEST.read_text())
    check_split(rows)
    bounds, hashes = defaultdict(list), set()
    empty = []
    support = Counter()
    for r in rows:
        pre = RAW / (r['key'] + '.tif')
        hashes.update([digest(pre), digest(RAW / r['post'])])
        with rasterio.open(pre) as f:
            if f.crs.to_epsg() != 4326:
                raise ValueError('Unexpected image projection')
            bounds[r['split']].append((f.bounds, abs(f.transform.a), abs(f.transform.e)))
        if r['split'] in ('train', 'train_extra'):
            with np.load(CACHE / (r['key'] + '.npz')) as data:
                mask = data['targets'][0]
                support[r['split']] += int(mask.any())
                if not mask.any():
                    empty.append(r['key'])
    result = dict(images=len(rows)*2, unique_image_hashes=len(hashes),
                  training_pairs_with_support=support, no_valid_labels=empty,
                  train_vs_validation=proximity(bounds['train'] + bounds['train_extra'],
                                                bounds['validation']),
                  fresh_vs_seen=proximity(bounds['fresh'], bounds['test']))
    write_json(RUN / 'coverage.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
