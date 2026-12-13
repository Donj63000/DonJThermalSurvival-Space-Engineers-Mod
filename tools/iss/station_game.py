"""Construction de la grille fixe de l’ISS à partir des cotes R04, en cellules de 2,50 m."""
from itertools import product


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def opposite(v):
    return tuple(-n for n in v)


def plus(a, b):
    return tuple(i + j for i, j in zip(a, b))


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y*k - z*j, z*i - x*k, x*j - y*i


SE_DIRECTION = {X: 'Right', Y: 'Up', Z: 'Backward',
                opposite(X): 'Left', opposite(Y): 'Down', opposite(Z): 'Forward'}
AXIS = dict(zip('XYZ', (X, Y, Z)))
SIZES = {
    'AirtightHangarDoor': (1, 3, 1),
    'LargeBlockSolarPanel': (4, 2, 1),
    'LargeBlockAlgaeFarm': (3, 1, 1),
    'OxygenGenerator': (1, 2, 1),
    'OxygenTank': (1, 2, 1),
    'LargeHydrogenTankSmall': (1, 2, 1),
}
ARMOR = 'LargeBlockArmorBlock'
CARGO = 'LargeBlockSmallContainer'
DOOR = 'LargeBlockSlideDoor'


def vector(label):
    a = AXIS[label[1]]
    return a if label[0] == '+' else opposite(a)


def box(lo, hi):
    return product(*(range(a, b + 1) for a, b in zip(lo, hi)))


def normal(volume, p):
    """Je recherche la normale d’une face, hors des arêtes du volume."""
    for i, axis in enumerate((X, Y, Z)):
        if p[i] == volume['lo'][i]:
            return opposite(axis)
        if p[i] == volume['hi'][i]:
            return axis
    raise ValueError(f'Pas de face en {p}')


def footprint(sub, pos, front, up):
    # SE exprime Min dans le repère de la grille, même pour les blocs retournés.
    size = SIZES.get(sub, (1, 1, 1))
    axes = cross(front, up), up, opposite(front)
    span = [sum(abs(v[i])*s for v, s in zip(axes, size)) for i in range(3)]
    return box(pos, [p + n - 1 for p, n in zip(pos, span)])


class Grid:
    def __init__(self):
        self.blocks = []
        self.cells = {}

    def add(self, sub, pos, front=Y, up=None, name='', color='white', role=None):
        pos = tuple(pos)
        if up is None:
            up = Y if front[2] else Z
        if front not in SE_DIRECTION or up not in SE_DIRECTION or cross(front, up) not in SE_DIRECTION:
            raise ValueError(f'Orientation invalide de {sub} en {pos}')
        b = dict(sub=sub, pos=pos, f=SE_DIRECTION[front], u=SE_DIRECTION[up],
                 name=name, color=color)
        if role:
            b['role'] = role
        for p in footprint(sub, pos, front, up):
            if p in self.cells:
                raise ValueError(f'Collision en {p} entre {self.cells[p]} et {b}')
            self.cells[p] = sub
        self.blocks.append(b)


def services(g, d):
    # Les tubes traversent la coque. Les jonctions pleines assurent son étanchéité.
    pts = d['jonctions'] + d['extensions']['conduites']
    for p in pts:
        g.add('LargeBlockConveyor', p, color='white')
    for i, (k, p, face) in enumerate(d['connecteurs'], 1):
        g.add('Connector', p, vector(face), name=f'ISS A{i} | {d["modules"][k]["name"]}', color='gold')

    # Quatre socles de Leonardo accessibles depuis l’allée. Les fermes raccordent
    # leur prise du dessous à la ligne du flanc correspondant. La cuisine est manuelle.
    for x, y in [(-9, 5), (-8, 5), (-8, 4), (-6, 4), (-5, 4), (-6, 7), (-5, 7), (-5, 6)]:
        g.add('LargeBlockConveyor', (x, y, -1), color='grey')
    for x, y, role, label in [
        (-8, 4, 'Wheatfarm', 'Blé'), (-8, 5, 'CustomKitchen', 'Cuisine'),
        (-6, 4, 'ShroomFarmT2', 'Champignons'), (-6, 7, 'Composter', 'Compost')]:
        g.add(CARGO, (x, y, 0), X if x == -8 else opposite(X),
              name='ISS Leonardo | ' + label, role=role, color='green')

    # La prise de l’assembleur est devant, celle de la ferme à son extrémité droite.
    g.add('BasicAssembler', (-1, 6, 0), opposite(X), name='ISS Destiny | Atelier', color='grey')
    g.add('LargeBlockConveyor', (2, 0, 3))
    g.add('LargeBlockAlgaeFarm', (3, 0, 3), Z, Y, name='ISS Quest | Algues', color='green')


