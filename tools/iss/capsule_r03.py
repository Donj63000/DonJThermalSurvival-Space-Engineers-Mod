"""Plan en petite grille. i vers le nez, j transversal et k vers le toit."""
from station_r03 import box, near, move, join, flood, Counter

# Masse de construction (kg), PCU et dimensions triées. Relevé du jeu de base avec les
# coûts dans CubeBlocks et les masses de Components.sbc, hors contenu des inventaires.
BLOCKS = {
'SmallWindow3x3Flat': (198.0, 1, (1, 3, 3)),
'SmallBlockArmorBlock': (20.0, 1, (1, 1, 1)),
'SmallBlockSensor': (134.2, 25, (1, 1, 1)),
'TimerBlockSmall': (30.2, 25, (1, 1, 1)),
'EventControllerSmall': (38.4, 10, (1, 1, 1)),
'SmallBlockBeacon': (84.2, 50, (1, 1, 2)),
'SmallBlockRadioAntenna': (84.2, 100, (1, 1, 2)),
'SmallBlockCockpit': (797.0, 150, (3, 3, 3)),
'SmallBlockGyro': (613.6, 50, (1, 1, 1)),
'SmallDoor': (456.4, 115, (1, 4, 5)),
'SmallBlockBatteryBlock': (1040.4, 15, (2, 3, 3)),
'SmallBlockSmallGenerator': (278.0, 25, (1, 1, 1)),
'SmallBlockSolarPanel': (143.2, 55, (1, 5, 10)),
'PassengerSeatSmall': (220.0, 15, (3, 3, 3)),
'OxygenTankSmall': (641.6, 25, (3, 3, 3)),
'SmallHydrogenTank': (1580.8, 25, (5, 5, 5)),
'SmallAirVent': (189.0, 10, (1, 1, 1)),
'SmallBlockMediumContainer': (274.8, 10, (3, 3, 3)),
'SmallBlockConveyor': (68.0, 10, (1, 1, 1)),
'ConnectorMedium': (685.2, 125, (2, 3, 3)),
'OxygenGeneratorSmall': (298.6, 50, (2, 3, 3)),
'SurvivalKit': (691.0, 140, (3, 3, 4)),
'SmallBlockSmallThrust': (121.0, 12, (1, 1, 2)),
'SmallBlockLargeHydrogenThrust': (1222.0, 12, (3, 3, 3)),
'SmallBlockSmallHydrogenThrust': (334.0, 12, (1, 1, 1)),
'SmallBlockSmallMagneticPlate': (72.0, 35, (1, 1, 1)),
'SmallCameraBlock': (40.6, 25, (1, 1, 1)),
'SmParachute': (84.2, 50, (1, 1, 1)),
'SmallBlockSoundBlock': (60.6, 25, (1, 1, 1)),
'SmallBlockSmallLight': (16.0, 20, (1, 1, 1))
}

PALETTE = {
    'Peau':'#6d8798','Structure':'#4c687c','Transit':'#64c8c0','Habitat':'#097c7a',
    'Gaz':'#347bc3','Propulsion':'#c56832','Électricité':'#8878c7','Sécurité':'#bc4461',
    'Conduite':'#378e68','Caméra':'#ac7400'
}
LIMIT = ((0,-8,-7),(24,8,7))


