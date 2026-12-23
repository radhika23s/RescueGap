import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {testSummary, tileSummary, floodError} from './src/explain.mjs';

const read = path => JSON.parse(readFileSync(new URL('../examples/' + path, import.meta.url)));
const buildings = id => read(id + '.geojson').features.map(f => f.properties).filter(p => p.kind === 'buildings');

test('The banner rounds Louisiana recall and compares F1', () => {
  const scores = read('results.json').test.metrics;
  assert.match(testSummary(scores), /about 1 in 5 cut-off buildings/);
  assert.match(testSummary(scores), /simpler method did better/);
  assert.doesNotMatch(testSummary({...scores, flood_only: scores.isolation}), /did better/);
});

test('The opening explanation distinguishes flooding from losing access', () => {
  const bs = buildings('2-18-60');
  assert.match(floodError(bs), /41 buildings as cut off and called 16 of them dry/);
  assert.match(floodError(bs), /all 77 as flooded/);
  assert.match(floodError(bs), /all 77 lose access/);
  assert.equal(tileSummary(bs, 'reference').dryLost, 0);
  assert.equal(tileSummary(bs, 'predicted').missed, 36);
});

for (const id of read('areas.json')) {
  test(id + ' counts only buildings connected before the flood', () => {
    const bs = buildings(id);
    const eligible = bs.filter(b => b.eligible);
    for (const [mode, field] of [['predicted','isolated'],['reference','reference_isolated']]) {
      const summary = tileSummary(bs, mode);
      assert.equal(summary.total, eligible.length);
      assert.equal(summary.lost, eligible.filter(b => b[field]).length);
      assert.equal(summary.dryLost, eligible.filter(b => b[field] && !b[mode]).length);
      assert.equal(summary.missed + summary.falseAlarms,
        eligible.filter(b => b.isolated !== b.reference_isolated).length);
    }
  });
}
