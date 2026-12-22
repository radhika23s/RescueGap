"""Warp both acquisitions onto one grid and cache the frozen encoder features."""
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import reproject, Resampling
from affine import Affine
from shapely import from_wkt
import torch
from torchvision.models import resnet34, ResNet34_Weights

from .data import RAW, REGIONS, records

CACHE = Path("work/cache")
SIZE = 256


def load_images(entry):
    with rasterio.open(RAW / (entry['key'] + '.tif')) as pre:
        grid = pre.transform * Affine.scale(pre.width / SIZE, pre.height / SIZE)
        assert pre.width == pre.height == 1300 and pre.crs.to_epsg() == 4326
        before = pre.read([1, 2, 3], out_shape=(3, SIZE, SIZE), resampling=Resampling.bilinear)
        after = np.zeros_like(before)
        with rasterio.open(RAW / entry['post']) as post:
            reproject(rasterio.band(post, [1, 2, 3]), after, dst_crs=pre.crs,
                      dst_transform=grid, resampling=Resampling.bilinear)
        return np.stack([before, after]), np.array(pre.bounds)


def masks(objs):
    """Separate binary support and flood target per task. Resolve overlaps by union."""
    result = []
    for kind in ['Road', 'Building']:
        shapes = [(from_wkt(o['Wkt_Pix']), int(o['Flooded'] == 'True'))
                  for o in objs if o['Object'] == kind]
        if kind == 'Road':
            shapes = [(s.buffer(5), v) for s, v in shapes]
        def burn(only_positive):
            geom = [s for s, y in shapes if y or not only_positive]
            if not geom:
                return np.zeros((SIZE, SIZE), dtype='uint8')
            return rasterize(geom, out_shape=(SIZE, SIZE), all_touched=True,
                             transform=Affine.scale(1300 / SIZE), dtype='uint8')
        result.append([burn(False), burn(True)])
    return np.array(result).transpose(1, 0, 2, 3)


def encode(model, pair):
    x = torch.from_numpy(pair).float() / 255
    x = (x - torch.tensor([.485, .456, .406])[None, :, None, None]) / torch.tensor(
        [.229, .224, .225])[None, :, None, None]
    x = model.relu(model.bn1(model.conv1(x)))
    features = [x]
    x = model.maxpool(x)
    for layer in (model.layer1, model.layer2, model.layer3, model.layer4):
        x = layer(x)
        features.append(x)
    return [f.flatten(0, 1).half().clone() for f in features]


@torch.inference_mode()
def prepare():
    torch.set_num_threads(4)
    CACHE.mkdir(parents=True, exist_ok=True)
    encoder = resnet34(weights=ResNet34_Weights.DEFAULT).eval()
    catalog = {region: records(region)[0] for region in REGIONS}
    for row in json.loads(Path('work/manifest.json').read_text()):
        key = row['key']
        if (CACHE / (key + '.pt')).exists():
            continue
        pair, bounds = load_images(row)
        targets = masks(catalog[row['region']][key])
        valid = (pair.max(axis=1) > 0).all(axis=0)
        targets *= valid[None, None]
        np.savez(CACHE / (key + '.npz'), targets=targets, bounds=bounds, images=pair)
        tmp = CACHE / (key + '.tmp')
        torch.save(encode(encoder, pair), tmp)
        tmp.replace(CACHE / (key + '.pt'))
        print(key, flush=True)


if __name__ == '__main__':
    prepare()
