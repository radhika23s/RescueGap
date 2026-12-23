"""Reassemble and verify the published checkpoint without training again."""
import hashlib
import json
from pathlib import Path

from .phase3_data import RUN

SAVED = Path('examples/phase3')
PARTS = (Path('checkpoints/phase3.pt.001'), Path('checkpoints/phase3.pt.002'))


def restore(dest):
    selection = (SAVED / 'selection.json').read_bytes()
    lock = json.loads(selection)
    manifest = dest / 'manifest.json'
    if not manifest.exists():
        raise FileNotFoundError('Run python -m rescuegap.phase3_data first.')
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != lock['manifest_sha256']:
        raise ValueError('Image manifest does not match this experiment')
    data = b''.join(p.read_bytes() for p in PARTS)
    if hashlib.sha256(data).hexdigest() != lock['new_sha256']:
        raise ValueError('Checkpoint is incomplete or damaged')
    outputs = {dest/'tuned.pt': data, dest/'selection.json': selection}
    for path, content in outputs.items():
        if path.exists() and path.read_bytes() != content:
            raise FileExistsError(f'Use a new checkout to preserve {path}')
    for path, content in outputs.items():
        if not path.exists():
            path.write_bytes(content)
    print('Verified published weights and selection in', dest)


if __name__ == '__main__':
    restore(RUN)
