from rescuegap.graph import Access


def test_no_false_loss_for_unmapped_or_already_unreachable_buildings():
    g = Access({'road': (0, 1), 'island': (2, 3)},
               {'a': 'road', 'b': 'island', 'c': None}, {0})
    assert g.before == {'a'}
    assert g.isolated({'road', 'island'}) == {'a'}
    assert not g.isolated(set())


def test_alternative_exit_preserves_access():
    g = Access({'a': (0, 1), 'b': (1, 2), 'c': (2, 3)}, {'B': 'b'}, {0, 3})
    assert g.isolated({'a'}) == set()
    assert g.isolated({'a', 'c'}) == {'B'}
    assert g.isolated({'b'}) == {'B'}


def test_two_repairs_needed():
    g = Access({'a': (0, 1), 'b': (1, 2), 'c': (2, 3)}, {'B': 'c'}, {0})
    rank = g.rank({'a', 'b'})
    assert [i['count'] for i in rank['singles']] == [0, 0]
    assert rank['pairs'] == [{'roads': ['a', 'b'], 'count': 1, 'buildings': ['B'], 'extra': 1}]


def test_parallel_roads_and_no_double_count():
    g = Access({'a': (0, 1), 'b': (0, 1), 'c': (1, 2)}, {'B': 'c'}, {0})
    assert not g.isolated({'a'})
    assert g.compare({'a', 'b'}, {'a', 'b'}, {'a': 8, 'b': 1})['ranked'] == 1
    assert g.rank({'a', 'b'})['pairs'] == []


def test_no_exits_and_false_positive_reopening():
    g = Access({'a': (0, 1)}, {'B': 'a'}, set())
    assert not g.isolated({'a'})
    g = Access({'a': (0, 1), 'b': (1, 2)}, {'B': 'b'}, {0})
    assert g.compare({'b'}, {'a'}, {'b': 5})['ranked'] == 0