def equipment(g, d):
    pilots = {tuple(o['pos']) for o in d['extensions']['postes']}
    for k, entries in d['equipements'].items():
        m = d['modules'][k]
        for obj in entries:
            p, label = tuple(obj['pos']), obj['item']
            name = 'ISS ' + m['name'] + ' | ' + label
            inward = next((opposite(a) if p[i] > m['center'][i] else a
                           for i, a in enumerate((X, Y, Z))
                           if m['axis'] != 'XYZ'[i] and p[i] != m['center'][i]), Y)
            if label == 'Évent':
                g.add('AirVent', p, plus(m['flow'], opposite(p)), name=name, color='blue')
            elif label.startswith('Lit '):
                g.add('LargeBlockBedFree', p, Y, name=name, color='blue')
            elif obj['size'] == [1, 1, 2]:
                kind = {'Générateur': 'OxygenGenerator', 'H2': 'LargeHydrogenTankSmall'}.get(label, 'OxygenTank')
                g.add(kind, p, inward, Z, name=name, color='gold' if label == 'H2' else 'blue')
            elif label.startswith('Survie'):
                # Deux raccordements latéraux X pour le kit natif.
                g.add('SurvivalKitLarge', p, Y, Z, name=name, color='red')
            elif p in pilots:
                g.add('LargeBlockCockpitSeat', p, X, name=name, role='pilot', color='blue')
            elif label == 'Repas':
                g.add('FoodProcessor', p, Y, Z, name=name, color='green')
            elif label in ('Commande', 'Pupitre', 'ERA', 'Exercice'):
                g.add('PassengerSeatLarge', p, inward, name=name, color='grey')
            elif label in ('Sciences', 'Biologie', 'Physique'):
                # Le panneau se fixe par sa face Front contre la paroi.
                g.add('LargeLCDPanel', p, opposite(inward), name=name, color='blue')
            else:
                role = 'ice' if label.startswith('Glace') else 'pantry' if label == 'Vivres' else None
                g.add(CARGO, p, inward, name=name, role=role, color='gold' if role else 'white')


def bulkheads(g, d):
    for a, b, _, p, face in d['liaisons']:
        label = 'ISS | ' + d['modules'][a]['name'] + ' ↔ ' + d['modules'][b]['name']
        g.add(DOOR, p, vector(face), name=label, color='blue')
    for k, p in d['issues'].items():
        m = d['modules'][k]
        g.add(DOOR, p, normal(m, p), name='ISS | EVA ' + m['name'], color='orange')
    # Le vitrage plat est étanche du côté Right, ici orienté vers le vide.
    for p in d['vitres']:
        right = normal(d['modules']['V'], p)
        up = Y if right[2] else Z
        g.add('Window1x1Flat', p, cross(up, right), up, color='grey')


def hangar(g, h):
    k = h['id']
    outward = vector(h['direction'])
    prefix = 'ISS ' + k + ' | '
    for key, role, label in [('porte', 'inner', 'Porte station'), ('entree', 'outer', 'Porte baie')]:
        g.add(DOOR, h[key], outward, name=prefix + label, color='orange', role=k + ':' + role)
    g.add('Connector', h['connecteur'], outward, name=prefix + h['nom'], role=k + ':dock', color='gold')
    for i, entry in enumerate(h['air'], 1):
        g.add('AirVent', entry['vent'], opposite(Z), name=prefix + f'Évent {i}',
              role=k + ':vent', color='blue')
    # Les bases des portes sont opposées. Une porte fermée occupe trois
    # cellules de hauteur, dont deux libérées à l’ouverture.
    for i, (x, y, z) in enumerate(h['portail'], 1):
        top = z == h['hi'][2]
        g.add('AirtightHangarDoor', (x, y, z - 2 if top else z), outward,
              Z if top else opposite(Z), prefix + f'Portail {i:02}', 'grey', k + ':port')
    for label, p in h['equipement']:
        sub, face, suffix = {
            'Contrôle du cycle': ('EventControllerLarge', outward, 'cycle'),
            'Feu intérieur': ('SmallLight', opposite(Z), 'lightIn'),
            'Feu extérieur': ('SmallLight', outward, 'lightOut'),
            'Détection du seuil': ('LargeBlockSensor', outward, 'sensor'),
            'Commande de secours': ('ButtonPanelLarge', outward, 'button'),
        }[label]
        g.add(sub, p, face, name=prefix + label, role=k + ':' + suffix, color='orange')


