"""Small CPU tests. No downloads or training are required."""
from types import SimpleNamespace

import pytest

torch = pytest.importorskip('torch')
pytest.importorskip('torchvision')
pytest.importorskip('rasterio')
pytest.importorskip('shapely')
pytest.importorskip('pyproj')
from rescuegap import phase3


@pytest.mark.parametrize('region, split', [
    ('Louisiana-East', 'test'), ('Louisiana-East', 'fresh'),
    ('Louisiana-East', 'validation'), ('Germany', 'train'),
    ('Germany', 'train_extra')
])
def test_threshold_guard(region, split):
    fake = SimpleNamespace(row=dict(region=region, split=split))
    with pytest.raises(ValueError, match='German validation'):
        phase3.choose([fake])


def test_augmentation_keeps_geometry_and_zero_background_aligned(monkeypatch):
    monkeypatch.setattr(phase3.random, 'random', lambda: 0.0)
    x = torch.zeros(2, 2, 3, 6, 8)
    y = torch.zeros(2, 2, 2, 6, 8)
    x[..., 2, 1] = 0.8
    y[..., 2, 1] = 1
    rgb, masks = phase3.augment(x, y)
    assert torch.equal(masks, y.flip((-1, -2)))
    assert torch.equal(rgb.amax(2) > 0, masks[:, 0] > 0)
    assert rgb.min() >= 0 and rgb.max() <= 1


def test_sparse_tile_has_no_loss_gradient_outside_its_mask():
    logits = torch.zeros(1, 2, 4, 4, requires_grad=True)
    mask = torch.zeros_like(logits)
    mask[:, 0, :2] = 1
    phase3.loss(logits, mask, mask).backward()
    assert logits.grad[mask == 0].count_nonzero() == 0
    assert logits.grad[mask > 0].abs().sum() > 0