def design():
    placed, entries, taps, clear, sealed, inside = {},[],[],set(),set(),set()
    def fit(name, famille, block, pos, size=(1,1,1), face='', tap=None):
        assert tuple(sorted(size))==BLOCKS[block][2], (name,size)
        end=tuple(a+d-1 for a,d in zip(pos,size))
        row=dict(nom=name,categorie=famille,bloc=block,lo=pos,hi=end,sens=face,tap=tap)
        for q in box(pos,end):
            if q in placed or q in clear:
                raise ValueError((name,q,placed.get(q,{}).get('nom','dégagement')))
            placed[q]=row
        entries.append(row)
        if tap is not None:
            taps.append(tap)
        return row

    def beam(start,direction):
        p=move(start,direction)
        while all(a<=v<=b for a,v,b in zip(LIMIT[0],p,LIMIT[1])):
            assert p not in placed,(p,placed[p]['nom'])
            clear.add(p)
            p=move(p,direction)

    def room(lo,hi):
        for q in box(lo,hi):
            if any(a==x or b==x for a,b,x in zip(lo,hi,q)):
                sealed.add(q)
            else:
                inside.add(q)

    room((0,-3,-3),(6,3,2))
    room((6,-5,-3),(19,5,4))
    for x,label in [(0,'extérieure'),(6,'intérieure')]:
        fit('Porte '+label,'Transit','SmallDoor',(x,-2,-2),(1,5,4),'-i')
    fit('Prise de recharge','Transit','ConnectorMedium',(0,4,-3),(2,3,3),'-i',(1,5,0))
    fit('Pilotage','Habitat','SmallBlockCockpit',(16,-1,-2),(3,3,3),'+i',(19,0,-2))
    for n,(x,y) in enumerate([(8,2),(8,-4),(12,2)],1):
        fit(f'Siège {n}','Habitat','PassengerSeatSmall',(x,y,-2),(3,3,3),'+i')
    fit('Kit de survie','Habitat','SurvivalKit',(11,-4,-2),(4,3,3),'+j',(15,-3,0))
    fit('Vivres et secours','Habitat','SmallBlockMediumContainer',(16,2,-2),(3,3,3),'-j',(17,5,-1))
    fit('Glace et pièces','Habitat','SmallBlockMediumContainer',(20,3,1),(3,3,3),'+j',(21,4,0))
    # Les évents sont dans la pièce, avec une jonction étanche derrière la bouche.
    for title,p,n,q in [('Sas',(3,-2,0),'+j',(3,-3,0)),('Cabine A',(11,-3,3),'-k',(11,-3,4)),
                         ('Cabine B',(14,3,3),'-k',(14,3,4))]:
        fit('Évent '+title,'Gaz','SmallAirVent',p,face=n,tap=q)
    fit('H₂ poupe','Gaz','SmallHydrogenTank',(1,-2,3),(5,5,5),'±j',(3,-3,5))
    fit('H₂ proue','Gaz','SmallHydrogenTank',(20,-2,-6),(5,5,5),'±j',(22,3,-4))
    fit('Verrière','Habitat','SmallWindow3x3Flat',(19,-1,-1),(1,3,3),'+i')
    clear.update(box((20,-1,-1),(24,1,1)))
    for side in (-1,1):
        letter='G' if side<0 else 'D'
        fit('O₂ '+letter,'Gaz','OxygenTankSmall',(8,3*side-1,5),(3,3,3),'-k',(8,3*side,4))
        fit('Générateur '+letter,'Gaz','OxygenGeneratorSmall',(15,2*side-1,5),(3,3,2),'-k',(15,2*side,4))
        for n,i in enumerate((7,11,15),1):
            fit(f'Batterie {letter}{n}','Électricité','SmallBlockBatteryBlock',
                (i,-7 if side<0 else 6,-2),(3,2,3))
        fit('Panneau '+letter,'Électricité','SmallBlockSolarPanel',(7,8*side,-5),(10,1,5),
            '+j' if side>0 else '-j')
        fit('Gyroscope '+letter,'Propulsion','SmallBlockGyro',(12,side*6,1))
        fit('Sortie ionique '+letter,'Propulsion','SmallBlockSmallThrust',(22,side*8,3),(2,1,1),'+i')
        beam((22,side*8,3),'-X')
        for n,x in enumerate((4,20),1):
            fit(f'Portance {letter}{n}','Propulsion','SmallBlockLargeHydrogenThrust',
                (x-1,5*side-1,-6),(3,3,3),'+k',(x,3*side,-4))
            beam((x,5*side,-6),'-Z')
        for i in (0,24):
            for z in (1,2):
                force='+i' if not i else '-i'
                fit(f'Translation {force} {letter}{z}','Propulsion','SmallBlockSmallHydrogenThrust',
                    (i,4*side,z),face=force,tap=(1 if not i else 23,4*side,z))
        for i in (6,18):
            force='-j' if side>0 else '+j'
            fit(f'Translation {force} {i}','Propulsion','SmallBlockSmallHydrogenThrust',
                (i,8*side,0),face=force,tap=(i,7*side,0))
        for i in (2,22):
            fit(f'Patin {letter}{i}','Sécurité','SmallBlockSmallMagneticPlate',(i,side*4,-7),face='-k')
        for i in (4,8,12,16,20):
            fit(f'Parachute {letter}{i}','Sécurité','SmParachute',(i,side*5,5),face='+k')
            beam((i,side*5,5),'+Z')
    for i in (7,18):
        fit(f'Translation -k {i}','Propulsion','SmallBlockSmallHydrogenThrust',
            (i,0,7),face='-k',tap=(i,0,6))
    fit('Antenne','Sécurité','SmallBlockRadioAntenna',(12,0,5),(1,1,2))
    fit('Balise de détresse','Sécurité','SmallBlockBeacon',(13,0,5),(1,1,2))
    for i,title in enumerate(('H₂','O₂','Batteries','Altitude','Portes','Connecteur'),8):
        fit('Contrôle '+title,'Sécurité','EventControllerSmall',(i,-1,5))
    for i in (8,13):
        fit('Plafonnier '+str(i),'Habitat','SmallBlockSmallLight',(i,0,3))
    fit('Alerte','Sécurité','SmallBlockSoundBlock',(16,0,3))
    for i in (11,14):
        fit('Séquence '+str(i),'Sécurité','TimerBlockSmall',(i,1,5))
    for n,(title,p,axis) in enumerate([('Nez',(24,0,3),'+i'),('Embarquement',(0,-3,3),'-i'),
                                     ('Sol',(12,0,-6),'-k'),('Toit',(14,0,7),'+k')],1):
        fit(f'CAM-0{n} {title}','Caméra','SmallCameraBlock',p,face=axis)
    # Je préserve un passage large de trois cellules et haut de quatre entre les deux portes.
    envelope=set(box(*LIMIT))
    clear.update(p for p in box((1,-1,-2),(15,1,1)) if p[0]!=6)
    clear.update([(3,-1,0),(11,-3,2),(14,3,2)])
    assert not clear.intersection(placed),clear.intersection(placed)
    intray={(15,-3,0),(15,-4,0)}
    allowed=envelope-set(placed)-clear-(inside-intray)
    assert set(taps)<=allowed,set(taps)-allowed
    for p in taps:
        assert any(n in placed and placed[n]['tap']==p for n in near(p)),p
    trunk={taps[0]}
    for p in sorted(taps,key=lambda p: (sum(abs(n) for n in p),p)):
        trunk.update(join(p,trunk,allowed))
    for p in sorted(trunk):
        fit('Jonction','Conduite','SmallBlockConveyor',p)
    for p in sorted(sealed-set(placed)):
        fit('Coque pressurisée','Peau','SmallBlockArmorBlock',p)
    # J’ajoute les supports aux emplacements de fixation, puis les longerons.
    anchors=[(23,0,3),(1,-3,3),(12,0,-5),(14,0,6)]
    for s in (-1,1):
        anchors.extend([(2,s*4,-6),(22,s*4,-6),(23,s*7,3)])
        anchors.extend((x,5*s,4) for x in (4,8,12,16,20))
        anchors.extend((x,s*7,1) for x in range(3,23))
        anchors.extend((x,s*7,-3) for x in range(3,23))
        anchors.extend((x,s*3,-5) for x in range(3,23))
        anchors.extend((x,3*s,4) for x in range(1,7))
        anchors.extend((x,7*s,-4) for x in range(6,19))
    anchors.extend((x,0,3) for x in range(20,24))
    # Les flancs habillent les réservoirs et relient les nacelles sans boucher la vue.
    cowling=set()
    for s in (-1,1):
        for i in range(25):
            for z in range(-5,3):
                if 6<=i<=18 and z==2:
                    cowling.add((i,6*s,z))
                if (3<=i<=6 or 18<=i<=21) and -3<=z<=1:
                    cowling.add((i,6*s,z))
                if i>=20 and -5<=z<=0:
                    cowling.add((i,3*s,z))
            if i<7:
                for z in range(2,7):
                    cowling.add((i,3*s,z))
        for i in (0,24):
            for z in range(-3,4):
                cowling.add((i,4*s,z))
        for i in range(7,19):
            cowling.add((i,5*s,-4))
            cowling.add((i,5*s,5))
    cowling.update(box((0,-2,3),(0,2,6)))
    cowling.update(box((20,-2,2),(22,2,2)))
    cowling.update(box((20,-2,3),(22,2,3)))
    for p in sorted(cowling-set(placed)-clear-set(anchors)):
        fit('Carénage','Peau','SmallBlockArmorBlock',p)
    for p in sorted(set(anchors)-set(placed)):
        fit('Fixation','Structure','SmallBlockArmorBlock',p)
    while True:
        main=flood((0,0,0),set(placed))
        if len(main)==len(placed):
            break
        q=min(set(placed)-main)
        for p in join(q,main,(envelope-clear-inside)|set(placed)):
            if p not in placed:
                fit('Entretoise','Structure','SmallBlockArmorBlock',p)
    assert set(placed)<=envelope and set(placed)>=sealed
    for n,item in enumerate(entries,1):
        item['ref']=f'B{n:04}'
    counts=Counter(r['bloc'] for r in entries)
    dry=sum(BLOCKS[k][0]*n for k,n in counts.items())
    pcu=sum(BLOCKS[k][1]*n for k,n in counts.items())
    center=[]
    for i in range(3):
        center.append(round(sum((o['lo'][i]+o['hi'][i])/2*BLOCKS[o['bloc']][0] for o in entries)/dry,2))
    return dict(pieces=entries, limites=LIMIT, masse_nue=round(dry,1), centre_vide=center,
                pcu=pcu, cellules=len(placed), conduites=len(trunk), couleurs=PALETTE,
                nomenclature={k:[counts[k],*BLOCKS[k][:2]] for k in sorted(counts)})


if __name__=='__main__':
    s=design()
    print({k:v for k,v in s.items() if k not in ('pieces','couleurs','nomenclature')})
    print(s['nomenclature'])