def lighting(g, m):
    # Les luminaires occupent seulement les angles intérieurs. Je réserve les
    # traversées, les axes verticaux ainsi que la cellule de soufflage de l’évent.
    axis = 'XYZ'.index(m['axis'])
    a, b = [i for i in range(3) if i != axis]
    count = 0
    for start in range(m['lo'][axis] + 1, m['hi'][axis], 4):
        end = min(start + 4, m['hi'][axis])
        for t, side in product(sorted(range(start, end), key=lambda t: abs(t - (start+end-1)/2)), (1, -1)):
            p = list(m['center'])
            p[axis], p[a], p[b] = t, p[a] + side, p[b] + 1
            behind = plus(p, (X, Y, Z)[b])
            if tuple(p) in g.cells or p == m['flow'] or list(behind) in m['doors']:
                continue
            if any(g.cells.get(plus(p, v)) == DOOR for v in SE_DIRECTION):
                continue
            if g.cells.get(behind) == 'Window1x1Flat':
                continue
            count += 1
            g.add('SmallLight', p, opposite((X, Y, Z)[b]),
                  name=f'ISS {m["name"]} | Lumière {count}')
            break
    if not count:
        raise ValueError('Aucune lumière dans ' + m['name'])


def shell(g, volume, holes, anchors):
    # Les angles longitudinaux sont biseautés, les deux faces pleines tournées
    # vers les flancs. Les ancrages de caméras restent des cubes entiers.
    axis = 'XYZ'.index(volume.get('axis', 'X'))
    a, b = [i for i in range(3) if i != axis]
    lo, hi = volume['lo'], volume['hi']
    bay = 'portail' in volume
    stripe = {'russe': 'red', 'recherche': 'blue', 'vie': 'green',
              'sas': 'gold', 'axe': 'grey'}.get(volume.get('kind'), 'orange')
    for p in box(lo, hi):
        edge = [p[i] in (lo[i], hi[i]) for i in range(3)]
        if not any(edge) or p in holes or p in g.cells:
            continue
        if edge[a] and edge[b] and p not in anchors and not bay:
            front = (X, Y, Z)[a] if p[a] == lo[a] else opposite((X, Y, Z)[a])
            up = (X, Y, Z)[b] if p[b] == hi[b] else opposite((X, Y, Z)[b])
            g.add('LargeBlockArmorSlope', p, front, up, color='grey' if edge[axis] else 'white')
        elif edge[axis] and (edge[a] or edge[b]):
            g.add(ARMOR, p, color=stripe)
        else:
            panel = edge[b] and p[b] == lo[b] and not bay
            g.add('LargeBlockInteriorWall' if panel else ARMOR, p)


