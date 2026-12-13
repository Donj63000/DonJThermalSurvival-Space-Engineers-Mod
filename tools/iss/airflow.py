"""Je dimensionne les deux bancs de gaz et les circuits de chaque compartiment."""
from collections import defaultdict, deque, Counter


def two_routes(ducts, adjacent, banks, end):
    """Deux chemins minimisant la somme des longueurs, sans jonction intermédiaire commune.

    Je sépare l’entrée et la sortie de chaque cellule de convoyeur. Une unité
    de débit par cellule suffit à imposer la disjonction. Le second passage peut
    déplacer le premier trajet grâce aux arcs inverses du réseau résiduel.
    """
    cap, cost = {}, {}
    adj = defaultdict(list)

    def edge(a, b, weight=0):
        adj[a].append(b)
        adj[b].append(a)
        cap[a,b], cap[b,a] = 1, 0
        cost[a,b], cost[b,a] = weight, -weight

    for p in sorted(ducts):
        if p == end:
            continue
        edge((p,0), (p,1))
        for q in adjacent(p):
            if q in ducts:
                edge((p,1), (q,0), 1)
    for bank, taps in banks.items():
        edge('source', bank)
        for t in taps:
            edge(bank, (t,0))

    dest = (end,0)
    for _ in range(2):
        queue = deque(['source'])
        waiting = {'source'}
        dist = {'source': 0}
        prev = {}
        while queue:
            u = queue.popleft()
            waiting.remove(u)
            for v in adj[u]:
                d = dist[u] + cost[u,v]
                if not cap[u,v] or d >= dist.get(v, float('inf')):
                    continue
                prev[v], dist[v] = u, d
                if v not in waiting:
                    queue.append(v)
                    waiting.add(v)
        if dest not in prev:
            raise ValueError(f'Deux arrivées indépendantes impossibles vers {end}')
        v = dest
        while v != 'source':
            u = prev[v]
            cap[u,v] -= 1
            cap[v,u] += 1
            v = u

    routes = {}
    for bank, taps in banks.items():
        p = next(p for p in taps if cap[bank, (p,0)] == 0)
        trace = [p]
        while p != end:
            p = next(q for q in adjacent(p)
                     if q in ducts and not cap[(p,1), (q,0)])
            assert p not in trace
            trace.append(p)
        routes[bank] = trace
    return routes


def orientation(a, b):
    i = next(i for i in range(3) if a[i] != b[i])
    return ('+' if b[i] > a[i] else '-') + 'XYZ'[i]


def design(g):
    # Je garde un modèle unique pour les coupes, le PDF et les exports.
    banks = {'A': [], 'B': []}
    ends = []
    for k, entries in g.nodes.items():
        m = g.M[k]
        for obj in entries:
            p, label = obj['pos'], obj['item']
            tap = m['tap'] if label == 'Évent' else obj.get('tap')
            if tap is None:
                continue
            ends.append(dict(zone=k, objet=label, pos=p, jonction=tap,
                             sens=orientation(p,tap)))
            if label.startswith('O2 '):
                banks['A' if k=='T' else 'B'].append(tap)
    for num,(k,p,s) in enumerate(g.ports,1):
        tap = g.shift(p, 'XYZ'.index(s[1]), -1 if s[0]=='+' else 1)
        ends.append(dict(zone=k, objet='Connecteur A'+str(num), pos=p, jonction=tap,
                         sens=orientation(p,tap)))
    # À portes fermées, chaque découpe du parent reste de son côté de la porte.
    volume = g.free - {row[3] for row in g.doors}
    zones = {}
    for k,m in g.M.items():
        cells = g.flood(m['flow'],volume)
        assert cells == {p for p in volume if g.owner[p]==k}
        routes = two_routes(g.ducts, g.neighbors, banks, m['tap'])
        zones[k] = dict(cellules=len(cells), oxygene_L=len(cells)*15.625,
                        soufflage=orientation(m['vent'],m['flow']), trajets=routes,
                        sas=k in g.outer, jonctions=sum(g.owner[p]==k for p in g.ducts))
    counts = Counter(p for row in ends for p in [row['jonction']])
    links = []
    for p in sorted(g.ducts):
        directions = [orientation(p,q) for q in g.neighbors(p) if q in g.ducts]
        links.append(dict(position=p, zone=g.owner[p], faces=directions,
                          appareils=counts[p], origine='R01' if p in g.base_ducts else 'R02'))
    return dict(bancs=banks, zones=zones, raccords=ends, distribution=links,
                litres_par_cellule=15.625, oxygene_L=400000, hydrogene_L=2000000,
                cible_O2_L=320000, cible_H2_L=1000000, capacite_batteries_MWh=36)


def export(g, r):
    # Un pas fait 2,50 m entre centres de jonctions. Les appareils sont cotés séparément.
    g.table('ISS-circuits', [['Destination','Banc','Pas','X','Y','Z','Traversée','Vers']] +
            [[k,b,i,*p,g.owner[p],orientation(p,route[i+1]) if i+1<len(route) else 'Évent '+k]
             for k,z in r['zones'].items() for b,route in z['trajets'].items()
             for i,p in enumerate(route)])
    g.table('ISS-raccords',[['Zone','Objet','X','Y','Z','Vers jonction','J X','J Y','J Z']] +
            [[e['zone'],e['objet'],*e['pos'],e['sens'],*e['jonction']] for e in r['raccords']])
    g.table('ISS-conduites',[['Zone','X','Y','Z','Faces vers jonctions voisines','Raccords','Révision']] +
            [[p['zone'],*p['position'],' '.join(p['faces']),p['appareils'],p['origine']]
             for p in r['distribution']])

