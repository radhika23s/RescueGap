"""Post-hoc diagnostics. Freeze the original evaluation before running these."""
import json
from collections import Counter
from pathlib import Path

from .data import REGIONS, records
from .evaluate import Tile, counts, metrics, EXAMPLES


def analyze(tiles, threshold):
    errors, frontage_stats = Counter(), Counter()
    sensitivity = {str(t): Counter() for t in (.5, .7, threshold, .95)}
    for tile in tiles:
        predicted = tile.predicted('roads', threshold)
        direct = {b for b in tile.net.before if tile.net.frontage[b] in predicted}
        frontage_stats.update(counts(direct, tile.ref))
        original = tile.net.isolated(predicted)
        for t, row in sensitivity.items():
            variant = tile.net.isolated(tile.predicted('roads', float(t)))
            row.update(counts(variant, tile.ref))
        errors.update(dict(eligible=len(tile.net.before), isolated=len(tile.ref),
                           predicted=len(original), indirect_predicted=len(original-direct),
                           indirect_reference=sum(tile.net.frontage[b] not in tile.truth['roads']
                                                  for b in tile.ref)))
        # Correct exactly one prediction, without rearranging the remaining network.
        # The event-wide answers overlap, so use a union per tile.
        fixed, introduced = set(), set()
        bad = original ^ tile.ref
        for key in predicted ^ tile.truth['roads']:
            updated = tile.net.isolated(predicted ^ {key})
            revised = updated ^ tile.ref
            fixed.update(bad - revised)
            introduced.update(revised - bad)
        errors.update(dict(disagreements=len(bad), individually_fixable=len(fixed),
                           vulnerable_to_new_errors=len(introduced)))
    return dict(totals=errors, direct_frontage_only=metrics(frontage_stats),
                threshold_diagnostics={k:metrics(c) for k,c in sensitivity.items()})


if __name__ == '__main__':
    rows = json.loads(Path('work/manifest.json').read_text())
    catalog = {region: records(region)[0] for region in REGIONS}
    threshold = json.loads((EXAMPLES/'results.json').read_text())['thresholds']['roads']
    result = {}
    for split in ('validation', 'test'):
        tiles = (Tile(r, catalog[r['region']][r['key']]) for r in rows if r['split']==split)
        result[split] = analyze(tiles, threshold)
    (EXAMPLES/'audit.json').write_text(json.dumps(result, indent=2)+'\n')
