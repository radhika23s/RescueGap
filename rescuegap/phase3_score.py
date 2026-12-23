"""Paired evaluation only. This module never trains or selects a threshold."""
import json
from collections import Counter
from pathlib import Path

import torch

from .data import records
from .evaluate import metrics
from .phase3 import (CONFIG, LOCK, MANIFEST, PILOT_WEIGHTS, TUNED, digest,
                     predict, prepare_rows, tiles, write_json)
from .phase3_data import RUN, check_split

GROUPS = ('validation', 'test', 'fresh')


def verified_run():
    lock = json.loads(LOCK.read_text())
    if lock['config'] != CONFIG:
        raise ValueError('Run settings differ from the frozen selection')
    for name, path in [('manifest', MANIFEST), ('old', PILOT_WEIGHTS), ('new', TUNED)]:
        if digest(path) != lock[name + '_sha256']:
            raise ValueError(f'{name} changed after selection')
    rows = json.loads(MANIFEST.read_text())
    check_split(rows)
    return rows, lock


def summarize(group, thresholds):
    counts, cases = {}, {}
    for tile in group:
        scores = tile.assess(thresholds)
        for task, c in scores.items():
            counts.setdefault(task, Counter()).update(c)
        cases[tile.row['key']] = dict(eligible=len(tile.net.before),
                                      **scores['isolation'])
    eligible = sum(c['eligible'] for c in cases.values())
    summary = {k: metrics(c) for k, c in counts.items()}
    access = summary['isolation']
    return dict(tiles=len(cases), eligible=eligible, isolated=access['tp']+access['fn'],
                disagreement=round((access['fp']+access['fn'])/eligible, 5) if eligible else None,
                metrics=summary, per_tile=cases)


def main():
    rows, lock = verified_run()
    torch.set_num_threads(CONFIG['threads'])
    results = dict(selection_sha256=digest(LOCK))
    for split in GROUPS:
        subset = [r for r in rows if r['split'] == split]
        catalog = records(subset[0]['region'])[0]
        prepare_rows(subset, catalog)
        paired = results[split] = {}
        for version in ('old', 'new'):
            print('Scoring', split, version, len(subset), flush=True)
            predict(subset, version)
            group = tiles(subset, catalog, version)
            data = summarize(group, lock['thresholds'][version])
            paired[version] = data
            if version == 'old' and split != 'fresh':
                pilot = json.loads(Path('examples/results.json').read_text())[split]
                for task in ('roads', 'buildings', 'isolation', 'flood_only'):
                    if data['metrics'][task] != pilot['metrics'][task]:
                        raise ValueError(f'Pilot replay mismatch for {split} {task}')
            print(split, version, data['metrics']['isolation'], flush=True)
        if any(paired['old'][field] != paired['new'][field]
               for field in ('tiles', 'eligible', 'isolated')):
            raise ValueError('Different cohorts scored')
    write_json(RUN / 'comparison.json', results)


if __name__ == '__main__':
    main()
