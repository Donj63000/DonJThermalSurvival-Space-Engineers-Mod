"""Bilan d'une mission de retour avec quatre occupants, en conditions de jeu."""
from math import ceil
from mission_r03 import CHECKS as EARLIER, ALERTS as WARNINGS

# Points de passage entre l'entrée en gravité et le terrain. Les vitesses
# verticales sont positives vers le bas. Les corrections latérales sont à part.
DESCENT = [(45000,80), (3000,80), (1500,36), (1000,7), (200,6), (20,2), (0,1)]


def profile(points):
    if len(points)<2 or points[-1][0]!=0:
        raise ValueError('Le profil doit aller jusqu’au sol.')
    rows = []
    for (a,v),(b,w) in zip(points,points[1:]):
        if not (a>b>=0 and 0<=w<=v<=80 and v+w>0):
            raise ValueError('Profil incohérent')
        duration = 2*(a-b)/(v+w)
        rows.append(dict(debut_m=a,fin_m=b,entree_m_s=v,sortie_m_s=w,
                         secondes=round(duration,3),freinage=round((v-w)/duration,4)))
    return rows


def fuel(mass,seconds,delta_v):
    if mass<=0 or seconds<0 or delta_v<0:
        raise ValueError('Paramètres de vol invalides.')
    return ceil(1.15*mass*(9.81*seconds+delta_v)/1220)


def budget(ship):
    crew, hours, mass = 4,24,75000
    rows = profile(DESCENT)
    elapsed = sum(r['secondes'] for r in rows)
    # Les 15 min incluent une marge sur le profil. Le plein du cockpit est distinct.
    seconds, delta_v = 900,650
    assert min(98400*.001556/.125,480000*.001556/.6) >= 1220
    oxygen = crew*hours*3600*.063
    room = (12*9*6+5*5*4)*.125
    cycles = 20*5*5*4*.125
    gases = ceil((oxygen+room+cycles+60)*1.25)
    hydrogen = fuel(mass,seconds,delta_v)
    continuous = {'Veille, radio, éclairage, commandes':65, 'Trois bouches':30,
                  'Kit au repos':15, 'Gyroscopes':4,'Réservoirs':4}
    extra = {'Deux générateurs pendant 2 h':400, 'Supplément du kit pendant 1 h':185,
             'Quatre ions pendant 15 min':200, 'Portes, alertes et manœuvres':250}
    kwh = sum(continuous.values())*hours + sum(extra.values())
    weight = mass*9.81
    thrust = 480000*4
    ion = 2*14400/mass
    # Une seconde paire permet désormais de freiner, même sans distribution H2.
    stops = {str(v):ceil((2*v+v*v/(2*ion))*10)/10 for v in (1,5)}
    return dict(masse_max_kg=mass, marge_kg=round(mass-ship['masse_nue'],1),
                masse_vide_kg=ship['masse_nue'], passagers=crew, duree_h=hours,
                O2_respiration_L=round(oxygen,2), O2_premier_plein_L=room, O2_cockpit_L=60,
                O2_sas_L=cycles, O2_budget_L=gases, O2_L=100000,O2_depart_L=90000,
                H2_L=1000000,H2_depart_L=900000,H2_budget_L=hydrogen,
                H2_marge_L=900000-hydrogen,rendement_Ns_L=1220,
                batterie_kWh=6000,batterie_depart_kWh=5400, consommation_kWh=kwh,
                continu_kW=continuous,pointes_kWh=extra, vivres=240,
                demande_alimentaire_max=crew*hours/.75, ration_utilisable=.6,
                masse_vivres_kg=360,volume_vivres_L=300,glace_kg=1000,
                parachutes=10,toiles_rechange=10, poussee_N=thrust,
                ratio_poids=round(thrust/weight,3),ratio_degrade=round(.75*thrust/weight,3),
                freinage_90m_s_m=round(90**2/(2*(.75*thrust/mass-9.81)),1),
                acceleration_ions=ion, arret_ions_m=stops, distance_km=500, entree_gravite_km=45,
                vitesse_m_s=90, vitesse_entree_m_s=80,temps_gravite_s=seconds,
                delta_v_m_s=delta_v,profil_s=round(elapsed,1),profil=rows,
                marge_s=round(seconds-elapsed,1),
                duree_reference_min=round((455000/90+elapsed+300)/60,1),
                duree_avec_marge_min=round((455000/90+seconds+300)/60,1))


def approve(mass,km,gravity,time,energy,o2,h2,inhabitable,canvas,power,access):
    """Filtre de conception pour les scénarios. Il ne pilote aucun bloc du jeu."""
    return (0<mass<=75000 and 0<km<=500 and 0<gravity<=1 and 0<time<=900
            and min(energy,o2,h2)>=.9 and max(energy,o2,h2)<=1
            and inhabitable and len(canvas)==10 and all(n>=1 for n in canvas)
            and power and access)


CHECKS = [
    EARLIER[0],
    ('Départ','Essai au quai','Pilote','Identifier sa baie au terminal. Tester les deux sens de poussée ionique hors équipage avant mise en service. Confirmer les deux freins opérationnels et la disponibilité des commandes de retour en pression.'),
    *EARLIER[1:7],
    ('Départ','Translation','Pilote','Activer les deux paires ioniques, H₂ coupé. Vérifier le freinage à très basse vitesse. Tenir 1 m/s au plus jusqu’à la sortie complète, ensuite 5 m/s au plus et 45 m libres devant le nez.'),
    ('Départ','Dégagement','Pilote','Franchir le repère pilote à 185 m, vérifier la poupe au-delà de 170 m et le couloir libre. Activer ensuite H₂ et amortisseurs avant rotation. Une seule baie en mouvement.'),
    EARLIER[9],
    ('Retour','Entrée','Pilote','Vérifier la cible, la masse et le temps prévu avant engagement. Patins en bas, vitesse au plus 80 m/s à l’entrée. Objectif de 900 s maximum sous gravité.'),
    ('Retour','Approche','Pilote','Alerte à 3 000 m. Viser 36 m/s à 1 500 m. Annuler la dérive et choisir le terrain avant ouverture. Viser 7 m/s à 1 000 m puis 6 à 200 m, 2 à 20 m et 1 au contact. Freinage motorisé disponible.'),
    EARLIER[-1],
    ('Incident','Annuler le cycle','Pilote à quai','Avant séparation, rester connecté. Fermer tout le portail après dégagement du seuil. Rétablir la pression, puis seulement à 100 % réautoriser le passage. Ne jamais ignorer un retour manquant.'),
]
ALERTS = [
    ('H₂','Gas Tank Filled %','≤ 35 %','Avertissement anticipé possible pendant une descente normale. Comparer les litres restants au temps de descente et à la réserve de 200 000 L.'),
    *WARNINGS[1:6],
    ('Parachutes','Auto deploy','1 000 m','Dix inventaires garnis et vérifiés séparément. Prévoir le déclenchement manuel. Ne pas compter sur la direction après ouverture.'),
]
