"""Export one-road closure simulations for the offline viewer."""
from .review import review
from pathlib import Path
import json


def closures(tile, mode):
    result = review(tile, mode)
    return [dict(roads=[r['id']], buildings=r['buildings'], count=r['changed'], closure=True)
            for r in result['sensitivity'] if r['status']=='open' and r['changed']]


def main():
    root = Path('examples')
    rows = {}
    for ident in json.loads((root/'areas.json').read_text()):
        tile = json.loads((root/(ident+'.geojson')).read_text())
        rows[ident] = {mode: closures(tile, mode) for mode in ('predicted','reference')}
    (root/'closures.json').write_text(json.dumps(rows, separators=(',',':'))+'\n')


if __name__ == '__main__':
    main()
