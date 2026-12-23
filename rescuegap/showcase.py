"""Export selected successes and failures for the map. Requires GDAL CLI with WebP."""
import subprocess
import json
from pathlib import Path
from .data import records, RAW
from .evaluate import Tile, EXAMPLES

# Deliberately selected after evaluation. The metrics always use the complete splits.
CASES = ['2_18_60','0_40_61','2_14_48','1_17_73','2_16_49','0_40_62']


def thumbnail(source, path, bounds):
    # Same bounding box for both acquisitions. The web map uses lon/lat coordinates.
    x, y, x2, y2 = bounds
    subprocess.run(['gdalwarp', '-q', '-overwrite', '-r', 'bilinear', '-ts', '768', '768',
                    '-te', *map(str, (x, y, x2, y2)), '-of', 'WEBP', '-co', 'QUALITY=78',
                    str(source), str(path)], check=True)
    Path(str(path)+".aux.xml").unlink(missing_ok=True)


def main():
    rows = json.loads(Path('work/manifest.json').read_text())
    thresholds = json.loads((EXAMPLES / 'results.json').read_text())['thresholds']
    for suffix in CASES:
        row, = [r for r in rows if r['key'].endswith('_'+suffix) and r['split'] != 'train']
        tile = Tile(row, records(row['region'])[0][row['key']])
        tile.assess(thresholds)
        export = tile.export()
        area = suffix.replace('_', '-')
        export['id'] = area
        export['name'] = ('Ahr Valley' if row['region']=='Germany' else 'Louisiana') + ' · ' + area
        (EXAMPLES/(area+'.geojson')).write_text(json.dumps(export, separators=(',', ':'))+'\n')
        print(area, [(kind,len(rank['singles']),len(rank['pairs']),
                      [(s['roads'],s['count']) for s in rank['singles'][:5]])
                     for kind,rank in export['rankings'].items()],flush=True)
        for when, source in [('before', row['key']+'.tif'), ('after',row['post'])]:
            thumbnail(RAW/source, EXAMPLES/f'{area}-{when}.webp', tile.bounds)
    (EXAMPLES/'areas.json').write_text(json.dumps([s.replace('_','-') for s in CASES])+'\n')


if __name__ == '__main__':
    main()
