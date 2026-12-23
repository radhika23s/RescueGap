"""Two-stage CPU experiment. Fit on Germany, then score both locked models."""
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import torch
from torchvision.models import resnet34, ResNet34_Weights

from .data import records
from .evaluate import Tile, TASKS, threshold
from .phase3_data import RUN, check_split
from .prepare import load_images, masks, encode
from .train import Decoder, loss

PILOT_WEIGHTS = Path('checkpoints/resnet34-decoder.pt')
MANIFEST = RUN / 'manifest.json'
CACHE = RUN / 'arrays'
TUNED = RUN / 'tuned.pt'
LOCK = RUN / 'selection.json'
# These settings are fixed before scoring. Only German validation selects the epoch and cutoffs.
CONFIG = dict(seed=31, epochs=8, batch=5, threads=4, encoder_lr=0.00003, decoder_lr=0.0005,
              brightness=0.22, contrast=0.22, saturation=0.25, channel_gain=0.08)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def prepare_rows(rows, catalog):
    """Rebuild the pilot's pixel targets, including empty channels on sparse tiles."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for row in rows:
        path = CACHE / (row['key'] + '.npz')
        pair, bounds = load_images(row)
        targets = masks(catalog[row['key']])
        targets *= (pair.max(axis=1) > 0).all(axis=0)[None, None]
        np.savez(path, images=pair, bounds=bounds, targets=targets)


def read_sample(row):
    with np.load(CACHE / (row['key'] + '.npz')) as z:
        return torch.from_numpy(z['images']), torch.from_numpy(z['targets'])


def augment(images, targets):
    """Flip images and labels together. Jitter each acquisition's lighting separately."""
    axes = [d for d in (-1, -2) if random.random() < 0.5]
    x = images.flip(axes)
    valid = x.amax(2, keepdim=True) > 0

    def factors(name, channels=1):
        span = CONFIG[name]
        return torch.empty(*x.shape[:2], channels, 1, 1).uniform_(1-span, 1+span)

    grey = x.mean(dim=2, keepdim=True)
    x = grey + (x - grey) * factors('saturation')
    x = (x - 0.5) * factors('contrast') + 0.5
    x = x * factors('brightness') * factors('channel_gain', 3)
    return x.clamp(0, 1) * valid, targets.flip(axes)


def batches(samples, training):
    size = CONFIG['batch']
    for i in range(0, len(samples), size):
        images, targets = map(torch.stack, zip(*samples[i:i+size]))
        images = images.float() / 255
        if training:
            images, targets = augment(images, targets)
        yield images, *targets.float().unbind(1)


def network():
    enc = resnet34(weights=ResNet34_Weights.DEFAULT).eval().requires_grad_(False)
    dec = Decoder()
    dec.load_state_dict(torch.load(PILOT_WEIGHTS, weights_only=True, map_location='cpu'))
    return enc, dec


def forward(enc, dec, images):
    # Adjacent pre/post feature channels match the pilot's encode() ordering.
    x = images.flatten(0, 1)
    mean = x.new_tensor([.485, .456, .406])[None, :, None, None]
    std = x.new_tensor([.229, .224, .225])[None, :, None, None]
    x = ((x - mean) / std).contiguous(memory_format=torch.channels_last)
    x = enc.relu(enc.bn1(enc.conv1(x)))
    features = [x]
    x = enc.maxpool(x)
    for layer in (enc.layer1, enc.layer2, enc.layer3, enc.layer4):
        x = layer(x)
        features.append(x)
    return dec([f.reshape(len(images), -1, *f.shape[-2:]).contiguous(
        memory_format=torch.channels_last) for f in features])


