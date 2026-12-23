// The map describes the saved run. Never infer access from a building's flood flag.
// Only the original checkpoint is shown. The Phase 3 candidate stays in the report.
export function pilotSamples(results, comparison) {
  const rows = ['test', 'fresh'].map(split => {
    const {tiles, metrics: {isolation, flood_only}} = comparison[split].old;
    return {tiles, isolation, flood_only};
  });
  const first = rows[0];
  if (first.tiles !== results.test.sample.tiles ||
      ['isolation','flood_only'].some(task =>
        ['tp','fp','fn','f1'].some(key => first[task][key] !== results.test.metrics[task][key]))) {
    throw new Error('Pilot metrics differ from the original model replay');
  }
  return rows;
}

function winner({isolation, flood_only}) {
  if (isolation.f1 === flood_only.f1) return 'Both methods tied';
  return (isolation.f1 > flood_only.f1 ? 'The road method' : 'The simpler method') + ' scored higher';
}

export function testSummary([first, next]) {
  const {isolation} = first;
  const total = isolation.tp + isolation.fn;
  const ratio = isolation.tp ? Math.round(total / isolation.tp) : 0;
  const found = ratio > 1 ? `only about 1 in ${ratio}` : `${isolation.tp} of ${total}`;
  const recall = total ? `the AI found ${found} cut-off buildings` : 'no buildings were cut off';
  return `On the first ${first.tiles} Louisiana tiles, ${recall}. ` +
    `${winner(first)} there. ${winner(next)} on the next ${next.tiles} tiles.`;
}

export function tileSummary(buildings, mode) {
  const key = mode === 'predicted' ? 'isolated' : 'reference_isolated';
  const eligible = buildings.filter(b => b.eligible);
  const lost = eligible.filter(b => b[key]);
  return {
    total: eligible.length,
    lost: lost.length,
    dryLost: lost.filter(b => !b[mode]).length,
    missed: eligible.filter(b => !b.isolated && b.reference_isolated).length,
    falseAlarms: eligible.filter(b => b.isolated && !b.reference_isolated).length,
  };
}

export function floodError(buildings) {
  const eligible = buildings.filter(b => b.eligible);
  const flagged = eligible.filter(b => b.isolated);
  const falseDry = flagged.filter(b => !b.predicted && b.reference).length;
  if (!falseDry) return null;
  const flooded = eligible.filter(b => b.reference).length;
  const lost = eligible.filter(b => b.reference_isolated).length;
  const count = n => n === eligible.length ? `all ${n}` : `${n} of ${eligible.length}`;
  return `It marked ${flagged.length} buildings as cut off and called ${falseDry} of them dry. ` +
    `People marked ${count(flooded)} as flooded. When we use their road markings, ${count(lost)} lose access.`;
}
