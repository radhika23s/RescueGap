"""Extend the pilot without changing its geography or reusing test images."""
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .data import RAW, download, records

RUN = Path('work/phase3')
PILOT = Path('examples/manifest.json')


def extensions(pilot, region, objects, mapping):
    """Use only IDs, mapping and object types. Never rank by the flood outcome."""
    used = {r['key'] for r in pilot}
    used_post = {r['post'] for r in pilot}
    germany = region == 'Germany'
    if not germany and region != 'Louisiana-East':
        raise ValueError('Unknown region')
    extra = []
    for key, items in objects.items():
        if key in used or not mapping.get(key) or mapping[key] in used_post:
            continue
        counts = Counter(obj['Object'] for obj in items)
        if germany:
            # Keep the original column 37 buffer. Sparse masks are fine for training.
            if int(key.split('_')[-2]) >= 37 or not (counts['Building'] or counts['Road']):
                continue
        elif counts['Building'] < 4 or counts['Road'] < 3:
            continue
        extra.append(dict(key=key, post=mapping[key], region=region,
                          split='train_extra' if germany else 'fresh'))
    extra.sort(key=lambda r: hashlib.sha256(r['key'].encode()).digest())
    if germany:
        return extra
    # Take the next block in the original pilot's hash order, matching its size.
    size = sum(r['split'] == 'test' for r in pilot)
    if len(extra) < size:
        raise ValueError('Too few unused test tiles')
    return extra[:size]


def check_split(rows):
    for field in ('key', 'post'):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError('Repeated image: ' + field)
    for row in rows:
        split = row['split']
        if split in ('train', 'train_extra', 'validation'):
            col = int(row['key'].split('_')[-2])
            if row['region'] != 'Germany' or col == 37 or (col > 37) != (split == 'validation'):
                raise ValueError('Invalid German split')
        elif split not in ('test', 'fresh') or row['region'] != 'Louisiana-East':
            raise ValueError('Invalid test split')


def plan():
    pilot = json.loads(PILOT.read_text())
    rows = pilot.copy()
    for region in ('Germany', 'Louisiana-East'):
        rows.extend(extensions(pilot, region, *records(region)))
    check_split(rows)
    return rows


def main():
    rows = plan()
    RUN.mkdir(parents=True, exist_ok=True)
    path = RUN / 'manifest.json'
    if path.exists() and json.loads(path.read_text()) != rows:
        raise ValueError('Existing run has different inputs. Use a fresh checkout.')
    path.write_text(json.dumps(rows, indent=2) + '\n')
    print(Counter(r['split'] for r in rows), flush=True)
    needed = [r for r in rows if not (RAW / (r['key']+'.tif')).is_file()
              or not (RAW / r['post']).is_file()]
    with ThreadPoolExecutor(max_workers=7) as pool:
        list(pool.map(download, needed))
    print('All image pairs present:', len(rows))


if __name__ == '__main__':
    main()