def exterior(g, d, anchors):
    for i, p in enumerate(d['batteries'], 1):
        g.add('LargeBlockBatteryBlock', p, name=f'ISS | Batterie {i:02}', color='blue')
    for i, (x, y, z, w, h, group) in enumerate(d['panneaux'], 1):
        if (w, h) != (2, 4):
            raise ValueError(f'Panneau {group} de dimensions inattendues')
        g.add('LargeBlockSolarPanel', (x, y, z), Z, X,
              name=f'ISS {group} | Solaire {i:03}', color='black')
    for e in d['exterieur']:
        code, kind, lo, hi = e['id'], e['type'], e['lo'], e['hi']
        if kind.startswith('Accostage') or kind == 'Solaire russe':
            continue
        if kind == 'Voilure':
            # Mât entre les deux rangées de panneaux, d’une largeur de bloc.
            x = (lo[0] + hi[0]) // 2
            for y in range(lo[1], hi[1] + 1):
                g.add(ARMOR, (x, y, 8), color='gold' if y % 8 == 1 else 'grey')
            continue
        for p in box(lo, hi):
            x, y, z = p
            if p in g.cells:
                # Batteries dans les longerons et départ de gaz au sommet de Z1.
                if g.cells[p] not in ('LargeBlockBatteryBlock', 'LargeBlockConveyor'):
                    raise ValueError(f'Double réservation sur {code} en {p}')
                continue
            if kind == 'Radiateur':
                # Plaques minces, joint de dilatation sombre entre les sections.
                g.add('LargeArmorPanelLight', p, X, Y, color='grey' if y % 6 == 1 else 'white')
            elif kind == 'Treillis' and code != 'Z1':
                # Quatre longerons périphériques et une âme portant les batteries.
                # Les traverses relient aussi les radiateurs et les attaches solaires.
                corner = y != 8 and z != 8
                ring = abs(x) % 5 == 2 or abs(x) in (0, 3, 9, 22, 27, 36, 52)
                base = y == 8 and z == 8
                radiator = 9 <= abs(x) <= 22 and y == 7 and z == 8
                if corner and not ring and p not in anchors:
                    g.add('LargeInteriorPillar', p, Z, X, color='white')
                elif ring or base or radiator or p in anchors:
                    g.add(ARMOR, p, color='gold' if abs(x) in (27, 36, 52) else 'grey')
            elif kind == 'Selle' or code == 'Z1':
                if (x in (lo[0], hi[0]) and y in (lo[1], hi[1])) or z in (lo[2], hi[2]) or p in anchors:
                    g.add(ARMOR, p, color='grey' if z == hi[2] else 'white')
            elif code == 'EF':
                if z == 0 or y in (lo[1], hi[1]) or x % 4 == 0:
                    g.add(ARMOR, p, color='grey' if z == -1 or y == 18 else 'white')
            elif kind == 'Porte-charge':
                if z == 7 or (x + y) % 2:
                    g.add(ARMOR, p, color='grey' if z == 7 else 'gold')
            elif code == 'AMS':
                if z == 10 or x in (13, 14) or y == 8:
                    g.add(ARMOR, p, color='blue' if z == 11 else 'white')
            else:
                g.add(ARMOR, p, color='grey' if kind == 'Chape' else 'white')

    for points in d['bras'].values():
        # Les coudes sont fixes. Les fûts de section fine s’ancrent par leurs bouts.
        joints = {tuple(p) for p in points}
        for p in sorted(joints):
            g.add(ARMOR, p, color='black')
        for a, b in zip(points, points[1:]):
            axis = next(v for i, v in enumerate((X, Y, Z)) if a[i] != b[i])
            for p in box(list(map(min, a, b)), list(map(max, a, b))):
                if p in joints:
                    continue
                if p in anchors:
                    g.add(ARMOR, p)
                else:
                    g.add('LargeInteriorPillar', p, Y if axis != Y else Z, axis)


def wayfinding(g, d):
    """Je fixe les plans de circulation contre une paroi sans obstruer les sas."""
    for k, module in d['modules'].items():
        if k == 'V':
            continue  # Je conserve le panorama de Cupola.
        center = tuple(module['center'])
        near = set(map(tuple, module['doors']))
        blocked = {tuple(module['flow']), center}
        for h in d['extensions']['hangars']:
            blocked.update(map(tuple, h['marche']))
        candidates = []
        for p in box(module['lo'], module['hi']):
            if p in g.cells or p in blocked or p in near:
                continue
            if any(plus(p, v) in near or g.cells.get(plus(p, v)) == DOOR for v in SE_DIRECTION):
                continue
            if sum(a != b for a, b in zip(p, center)) < 2:
                continue
            for f in (Y, X, opposite(X), opposite(Y)):
                if g.cells.get(plus(p, f)) not in (ARMOR, 'LargeBlockInteriorWall', 'LargeBlockConveyor'):
                    continue
                if plus(p, opposite(f)) in g.cells:
                    continue
                # Dans Unity je place le plan en face du joueur, près du passage de Destiny.
                score = (0 if k == 'U' and p == (1, 2, 0) else 1, abs(p[2] - center[2]),
                         sum(abs(a - b) for a, b in zip(p, center)))
                candidates.append((score, p, f))
        if candidates:
            _, p, f = min(candidates)
            g.add('LargeLCDPanel', p, f, Z, name='ISS | ' + module['name'], role='sign:' + k)


def station(d):
    """Je fournis les blocs natifs de la grande grille, sans les trois grilles mobiles."""
    g = Grid()
    ext = d['extensions']
    holes = {tuple(cut) for _, _, cut, _, _ in d['liaisons']}
    anchors = {tuple(c['support']) for c in ext['cameras']}
    services(g, d)
    equipment(g, d)
    bulkheads(g, d)
    for h in ext['hangars']:
        hangar(g, h)
    for c in ext['cameras']:
        g.add('LargeCameraBlock', c['pos'], vector(c['sens']), name=c['nom'], color='black')
    for m in d['modules'].values():
        lighting(g, m)
        shell(g, m, holes, anchors)
    for h in ext['hangars']:
        shell(g, h, holes, anchors)
    wayfinding(g, d)
    exterior(g, d, anchors)
    if not anchors <= g.cells.keys():
        raise ValueError(f'Caméra sans ancrage en {anchors - g.cells.keys()}')
    return g.blocks
