"""Train a lightweight U-Net decoder on a cached, shared ResNet-34 feature pyramid."""
import argparse
import json
import random
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from .prepare import CACHE, SIZE

OUT = Path('work/predictions')


class Decoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.squeeze = nn.ModuleList([
            nn.Sequential(nn.Conv2d(c, 16, 1, bias=False), nn.BatchNorm2d(16), nn.ReLU())
            for c in (1024, 512, 256, 128, 128)
        ])
        self.fuse = nn.ModuleList([
            nn.Sequential(nn.Conv2d(32, 16, 3, padding=1, bias=False), nn.BatchNorm2d(16),
                          nn.ReLU(), nn.Dropout2d(.08)) for _ in range(4)
        ])
        self.head = nn.Conv2d(16, 2, 1)

    def forward(self, feats):
        x = self.squeeze[0](feats[-1])
        for block, reduce, feat in zip(self.fuse, self.squeeze[1:], feats[-2::-1]):
            up = F.interpolate(x, scale_factor=2, mode='bilinear', align_corners=False)
            x = block(torch.cat([up, reduce(feat)], dim=1))
        return F.interpolate(self.head(x), size=(SIZE, SIZE), mode='bilinear', align_corners=False)


def samples(keys):
    for k in keys:
        z = np.load(CACHE / (k + '.npz'))
        yield (k, torch.load(CACHE / (k + '.pt'), weights_only=True),
               torch.from_numpy(z['targets']))


def batches(data, train=False, size=5):
    for i in range(0, len(data), size):
        keys, features, targets = zip(*data[i:i + size])
        axes = [d for d in [-1, -2] if train and random.random() < .5]
        feats = [torch.stack(f).float().flip(axes) for f in zip(*features)]
        y = torch.stack(targets).float().flip(axes)
        yield keys, feats, y[:, 0], y[:, 1]


def loss(logits, mask, y):
    bce = F.binary_cross_entropy_with_logits(logits, y, reduction='none')
    bce = (bce * mask).sum() / mask.sum().clamp_min(1)
    p = logits.sigmoid() * mask
    axes = (0, 2, 3)
    dice = (2 * (p * y).sum(axes) + 1) / (p.sum(axes) + y.sum(axes) + 1)
    return bce + 1 - dice.mean()


def run(epochs=14, predict_only=False, checkpoint=None):
    torch.manual_seed(31)
    torch.set_num_threads(4)
    random.seed(31)
    rows = json.loads(Path('work/manifest.json').read_text())
    model = Decoder()
    saved = Path('work/decoder.pt')
    if predict_only:
        saved = checkpoint or Path('checkpoints/resnet34-decoder.pt')
    elif checkpoint:
        raise ValueError('--checkpoint requires --predict-only')
    if not predict_only:
        train = list(samples(r['key'] for r in rows if r['split'] == 'train'))
        validation = list(samples(r['key'] for r in rows if r['split'] == 'validation'))
        optimizer = torch.optim.AdamW(model.parameters(), lr=.003)
        best, history = float('inf'), []
        for epoch in range(epochs):
            model.train()
            random.shuffle(train)
            losses = []
            for _, feats, mask, y in batches(train, True):
                optimizer.zero_grad()
                objective = loss(model(feats), mask, y)
                objective.backward()
                optimizer.step()
                losses.append(objective.item())
            model.eval()
            with torch.no_grad():
                val = np.mean([loss(model(f), m, y).item() for _, f, m, y in batches(validation)])
            record = dict(epoch=epoch + 1, training=float(np.mean(losses)), validation=float(val))
            history.append(record)
            print(record, flush=True)
            if val < best:
                best = val
                torch.save(model.state_dict(), saved)
        Path('work/history.json').write_text(json.dumps(history, indent=2))
    model.load_state_dict(torch.load(saved, weights_only=True))
    model.eval()
    OUT.mkdir(parents=True, exist_ok=True)
    with torch.no_grad():
        for key, feat, _ in samples(r['key'] for r in rows if r['split'] != 'train'):
            p = model([x[None].float() for x in feat])[0].sigmoid().numpy()
            np.save(OUT / (key + '.npy'), p)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs', type=int, default=14)
    parser.add_argument('--predict-only', action='store_true')
    parser.add_argument('--checkpoint', type=Path, help='Decoder weights for prediction')
    run(**vars(parser.parse_args()))
