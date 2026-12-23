"""Check saved experiment outputs with no training libraries or network needed."""
import hashlib
import json
from pathlib import Path

import pytest

from rescuegap.phase3_data import PILOT, check_split, extensions

SAVED = Path('examples/phase3')


def read(name):
    return json.loads((SAVED / name).read_text())


def test_split_and_version_lock():
    pilot = json.loads(PILOT.read_text())
    rows = read('manifest.json')
    check_split(rows)
    assert rows[:len(pilot)] == pilot
    extra = rows[len(pilot):]
    assert {r['split'] for r in extra} == {'fresh', 'train_extra'}
    assert sum(r['split'] == 'fresh' for r in rows) == sum(r['split'] == 'test' for r in pilot)
    lock = read('selection.json')
    assert lock['training'] == sum(r['split'].startswith('train') for r in rows)
    assert lock['validation'] == sum(r['split'] == 'validation' for r in rows)
    for name, doc in [('manifest', lock), ('selection', read('comparison.json'))]:
        assert hashlib.sha256((SAVED / (name+'.json')).read_bytes()).hexdigest() == doc[name+'_sha256']
    assert lock['selected_epoch'] == min(lock['history'], key=lambda e: e['validation'])['epoch']
    assert lock['thresholds']['old'] == json.loads(Path('examples/results.json').read_text())['thresholds']


def test_split_guard_rejects_leaks():
    train = dict(key='A_0_22_60', post='foo.tif', split='train', region='Germany')
    for invalid in [dict(train, key='B_0_37_60'), dict(train, region='Louisiana-East'),
                    dict(train, split='validation'), dict(train, key='B_0_38_60')]:
        with pytest.raises(ValueError):
            check_split([invalid])
    with pytest.raises(ValueError):
        check_split([train, dict(train, key='C_0_30_60')])


def test_extension_does_not_need_flood_values():
    # Object types suffice. Test a sparse training tile and a block of new test IDs.
    road = [{'Object': 'Road'}]
    dense = road * 3 + [{'Object': 'Building'}] * 4
    pilot = [dict(key='old', post='used', region='Louisiana-East', split='test')]
    mapping = {'A_0_20_60':'one', 'A_0_37_60':'buffer', 'old':'used', 'new':'two',
               'also_new':'three', 'duplicate':'used'}
    train = extensions(pilot, 'Germany', {'A_0_20_60':road, 'A_0_37_60':dense}, mapping)
    assert [r['key'] for r in train] == ['A_0_20_60']
    objs = {k:dense for k in ('old', 'new', 'also_new', 'duplicate')}
    fresh = extensions(pilot, 'Louisiana-East', objs, mapping)
    assert fresh == extensions(pilot, 'Louisiana-East', dict(reversed(list(objs.items()))), mapping)
    assert len(fresh) == 1 and fresh[0]['key'] in ('new', 'also_new')


@pytest.mark.parametrize('split', ['validation', 'test', 'fresh'])
def test_paired_metrics(split):
    pair = read('comparison.json')[split]
    keys = {r['key'] for r in read('manifest.json') if r['split'] == split}
    for data in pair.values():
        assert set(data['per_tile']) == keys
        assert data['tiles'] == len(keys)
        assert data['eligible'] == sum(t['eligible'] for t in data['per_tile'].values())
        m = data['metrics']['isolation']
        for k in ('tp','fp','fn'):
            assert m[k] == sum(t[k] for t in data['per_tile'].values())
        tp, fp, fn = m['tp'], m['fp'], m['fn']
        assert data['isolated'] == tp + fn
        assert m['recall'] == round(tp/(tp+fn), 5)
        assert m['f1'] == round(2*tp/(2*tp+fp+fn), 5)
    for key in keys:
        a,b = [pair[version]['per_tile'][key] for version in ('old','new')]
        assert (a['eligible'], a['tp']+a['fn']) == (b['eligible'], b['tp']+b['fn'])
    if split != 'fresh':
        pilot = json.loads(Path('examples/results.json').read_text())[split]
        assert pair['old']['metrics']['isolation'] == pilot['metrics']['isolation']


def test_restore_exact_checkpoint_and_preserve_other_runs(tmp_path):
    from rescuegap.phase3_restore import restore

    (tmp_path / 'manifest.json').write_bytes((SAVED / 'manifest.json').read_bytes())
    restore(tmp_path)
    weights = tmp_path / 'tuned.pt'
    assert hashlib.sha256(weights.read_bytes()).hexdigest() == read('selection.json')['new_sha256']
    assert (tmp_path / 'selection.json').read_bytes() == (SAVED / 'selection.json').read_bytes()
    weights.write_bytes(b'other experiment')
    with pytest.raises(FileExistsError):
        restore(tmp_path)
    assert weights.read_bytes() == b'other experiment'
