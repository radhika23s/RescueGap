"""Reproducible SpaceNet 8 pilot. The sample rule never uses flood status."""
import csv
import hashlib
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

RAW = Path('work/raw')
BASE = 'https://spacenet-dataset.s3.amazonaws.com/spacenet/SN8_floods/'
REGIONS = ('Germany', 'Louisiana-East')


def fetch(region, name):
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / Path(name).name
    if path.is_file():
        return path
    for attempt in range(4):
        try:
            with urlopen(f'{BASE}{region}_Training_Public/{name}', timeout=70) as src:
                body = src.read()
                if len(body) < 100 or (name.endswith('.tif') and body[:2] not in (b'II', b'MM')):
                    raise ValueError(f'Invalid file {name}')
                if 'Content-Length' in src.headers and len(body) != int(src.headers['Content-Length']):
                    raise ValueError(f'Incomplete file {name}')
            tmp = path.with_suffix(path.suffix + '.part')
            tmp.write_bytes(body)
            tmp.replace(path)
            return path
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def records(region):
    prefix = region + '_Training_Public_'
    rows = defaultdict(list)
    with fetch(region, prefix + 'reference.csv').open() as file:
        for obj in csv.DictReader(file):
            if 'EMPTY' not in obj['Wkt_Pix'] and obj['Flooded'] in ('True', 'False'):
                rows[obj['ImageId']].append(obj)
    with fetch(region, prefix + 'label_image_mapping.csv').open() as file:
        mapping = {Path(row['pre-event image']).stem: row['post-event image 1']
                   for row in csv.DictReader(file)}
    return rows, mapping


def select():
    selected = []
    for region in REGIONS:
        rows, mapping = records(region)
        candidates = []
        for key, objs in rows.items():
            b = sum(obj['Object'] == 'Building' for obj in objs)
            if b < 4 or len(objs) - b < 3 or not mapping.get(key):
                continue
            col = int(key.split('_')[-2])
            split = 'test'
            if region == 'Germany':
                if col == 37:
                    continue
                split = 'train' if col < 37 else 'validation'
            candidates.append(dict(region=region, key=key, split=split, post=mapping[key]))
        candidates.sort(key=lambda x: hashlib.sha256(x['key'].encode()).digest())
        selected.extend(candidates if region == 'Germany' else candidates[:64])
    return selected


def download(row):
    region, key = row['region'], row['key']
    fetch(region, 'PRE-event/' + key + '.tif')
    fetch(region, 'POST-event/' + row['post'])
    print(row['split'], key, flush=True)


if __name__ == '__main__':
    manifest = select()
    Path('work/manifest.json').write_text(json.dumps(manifest, indent=2))
    print(f'{len(manifest)} pairs', flush=True)
    with ThreadPoolExecutor(max_workers=7) as pool:
        list(pool.map(download, manifest))
