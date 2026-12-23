"""Undirected road access. Frontage must be open to use a building's snapped edge."""
from itertools import combinations
from random import Random
import networkx as nx


class Access:
    def __init__(self, edges, frontage, exits):
        self.edges = edges  # segment ID -> (node, node)
        self.frontage = frontage  # building ID -> segment ID, or None
        self.exits = set(exits)
        self.graph = nx.MultiGraph()
        for key, (u, v) in edges.items():
            self.graph.add_edge(u, v, key=key)
        self.before = self.reachable(set())

    def reachable(self, blocked):
        """Traverse from all destinations. Distinct segment IDs preserve parallel roads."""
        visited = self.exits & set(self.graph)
        stack = list(visited)
        while stack:
            u = stack.pop()
            for v, parallel in self.graph[u].items():
                if v not in visited and any(e not in blocked for e in parallel):
                    visited.add(v)
                    stack.append(v)
        return {b for b, edge in self.frontage.items()
                if edge in self.edges and edge not in blocked and self.edges[edge][0] in visited}

    def isolated(self, blocked):
        return self.before - self.reachable(blocked)

    def rank(self, blocked, pairs=True):
        """Report unique gains over the same baseline. Keep only synergistic pairs."""
        blocked = set(blocked)
        lost = self.isolated(blocked)

        def gains(roads):
            return lost & self.reachable(blocked.difference(roads))

        def item(ids, gain):
            return dict(roads=list(ids), count=len(gain), buildings=sorted(gain))

        single = {r: gains([r]) for r in sorted(blocked)}
        singles = [item([r], v) for r, v in single.items()]
        together = []
        if pairs and lost:
            for u, v in combinations(single, 2):
                joint = gains([u, v])
                extra = joint - single[u] - single[v]
                if extra:
                    together.append(dict(**item([u, v], joint), extra=len(extra)))
        return dict(singles=sorted(singles, key=lambda g: (-g['count'], g['roads'])),
                    pairs=sorted(together, key=lambda g: (-g['count'], g['roads'])))

    def compare(self, predicted, reference, lengths, k=5, repeats=100):
        """Simulate inspecting the same predicted candidates on the reference graph."""
        order = self.rank(predicted, pairs=False)['singles']
        choices = [item['roads'][0] for item in order]
        lost = self.isolated(reference)

        def recovered(ids):
            return len(lost & self.reachable(reference.difference(ids[:k])))

        rng = Random(19)
        random_score = sum(recovered(rng.sample(choices, len(choices)))
                           for _ in range(repeats)) / repeats
        return dict(ranked=recovered(choices), random=round(random_score, 3),
                    longest=recovered(sorted(choices, key=lambda r: -lengths[r])))
