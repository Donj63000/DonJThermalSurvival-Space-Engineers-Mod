"""Amendements de la petite grille R03. Je garde les repères des blocs inchangés."""
from collections import Counter

from capsule_r03 import BLOCKS, LIMIT, design
from station_r03 import box, move


# Images des axes du modèle du bloc dans le repère (i, j, k) de la capsule.
# Pour un moteur, +Z pointe dans le sens de la poussée et -Z dans le souffle.
Z_AXIS = {
    '+i': '+j +k +i', '-i': '-j +k -i', '+j': '-i +k +j',
    '-j': '+i +k -j', '+k': '+i +j +k', '-k': '-i +j -k',
}


def rotation(e):
    subtype, purpose = e['bloc'], e['sens']
    if subtype.endswith('Thrust'):
        return Z_AXIS[purpose]
    if subtype in ('SmallCameraBlock', 'SmallAirVent', 'SmallBlockCockpit', 'PassengerSeatSmall'):
        return Z_AXIS[('-' if purpose[0] == '+' else '+') + purpose[1]]
    if subtype == 'SmallBlockMediumContainer':
        return '+j +k +i' if e['nom'].startswith('Vivres') else '+j -i +k'
    if subtype == 'SmallBlockSolarPanel':
        # Les bandes de fixation de la face avant restent tournées vers la structure.
        return '-i +k +j' if purpose == '+j' else '+i +k -j'
    return {
        'SmParachute': '+i +k -j', 'SmallHydrogenTank': '+j +k +i',
        'OxygenTankSmall': '+i -j -k', 'OxygenGeneratorSmall': '+i -j -k',
        'ConnectorMedium': '+j +k +i', 'SurvivalKit': '-i +k +j',
        'SmallDoor': '+j +k +i', 'SmallBlockBatteryBlock': '+i +j +k',
        'SmallBlockSmallMagneticPlate': '+i +k -j', 'SmallBlockGyro': '+i +k -j',
        'SmallWindow3x3Flat': '+i +k -j', 'SmallBlockRadioAntenna': '-i +j -k',
        'SmallBlockBeacon': '-i +j -k', 'SmallBlockSmallLight': '+i +j +k',
        'SmallBlockSoundBlock': '+i +j +k',
    }.get(subtype, '+i +j +k')


def capsule():
    ship = design()
    pieces = ship['pieces']
    occupied = {p:e for e in pieces for p in box(e['lo'], e['hi'])}
    names = {e['nom']:e for e in pieces}
    next_id = len(pieces)

    def add(name, category, block, p, end=None, direction=''):
        nonlocal next_id
        next_id += 1
        e = dict(ref=f'B{next_id:04}', nom=name, categorie=category, bloc=block,
                 lo=p, hi=end or p, sens=direction, tap=None)
        for q in box(p,e['hi']):
            if q in occupied:
                raise ValueError(f'Intersection en {q} entre {name} et {occupied[q]["nom"]}')
            occupied[q] = e
        pieces.append(e)

    def pipe(p):
        # Une jonction pleine remplace le bloc de paroi dans la même cellule.
        e = occupied.get(p)
        if e is None:
            add('Jonction','Conduite','SmallBlockConveyor',p)
        elif e['bloc'] == 'SmallBlockArmorBlock':
            e.update(nom='Jonction',categorie='Conduite',bloc='SmallBlockConveyor')
        elif e['bloc'] != 'SmallBlockConveyor':
            raise ValueError(f'Conduite bloquée en {p}')

    for side, letter in ((-1,'G'), (1,'D')):
        # Deux freins indépendants de la propulsion H2, au-dessus des moteurs de sortie.
        add('Frein ionique '+letter,'Propulsion','SmallBlockSmallThrust',
            (22,8*side,4),(23,8*side,4),'-i')
        add('Support de frein','Structure','SmallBlockArmorBlock',(22,7*side,4))
        # Un collecteur par rangée, sous les dix ports inférieurs des trappes.
        for i in range(4,21):
            pipe((i,5*side,4))
        for i in (8,16):
            for j in (3,4):
                pipe((i,j*side,4))
        for i in (4,8,12,16,20):
            names[f'Parachute {letter}{i}']['tap'] = (i,5*side,4)
        # En cas de rupture d’un raccord, le plein de contrôle reste individuel.
        names['Panneau '+letter]['sens'] = '+j' if side > 0 else '-j'

    # L'accès du kit regarde l'allée, tête en haut. Le petit port est sur sa face -i.
    seat = names['Siège 2']
    for p in box(seat['lo'],seat['hi']):
        del occupied[p]
    seat.update(lo=(7,-4,-2), hi=(9,-2,0))
    for p in box(seat['lo'],seat['hi']):
        assert p not in occupied
        occupied[p] = seat
    for p in [(15,-3,0),(15,-4,0)]:
        e = occupied.pop(p)
        assert e['bloc']=='SmallBlockConveyor'
        pieces.remove(e)
    names['Kit de survie']['tap'] = (10,-4,-1)
    pipe((10,-4,-1))
    for k in range(-1,5):
        pipe((10,-5,k))
    # Le grand port du casier fait face au couloir pour les bouteilles et les repas.
    names['Vivres et secours']['tap'] = (19,3,-1)

    for e in pieces:
        e['axes'] = rotation(e)
    counts = Counter(e['bloc'] for e in pieces)
    mass = sum(n*BLOCKS[b][0] for b,n in counts.items())
    center = [round(sum((e['lo'][i]+e['hi'][i])/2*BLOCKS[e['bloc']][0]
                        for e in pieces)/mass,2) for i in range(3)]
    ship.update(cellules=len(occupied), masse_nue=round(mass,1), centre_vide=center,
                conduites=counts['SmallBlockConveyor'], raccords=sum(e['tap'] is not None for e in pieces),
                pcu=sum(n*BLOCKS[b][1] for b,n in counts.items()),
                nomenclature={b:[counts[b],*BLOCKS[b][:2]] for b in sorted(counts)})
    return ship