def train(train_rows, val_rows):
    train_set, val_set = [list(map(read_sample, group)) for group in (train_rows, val_rows)]
    enc, dec = network()
    enc.to(memory_format=torch.channels_last)
    dec.to(memory_format=torch.channels_last)
    # Only unfreeze the last residual block. Keep running BatchNorm statistics fixed.
    block = enc.layer4[-1].requires_grad_(True)
    opt = torch.optim.AdamW([dict(params=block.parameters(), lr=CONFIG['encoder_lr']),
                             dict(params=dec.parameters(), lr=CONFIG['decoder_lr'])])
    history = []
    best = float('inf')
    for epoch in range(1, CONFIG['epochs'] + 1):
        dec.train()
        random.shuffle(train_set)
        errors = []
        for images, mask, y in batches(train_set, True):
            opt.zero_grad(set_to_none=True)
            objective = loss(forward(enc, dec, images), mask, y)
            if not torch.isfinite(objective):
                raise ArithmeticError('Non-finite loss')
            objective.backward()
            opt.step()
            errors.append(objective.item())
        dec.eval()
        with torch.no_grad():
            validation = [loss(forward(enc, dec, x), m, y).item()
                          for x, m, y in batches(val_set, False)]
        item = dict(epoch=epoch, training=float(np.mean(errors)),
                    validation=float(np.mean(validation)))
        history.append(item)
        print(item, flush=True)
        if item['validation'] < best:
            best = item['validation']
            torch.save(dict(block=block.state_dict(), decoder=dec.state_dict()), TUNED)
    return history


@torch.inference_mode()
def predict(rows, version):
    dest = RUN / version
    dest.mkdir(exist_ok=True)
    enc, dec = network()
    dec.eval()
    if version == 'new':
        state = torch.load(TUNED, weights_only=True, map_location='cpu')
        enc.layer4[-1].load_state_dict(state['block'])
        dec.load_state_dict(state['decoder'])
        enc.to(memory_format=torch.channels_last)
        dec.to(memory_format=torch.channels_last)
    elif version != 'old':
        raise ValueError(version)
    for row in rows:
        image, _ = read_sample(row)
        if version == 'old':
            # The original pilot rounded cached features to float16 before decoding.
            feats = encode(enc, image.numpy())
            logits = dec([f[None].float() for f in feats])
        else:
            logits = forward(enc, dec, image[None].float()/255)
        np.save(dest / (row['key']+'.npy'), logits[0].sigmoid().numpy())


def tiles(rows, catalog, version):
    return [Tile(r, catalog[r['key']], cache=CACHE, predictions=RUN/version) for r in rows]


def choose(validation):
    if not validation or any(t.row['region'] != 'Germany' or
                             t.row['split'] != 'validation' for t in validation):
        raise ValueError('Only German validation tiles may select thresholds')
    return {k: threshold(validation, k) for k in TASKS}


def fit(rows):
    if LOCK.exists():
        raise FileExistsError('Selection already frozen. Use a new checkout for another run.')
    catalog = records('Germany')[0]
    training = [r for r in rows if r['split'] in ('train', 'train_extra')]
    val = [r for r in rows if r['split'] == 'validation']
    print('Preparing German pairs', len(training), len(val), CONFIG, flush=True)
    prepare_rows(training + val, catalog)
    print('Training on Germany', flush=True)
    history = train(training, val)
    best = min(history, key=lambda i: i['validation'])
    thresholds = {}
    for version in ('old', 'new'):
        predict(val, version)
        thresholds[version] = choose(tiles(val, catalog, version))
    lock = dict(config=CONFIG, training=len(training), validation=len(val), history=history,
                selected_epoch=best['epoch'], thresholds=thresholds,
                manifest_sha256=digest(MANIFEST), old_sha256=digest(PILOT_WEIGHTS),
                new_sha256=digest(TUNED))
    write_json(LOCK, lock)
    print('Frozen before test', best, thresholds, flush=True)


def run_fit():
    torch.set_num_threads(CONFIG['threads'])
    random.seed(CONFIG['seed'])
    torch.manual_seed(CONFIG['seed'])
    rows = json.loads(MANIFEST.read_text())
    check_split(rows)
    fit(rows)


if __name__ == '__main__':
    run_fit()
