"""Check the figures shown in the published pilot against its saved data."""
from rescuegap.api import area, evaluation
from rescuegap.review import review


def test_dry_predictions_are_flood_errors_on_opening_tile():
    tile = area('2-18-60')
    eligible = {p['id']: p for f in tile['features']
                if (p := f['properties'])['kind'] == 'buildings' and p['eligible']}
    model = set(review(tile, 'predicted')['isolated'])
    reference = set(review(tile, 'reference')['isolated'])
    assert len(eligible) == 77
    assert reference == set(eligible)
    assert all(b['reference'] for b in eligible.values())  # All labelled flooded.
    assert len(model) == 41
    dry = {key for key in model if not eligible[key]['predicted']}
    assert len(dry) == 16
    assert dry <= reference
    assert len(reference - model) == 36


def test_louisiana_headline_from_confusion_counts():
    metrics = evaluation()['test']['metrics']
    graph, baseline = metrics['isolation'], metrics['flood_only']

    def f1(m):
        return 2 * m['tp'] / (2 * m['tp'] + m['fp'] + m['fn'])

    recall = graph['tp'] / (graph['tp'] + graph['fn'])
    assert f"{recall:.1%}" == f"{graph['recall']:.1%}" == '21.8%'
    assert f"{f1(graph):.1%}" == f"{graph['f1']:.1%}" == '31.8%'
    assert f"{f1(baseline):.1%}" == f"{baseline['f1']:.1%}" == '38.1%'
