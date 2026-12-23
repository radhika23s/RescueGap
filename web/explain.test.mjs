import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pilotSamples, testSummary, tileSummary, floodError} from './src/explain.mjs';

const read = path => JSON.parse(readFileSync(new URL('../examples/' + path, import.meta.url)));
const buildings = id => read(id + '.geojson').features.map(f => f.properties).filter(p => p.kind === 'buildings');

test('The banner scopes each winner to its own Louisiana sample', () => {
  const samples = pilotSamples(read('results.json'), read('phase3/comparison.json'));
  const text = testSummary(samples);
  assert.match(text, /first 64 Louisiana tiles.*about 1 in 5 cut-off buildings/);
  assert.match(text, /simpler method scored higher there/);
  assert.match(text, /road method scored higher on the next 64 tiles/);
  assert.doesNotMatch(text, /overall/);
  const tie = {...samples[0], flood_only:samples[0].isolation};
  assert.doesNotMatch(testSummary([tie,tie]), /scored higher/);
});

test('Both comparisons use only the original model and agree with the map', () => {
  const replay = read('phase3/comparison.json');
  const results = read('results.json');
  const rows = pilotSamples(results, replay);
  const percent = n => (100*n).toFixed(1);
  assert.deepEqual(rows.map(r=>[r.tiles,percent(r.isolation.f1),percent(r.flood_only.f1)]),
    [[64,'31.8','38.1'],[64,'40.6','36.9']]);
  replay.test.old = replay.test.new;
  assert.throws(() => pilotSamples(results, replay), /Pilot metrics differ/);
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
