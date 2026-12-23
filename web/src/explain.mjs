// The map describes the saved run. Never infer access from a building's flood flag.
export function testSummary({isolation, flood_only}) {
  const total = isolation.tp + isolation.fn;
  if (!total) return 'The Louisiana test had no cut-off buildings to find.';
  const ratio = isolation.tp ? Math.round(total / isolation.tp) : 0;
  const found = ratio > 1 ? `only about 1 in ${ratio}` : `${isolation.tp} of ${total}`;
  return `In the Louisiana test, the AI found ${found} cut-off buildings.` +
    (flood_only.f1 > isolation.f1 ? ' A simpler method did better overall.' : '');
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
