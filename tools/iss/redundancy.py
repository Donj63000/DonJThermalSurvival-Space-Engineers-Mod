"""Je ferme les branches du réseau sur elles-mêmes sans percer les cloisons."""
from collections import deque


def cuts(points, adjacent):
    """Points d’articulation d’un réseau connexe, selon Tarjan."""
    via = {}
    low = {}
    pivots = set()

    def visit(p, prev):
        via[p] = low[p] = len(via)
        children = 0
        for q in adjacent(p):
            if q not in points or q == prev:
                continue
            if q in via:
                low[p] = min(low[p], via[q])
                continue
            visit(q, p)
            children += 1
            low[p] = min(low[p], low[q])
            if prev is not None and low[q] >= via[p]:
                pivots.add(p)
        if prev is None and children > 1:
            pivots.add(p)

    visit(min(points), None)
    if len(via) != len(points):
        raise ValueError("Le réseau initial n’est pas connexe.")
    return pivots


def bypass(left, right, allowed, adjacent):
    """Trajet le plus court entre deux ensembles dans l’enveloppe autorisée."""
    queue = deque(sorted(left))
    seen = dict.fromkeys(left)
    while queue:
        p = queue.popleft()
        if p in right:
            result = []
            while p is not None:
                result.append(p)
                p = seen[p]
            return result
        for q in adjacent(p):
            if q in allowed and q not in seen:
                queue.append(q)
                seen[q] = p
    raise ValueError("Aucun contournement dans les parois autorisées.")


def loop(main, allowed, adjacent, flood):
    """Je privilégie les maillons proches des extrémités, puis simplifie les détours."""
    nodes = set(main)
    while True:
        pivots = cuts(nodes, adjacent)
        if not pivots:
            break
        # Un pivot relie au moins deux composantes sans lui. Relier ces
        # composantes réduit le nombre de découpes encore nécessaires.
        pivot = min(pivots, key=lambda p: (sum(q in pivots for q in adjacent(p)), p))
        remaining = nodes - {pivot}
        first = flood(min(remaining), remaining)
        nodes.update(bypass(first, remaining - first, allowed - {pivot}, adjacent))

    for p in sorted(nodes - main):
        if sum(q in nodes for q in adjacent(p)) < 3:
            continue
        if not cuts(nodes - {p}, adjacent):
            nodes.remove(p)
    return nodes

